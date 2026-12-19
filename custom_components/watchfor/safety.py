"""Newly paired safety sensors join their Safety watch (0.6.0).

A new leak, smoke/gas/CO or door/window sensor paired after setup was not
watched until someone edited the watch. Now it joins the Safety watch of its
kind by itself ("auto", the default), or Repairs asks first ("ask"). Only a
watch that names its sensors one by one and watches one kind of sensor takes
new ones; a watch over an area, device or label covers them anyway.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, Event, callback
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.event import async_call_later

from . import describe
from .const import (
    CONF_HOME,
    CONF_NEW_SAFETY_SENSOR,
    CONF_WATCHES,
    DEFAULT_NEW_SAFETY_SENSOR,
    DOMAIN,
    LOGGER,
    NEW_SENSOR_AUTO,
)
from .discovery import watch_name
from .home import watch_group
from .home_report import GROUP_SAFETY
from .quiet import async_quiet_reload
from .watches import SKIP_PLATFORMS, WatchSpec, covers_more, explicit_entities

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

ISSUE_PREFIX: Final = "new_safety_sensor"
NOTIFICATION_ID: Final = "watchfor_new_safety_sensor_{}"
# Pairing creates several entities at once: look a few seconds later.
SETTLE_SECONDS: Final = 5.0
# A sensor's kind as Safety watches see it.
FAMILIES: Final = {
    "moisture": "leak",
    "smoke": "smoke",
    "gas": "smoke",
    "carbon_monoxide": "smoke",
    "safety": "smoke",
    "door": "doors",
    "window": "doors",
    "opening": "doors",
    "garage_door": "doors",
}


def family(hass: HomeAssistant, entity_id: str) -> str | None:
    """leak, smoke or doors for a binary sensor of that kind (else None)."""
    if not entity_id.startswith("binary_sensor."):
        return None
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    return FAMILIES.get(str(entry.device_class or entry.original_device_class or ""))


def watch_family(hass: HomeAssistant, spec: WatchSpec) -> str | None:
    """The one kind of sensor a Safety watch names one by one (else None)."""
    if (
        watch_group(hass, spec) != GROUP_SAFETY
        or spec.waiting
        or covers_more(spec.target, spec.integration)
    ):
        return None
    kinds = {family(hass, e) for e in explicit_entities(spec.target)}
    if len(kinds) != 1:
        return None
    return next(iter(kinds))


def sensor_name(hass: HomeAssistant, entity_id: str) -> str:
    """The new sensor's name (its state may not be there yet)."""
    if (state := hass.states.get(entity_id)) is not None and state.name:
        return str(state.name)
    entry = er.async_get(hass).async_get(entity_id)
    return str((entry and (entry.name or entry.original_name)) or entity_id)


def add_to_watch(
    hass: HomeAssistant, entry: ConfigEntry[Any], key: str, entity_id: str
) -> bool:
    """Add a sensor to a watch's targets (False: watch or sensor gone)."""
    if er.async_get(hass).async_get(entity_id) is None:
        return False
    watches = [dict(w) for w in entry.options.get(CONF_WATCHES) or []]
    for watch in watches:
        if WatchSpec.from_dict(watch).key != key:
            continue
        target = dict(watch.get("target") or {})
        ids = list(explicit_entities(target))
        if entity_id in ids:
            return False
        target["entity_id"] = sorted([*ids, entity_id])
        watch["target"] = target
        # The check list WatchFor knows is sent again (PUT /checks).
        home = dict(entry.data.get(CONF_HOME) or {})
        if home:
            home.pop("checks_sig", None)
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_HOME: home}
            )
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_WATCHES: watches}
        )
        # The watch starts over with the sensor (as after any options change).
        async_quiet_reload(hass, entry.entry_id)
        return True
    return False


class SafetySensors:
    """Watches the entity registry for new safety sensors of one entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
        """Nothing starts yet."""
        self.hass = hass
        self.entry = entry
        self._pending: set[str] = set()
        self._timer: CALLBACK_TYPE | None = None
        self._unsub: CALLBACK_TYPE | None = None

    @callback
    def start(self) -> None:
        """Listen to new entities."""
        self._unsub = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, self._registry_changed
        )

    @callback
    def stop(self) -> None:
        """Stop listening."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if self._timer is not None:
            self._timer()
            self._timer = None

    @callback
    def _registry_changed(self, event: Event[Any]) -> None:
        if event.data.get("action") != "create":
            return
        self._pending.add(str(event.data.get("entity_id") or ""))
        if self._timer is not None:
            self._timer()
        self._timer = async_call_later(self.hass, SETTLE_SECONDS, self._settled)

    @callback
    def _settled(self, _: datetime) -> None:
        self._timer = None
        pending, self._pending = self._pending, set()
        self.offer(pending)

    def _candidates(self, entity_ids: set[str]) -> list[tuple[str, str, str]]:
        """(entity id, watch key, watch name) of every new sensor with a watch."""
        registry = er.async_get(self.hass)
        watches: dict[str, tuple[str, str]] = {}
        for raw in self.entry.options.get(CONF_WATCHES) or []:
            spec = WatchSpec.from_dict(raw)
            if (kind := watch_family(self.hass, spec)) is not None:
                watches.setdefault(kind, (spec.key, watch_name(self.hass, spec.name)))
        found: list[tuple[str, str, str]] = []
        for entity_id in sorted(entity_ids):
            entry = registry.async_get(entity_id)
            if (
                entry is None
                or entry.disabled_by is not None
                or entry.entity_category is not None
                or entry.platform in SKIP_PLATFORMS
            ):
                continue
            kind = family(self.hass, entity_id)
            if kind is not None and kind in watches:
                found.append((entity_id, *watches[kind]))
        return found

    @callback
    def offer(self, entity_ids: set[str]) -> None:
        """Add new safety sensors (auto) or ask in Repairs (ask)."""
        found = self._candidates(entity_ids)
        if not found:
            return
        auto = (
            self.entry.options.get(CONF_NEW_SAFETY_SENSOR, DEFAULT_NEW_SAFETY_SENSOR)
            == NEW_SENSOR_AUTO
        )
        lang = describe.language(self.hass)
        if not auto:
            for entity_id, key, name in found:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    f"{ISSUE_PREFIX}_{self.entry.entry_id}_{entity_id}",
                    is_fixable=True,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key=ISSUE_PREFIX,
                    translation_placeholders={
                        "sensor": sensor_name(self.hass, entity_id),
                        "watch": name,
                    },
                    data={
                        "entry_id": self.entry.entry_id,
                        "key": key,
                        "entity_id": entity_id,
                        "watch": name,
                    },
                )
            return
        added = [
            f"{sensor_name(self.hass, entity_id)} → {name}"
            for entity_id, key, name in found
            if add_to_watch(self.hass, self.entry, key, entity_id)
        ]
        if added:
            LOGGER.info("New safety sensors joined their watch: %d", len(added))
            persistent_notification.async_create(
                self.hass,
                describe.text(lang, "new_safety_sensor_added", items="; ".join(added)),
                title="WatchFor",
                notification_id=NOTIFICATION_ID.format(self.entry.entry_id),
            )


def issue_data(data: Mapping[str, Any] | None) -> tuple[str, str, str, str]:
    """(entry id, watch key, entity id, watch name) of a new-sensor issue."""
    data = data or {}
    return (
        str(data.get("entry_id") or ""),
        str(data.get("key") or ""),
        str(data.get("entity_id") or ""),
        str(data.get("watch") or ""),
    )
