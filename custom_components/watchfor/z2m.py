"""Zigbee2MQTT "Availability" tip (0.5.0).

With Availability off in Zigbee2MQTT, a battery sensor that dies (a leak or
smoke sensor) never turns unavailable in Home Assistant: it stays "OK" for
good and nothing notices. When Availability is off and the home has such a
sensor from Zigbee2MQTT (watched, or a leak / smoke / gas / CO sensor on a
battery device), WatchFor offers to turn it on: a calm tip on the card and a
fixable Repairs issue. It changes Zigbee2MQTT only when the person clicks
"Turn on", and restarts Zigbee2MQTT only on "Restart now".

Facts read from Zigbee2MQTT itself: the retained ``<base>/bridge/info``
(``config.availability``: 2.x ``{"enabled": false, ...}``; 1.x ``true``,
``false``, an object (on) or no key (off)). Turning it on publishes
``<base>/bridge/request/options`` (2.x ``{"availability": {"enabled":
true}}``, 1.x ``{"availability": true}``) and reads
``<base>/bridge/response/options``; Zigbee2MQTT then needs a restart
(``<base>/bridge/request/restart``), about 30 s without Zigbee, which
WatchFor treats as planned: no alert, no announcement.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import timedelta
import json
import secrets
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import CONF_WATCHES, DOMAIN, LOGGER, SIGNAL_STATUS_UPDATED, page_link
from .watches import WatchSpec, explicit_entities
from .zigbee import KIND_Z2M, async_find_coordinators

if TYPE_CHECKING:
    from homeassistant.components.mqtt import ReceiveMessage

ISSUE_PREFIX: Final = "z2m_availability"
# The official add-on and its edge build (Supervisor slugs).
ADDON_SLUGS: Final = ("45df7312_zigbee2mqtt", "45df7312_zigbee2mqtt_edge")
HA_SCHEME: Final = "homeassistant://"
DEFAULT_BASE_TOPIC: Final = "zigbee2mqtt"
RESPONSE_TIMEOUT: Final = 10.0
# The bridge requests this sends (it listens for their responses only).
REQUESTS: Final = ("options", "restart")
# A restart started from here: offline devices are no news this long.
RESTART_QUIET: Final = timedelta(minutes=5)
# Passive devices count as offline after this long by default (minutes).
DEFAULT_PASSIVE_TIMEOUT: Final = 1500
SAFETY_CLASSES: Final = frozenset({"moisture", "smoke", "gas", "carbon_monoxide"})

STATE_OFF: Final = "off"
STATE_RESTART: Final = "restart"
STATE_ON: Final = "on"


class Z2mError(Exception):
    """Zigbee2MQTT refused or didn't answer."""


@dataclass(frozen=True, slots=True)
class BridgeInfo:
    """What ``bridge/info`` says about Availability."""

    enabled: bool
    restart_required: bool
    major: int
    passive_timeout: int
    frontend_url: str | None


def parse_info(payload: Any) -> BridgeInfo | None:
    """``bridge/info`` of Zigbee2MQTT 1.x or 2.x (None when it isn't one)."""
    if isinstance(payload, (str, bytes)):
        try:
            payload = json.loads(payload)
        except ValueError:
            return None
    if not isinstance(payload, Mapping):
        return None
    config = payload.get("config")
    if not isinstance(config, Mapping):
        return None
    version = str(payload.get("version") or "")
    try:
        major = int(version.split(".", 1)[0])
    except ValueError:
        major = 2
    availability = config.get("availability")
    passive = DEFAULT_PASSIVE_TIMEOUT
    if isinstance(availability, Mapping):
        # 2.x: {"enabled": ...}; 1.x: an object means on.
        enabled = bool(availability.get("enabled", True))
        timeout = (availability.get("passive") or {}).get("timeout")
        if isinstance(timeout, int) and timeout > 0:
            passive = timeout
    elif isinstance(availability, bool):
        enabled = availability
    else:
        enabled = False
    frontend = config.get("frontend")
    url = frontend.get("url") if isinstance(frontend, Mapping) else None
    return BridgeInfo(
        enabled=enabled,
        restart_required=bool(payload.get("restart_required")),
        major=major,
        passive_timeout=passive,
        frontend_url=str(url) if url else None,
    )


def options_request(major: int) -> dict[str, Any]:
    """The options that turn Availability on, for the Zigbee2MQTT version."""
    value: Any = {"enabled": True} if major >= 2 else True
    return {"options": {"availability": value}}


@callback
def local_url(url: str | None) -> str | None:
    """A link Home Assistant's frontend opens (0.6.5).

    The add-on gives its page as ``homeassistant://hassio/ingress/…``, which
    only Home Assistant's own links understand: the same path, ``/…``. What
    MQTT says is never trusted further (0.6.7): an http(s) page or a path
    of Home Assistant only, else no link at all.
    """
    if not url:
        return None
    if url.startswith(HA_SCHEME):
        url = "/" + url.removeprefix(HA_SCHEME).lstrip("/")
    return page_link(url)


def addon_url(hass: HomeAssistant) -> str | None:
    """The Zigbee2MQTT add-on's page, only when that add-on is installed.

    Without Supervisor (Docker, a standalone Zigbee2MQTT) there is no such
    page: no link at all rather than a dead one.
    """
    if "hassio" not in hass.config.components:
        return None
    try:
        from homeassistant.components.hassio import (  # noqa: PLC0415
            get_addons_info,
        )

        addons = get_addons_info(hass)
    except Exception:  # noqa: BLE001 - Supervisor not ready (or not loadable)
        return None
    return next(
        (f"/hassio/ingress/{slug}" for slug in ADDON_SLUGS if slug in addons), None
    )


def find_bridge(hass: HomeAssistant) -> tuple[str, str | None] | None:
    """(base topic, the bridge's configuration URL) of this home's Zigbee2MQTT.

    The base topic ends the bridge's connection-state unique id
    (``bridge_<ieee>_connection_state_<base topic>``); "zigbee2mqtt" if that
    can't be read.
    """
    for coordinator in async_find_coordinators(hass):
        if coordinator.kind != KIND_Z2M:
            continue
        base = DEFAULT_BASE_TOPIC
        if coordinator.entity_id and (
            entry := er.async_get(hass).async_get(coordinator.entity_id)
        ):
            _, sep, tail = entry.unique_id.partition("_connection_state_")
            if sep and tail:
                base = tail
        device = (
            dr.async_get(hass).async_get(coordinator.device_id)
            if coordinator.device_id
            else None
        )
        url = getattr(device, "configuration_url", None)
        return base, str(url) if url else None
    return None


@callback
def relevant_sensors(hass: HomeAssistant, options: Mapping[str, Any]) -> list[str]:
    """Zigbee2MQTT sensors a dead battery would leave "OK": watched or safety ones."""
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    bridges = {
        c.device_id
        for c in async_find_coordinators(hass)
        if c.kind == KIND_Z2M and c.device_id
    }
    if not bridges:
        return []
    watched: set[str] = set()
    for raw in options.get(CONF_WATCHES) or []:
        watched |= explicit_entities(WatchSpec.from_dict(raw).target)
    found: list[str] = []
    for entry in entities.entities.values():
        if entry.domain != "binary_sensor" or not entry.device_id:
            continue
        device = devices.async_get(entry.device_id)
        via = device.via_device_id if isinstance(device, dr.DeviceEntry) else None
        if via not in bridges:
            continue
        device_class = entry.device_class or entry.original_device_class
        battery = any(
            (e.device_class or e.original_device_class) == "battery"
            for e in er.async_entries_for_device(entities, entry.device_id)
        )
        if entry.entity_id in watched or (battery and device_class in SAFETY_CLASSES):
            found.append(entry.entity_id)
    return sorted(found)


class Z2mAvailability:
    """The tip for one entry: watches ``bridge/info``, turns it on when asked."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Nothing runs until ``async_start``."""
        self.hass = hass
        self.entry_id = entry_id
        self.base_topic: str | None = None
        self.bridge_url: str | None = None
        self.info: BridgeInfo | None = None
        self._unsub: CALLBACK_TYPE | None = None
        self._waiters: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._response_unsubs: list[CALLBACK_TYPE] = []

    @property
    def issue_id(self) -> str:
        """One issue per Zigbee2MQTT install (shared by entries)."""
        return f"{ISSUE_PREFIX}_{self.base_topic or DEFAULT_BASE_TOPIC}"

    async def async_start(self) -> None:
        """Subscribe to ``bridge/info`` when MQTT and Zigbee2MQTT are here."""
        if "mqtt" not in self.hass.config.components:
            return
        bridge = find_bridge(self.hass)
        if bridge is None:
            return
        self.base_topic, self.bridge_url = bridge
        from homeassistant.components import mqtt  # noqa: PLC0415

        # Responses first, once: a request made later never races its answer.
        # Only the two this sends (never every device answer on a busy mesh).
        for name in REQUESTS:
            self._response_unsubs.append(
                await mqtt.async_subscribe(
                    self.hass,
                    f"{self.base_topic}/bridge/response/{name}",
                    self._response,
                )
            )
        self._unsub = await mqtt.async_subscribe(
            self.hass, f"{self.base_topic}/bridge/info", self._info_received
        )

    @callback
    def async_stop(self) -> None:
        """Unsubscribe (entry unload)."""
        if self._unsub is not None:
            self._unsub()
        self._unsub = None
        while self._response_unsubs:
            self._response_unsubs.pop()()

    @callback
    def _response(self, msg: ReceiveMessage) -> None:
        """An answer on bridge/response/…: hand it to the request waiting for it."""
        try:
            data = json.loads(msg.payload)
        except TypeError, ValueError:
            return
        if not isinstance(data, dict):
            return
        waiter = self._waiters.pop(str(data.get("transaction")), None)
        if waiter is not None and not waiter.done():
            waiter.set_result(data)

    @callback
    def _info_received(self, msg: ReceiveMessage) -> None:
        info = parse_info(msg.payload)
        if info is None:
            return
        changed = info != self.info
        self.info = info
        self.sync_issue()
        if changed:
            # The card's tip at once. Only what the tip reads: bridge/info
            # also changes as devices join or the network map runs.
            self._status_changed()

    @callback
    def _status_changed(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_STATUS_UPDATED)

    @property
    def state(self) -> str | None:
        """off, restart (on, waiting for a restart), on; None when unknown."""
        if self.info is None:
            return None
        if not self.info.enabled:
            return STATE_OFF
        return STATE_RESTART if self.info.restart_required else STATE_ON

    def _options(self) -> Mapping[str, Any]:
        """Every WatchFor entry's watches together (one tip per install, no flapping)."""
        watches: list[Any] = []
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            watches += list(entry.options.get(CONF_WATCHES) or [])
        return {CONF_WATCHES: watches}

    def wanted(self) -> bool:
        """Off (or waiting for its restart) and a sensor here would miss it."""
        return self.state in (STATE_OFF, STATE_RESTART) and bool(
            relevant_sensors(self.hass, self._options())
        )

    @callback
    def sync_issue(self) -> None:
        """The Repairs issue while the tip applies (dismissals are kept)."""
        if not self.wanted():
            ir.async_delete_issue(self.hass, DOMAIN, self.issue_id)
            return
        assert self.info is not None
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self.issue_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key="z2m_restart"
            if self.state == STATE_RESTART
            else "z2m_availability",
            translation_placeholders={
                "hours": str(round(self.info.passive_timeout / 60)),
                "count": str(len(relevant_sensors(self.hass, self._options()))),
            },
            data={"entry_id": self.entry_id},
        )

    def dismissed(self) -> bool:
        """The person chose "Not now" (or Ignore in Repairs)."""
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, self.issue_id)
        return issue is not None and issue.dismissed_version is not None

    @callback
    def dismiss(self) -> None:
        """Not now: hide the tip and the issue (kept until it changes)."""
        if ir.async_get(self.hass).async_get_issue(DOMAIN, self.issue_id) is not None:
            ir.async_ignore_issue(self.hass, DOMAIN, self.issue_id, True)
            self._status_changed()

    def facts(self) -> dict[str, Any] | None:
        """For the card's tip (None when there's nothing to offer)."""
        if not self.wanted() or self.info is None:
            return None
        return {
            "state": self.state,
            "dismissed": self.dismissed(),
            "hours": round(self.info.passive_timeout / 60),
            "sensors": len(relevant_sensors(self.hass, self._options())),
            "url": local_url(self.info.frontend_url or self.bridge_url)
            or addon_url(self.hass),
        }

    # -------------------------------------------------------------- actions

    async def _request(self, name: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Publish ``bridge/request/<name>`` and wait for its response."""
        from homeassistant.components import mqtt  # noqa: PLC0415

        if self.base_topic is None or not self._response_unsubs:
            raise Z2mError("Zigbee2MQTT not found")
        transaction = secrets.token_hex(4)
        future: asyncio.Future[dict[str, Any]] = self.hass.loop.create_future()
        self._waiters[transaction] = future
        try:
            await mqtt.async_publish(
                self.hass,
                f"{self.base_topic}/bridge/request/{name}",
                json.dumps({**payload, "transaction": transaction}),
            )
            async with asyncio.timeout(RESPONSE_TIMEOUT):
                answer = await future
        except TimeoutError as err:
            raise Z2mError("Zigbee2MQTT didn't answer") from err
        except HomeAssistantError as err:
            raise Z2mError(f"Couldn't send it over MQTT: {err}") from err
        finally:
            self._waiters.pop(transaction, None)
        if answer.get("status") != "ok":
            raise Z2mError(str(answer.get("error") or "refused"))
        return answer

    async def async_enable(self, who: str) -> bool:
        """Turn Availability on. True when Zigbee2MQTT now needs a restart."""
        if self.info is None:
            raise Z2mError("Zigbee2MQTT's settings aren't known yet")
        answer = await self._request("options", options_request(self.info.major))
        restart = bool((answer.get("data") or {}).get("restart_required"))
        # Until bridge/info says so, it's on and (maybe) waiting for a restart.
        self.info = BridgeInfo(
            enabled=True,
            restart_required=restart,
            major=self.info.major,
            passive_timeout=self.info.passive_timeout,
            frontend_url=self.info.frontend_url,
        )
        self._log(f"Zigbee2MQTT Availability turned on by {who}")
        self.sync_issue()
        self._status_changed()
        return restart

    async def async_restart(self, who: str) -> None:
        """Restart Zigbee2MQTT; its outage is planned (no alerts meanwhile)."""
        quiet = dt_util.utcnow() + RESTART_QUIET
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            heartbeats = getattr(
                getattr(entry, "runtime_data", None), "heartbeats", None
            )
            if heartbeats is not None:
                heartbeats.plan_quiet(quiet)
        await self._request("restart", {})
        self._log(f"Zigbee2MQTT restarted by {who} (planned: no alerts for 5 minutes)")
        if self.info is not None and self.info.restart_required:
            # Restarted as asked: no longer waiting for one (bridge/info
            # confirms it once Zigbee2MQTT is back, about 30 s on).
            self.info = replace(self.info, restart_required=False)
            self.sync_issue()
        self._status_changed()

    def _log(self, message: str) -> None:
        LOGGER.info(message)
        self.hass.bus.async_fire(
            "logbook_entry", {"name": "WatchFor", "message": message, "domain": DOMAIN}
        )
