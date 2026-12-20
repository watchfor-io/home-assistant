"""Zigbee coordinators: Zigbee2MQTT bridges and ZHA.

When the coordinator is down every Zigbee device goes unavailable at once.
The "Zigbee coordinator" watch turns that into one clear alert, and device
health then skips the coordinator's devices instead of listing each of them.

* Zigbee2MQTT (2.x): a device by manufacturer ``Zigbee2MQTT``, model
  ``Bridge``, with a ``connectivity`` binary sensor "Connection state"
  (unique id ``bridge_<ieee>_connection_state_<base topic>``; ``on`` while
  the bridge reports ``online``). Its devices name the bridge as their
  ``via_device``. The entity belongs to the MQTT integration, so MQTT not
  running means the bridge can't be reached either.
* ZHA: its config entry. Not loaded = the radio can't be reached; an open
  ZHA repair = ZHA itself reports a problem.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util

Z2M_MANUFACTURER: Final = "Zigbee2MQTT"
Z2M_BRIDGE_MODEL: Final = "Bridge"
ZHA_DOMAIN: Final = "zha"
KIND_Z2M: Final = "z2m"
KIND_ZHA: Final = "zha"

ONLINE: Final = "online"
OFFLINE: Final = "offline"
UNAVAILABLE: Final = "unavailable"
MQTT_NOT_LOADED: Final = "mqtt_not_loaded"
NO_ENTITY: Final = "no_entity"
NOT_LOADED: Final = "not_loaded"
REPAIR: Final = "repair"
STARTING: Final = "starting"

# 0.7.2 review: the ZHA entries seen running since Home Assistant started,
# and when last (``coordinator_status`` notes them, for every home of this
# Home Assistant). Only such a ZHA counts as down: the Zigbee watch reports
# it, Device health and the watches hold what it hides. One that never runs
# is usually a leftover (the radio moved to Zigbee2MQTT); System health still
# reports it. When it was last seen running is when it went, as near as is
# known (each watch that reports it looks every minute): "since" for ZHA.
ZHA_RAN: Final = "watchfor_zha_ran"
# 0.7.2 review (round 2): the ZHA coordinators the Zigbee watch saw down and
# keeps across a restart (key → since when): still counted while away after a
# restart, before running again (the radio still unplugged), never taken for
# a leftover nor "Online" beside a Zigbee2MQTT bridge.
ZHA_DOWN: Final = "watchfor_zha_down"


@dataclass(frozen=True, slots=True)
class ZigbeeCoordinator:
    """One coordinator found in this home."""

    key: str
    kind: str
    name: str
    device_id: str | None = None
    entity_id: str | None = None
    config_entry_id: str | None = None


@dataclass(frozen=True, slots=True)
class CoordinatorStatus:
    """``online`` True/False, or None while it can't be told (starting)."""

    online: bool | None
    detail: str
    since: datetime | None = None


@callback
def async_find_coordinators(hass: HomeAssistant) -> list[ZigbeeCoordinator]:
    """Every Zigbee2MQTT bridge and ZHA entry of this home (no I/O)."""
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    found: list[ZigbeeCoordinator] = []
    for device in devices.devices:
        if (
            device.disabled_by is not None
            or device.manufacturer != Z2M_MANUFACTURER
            or device.model != Z2M_BRIDGE_MODEL
        ):
            continue
        entity_id: str | None = None
        entry_id: str | None = None
        for entity in er.async_entries_for_device(entities, device.id):
            device_class = entity.device_class or entity.original_device_class
            if entity.domain == "binary_sensor" and (
                "_connection_state_" in entity.unique_id
                or device_class == "connectivity"
            ):
                entity_id = entity.entity_id
                entry_id = entity.config_entry_id
                break
        found.append(
            ZigbeeCoordinator(
                key=f"{KIND_Z2M}:{device.id}",
                kind=KIND_Z2M,
                name=device.name_by_user or device.name or "Zigbee2MQTT Bridge",
                device_id=device.id,
                entity_id=entity_id,
                config_entry_id=entry_id,
            )
        )
    found.extend(
        ZigbeeCoordinator(
            key=f"{KIND_ZHA}:{entry.entry_id}",
            kind=KIND_ZHA,
            name="ZHA",
            config_entry_id=entry.entry_id,
        )
        for entry in hass.config_entries.async_entries(ZHA_DOMAIN)
        if entry.disabled_by is None
    )
    return found


@callback
def coordinator_status(
    hass: HomeAssistant, coordinator: ZigbeeCoordinator
) -> CoordinatorStatus:
    """Whether the coordinator works right now."""
    entry = (
        hass.config_entries.async_get_entry(coordinator.config_entry_id)
        if coordinator.config_entry_id
        else None
    )
    if coordinator.kind == KIND_Z2M:
        if (
            entry is not None
            and entry.disabled_by is None
            and entry.state is not ConfigEntryState.LOADED
        ):
            if entry.state in (
                ConfigEntryState.SETUP_IN_PROGRESS,
                ConfigEntryState.UNLOAD_IN_PROGRESS,
            ):
                return CoordinatorStatus(None, STARTING)
            return CoordinatorStatus(False, MQTT_NOT_LOADED)
        if coordinator.entity_id is None:
            return CoordinatorStatus(False, NO_ENTITY)
        state = hass.states.get(coordinator.entity_id)
        if state is None:
            return CoordinatorStatus(False, UNAVAILABLE)
        if state.state == "on":
            return CoordinatorStatus(True, ONLINE, state.last_changed)
        if state.state == "off":
            return CoordinatorStatus(False, OFFLINE, state.last_changed)
        return CoordinatorStatus(False, UNAVAILABLE, state.last_changed)

    if entry is None or entry.disabled_by is not None:
        return CoordinatorStatus(None, NOT_LOADED)
    if entry.state is ConfigEntryState.LOADED:
        # Running, also with a repair (0.7.2 review: noted before it).
        ran: dict[str, datetime] = hass.data.setdefault(ZHA_RAN, {})
        ran[coordinator.key] = dt_util.utcnow()
        hass.data.get(ZHA_DOWN, {}).pop(coordinator.key, None)
        for issue in ir.async_get(hass).issues.values():
            if (
                issue.domain == ZHA_DOMAIN
                and issue.active
                and issue.dismissed_version is None
            ):
                return CoordinatorStatus(False, REPAIR)
        return CoordinatorStatus(True, ONLINE)
    if entry.state in (
        ConfigEntryState.SETUP_IN_PROGRESS,
        ConfigEntryState.UNLOAD_IN_PROGRESS,
    ):
        return CoordinatorStatus(None, STARTING)
    # Down since it was last seen running, else since the Zigbee watch saw it
    # go (kept across a restart); None: not known.
    return CoordinatorStatus(
        False,
        NOT_LOADED,
        hass.data.get(ZHA_RAN, {}).get(coordinator.key)
        or hass.data.get(ZHA_DOWN, {}).get(coordinator.key),
    )


@callback
def zha_ran(hass: HomeAssistant, coordinator: ZigbeeCoordinator) -> bool:
    """Whether this ZHA counts (0.7.2): seen running since Home Assistant started.

    0.7.2 review (round 2): or down since before it, as the Zigbee watch kept
    it: one rule for the Zigbee watch, Device health and the watches.
    """
    return coordinator.key in hass.data.get(
        ZHA_RAN, {}
    ) or coordinator.key in hass.data.get(ZHA_DOWN, {})


@callback
def zha_still_down(hass: HomeAssistant, key: str) -> bool:
    """A ZHA coordinator (by key) still in Home Assistant and not running (0.7.2 review, round 6).

    Round 8: only a ZHA entry (Device health asks about every failing entry).
    """
    kind, _, entry_id = key.partition(":")
    if kind != KIND_ZHA:
        return False
    entry = hass.config_entries.async_get_entry(entry_id)
    return (
        entry is not None
        and entry.domain == ZHA_DOMAIN
        and entry.disabled_by is None
        and entry.state is not ConfigEntryState.LOADED
    )


@callback
def note_zha_down(
    hass: HomeAssistant, down: Mapping[str, datetime], gone: Iterable[str] = ()
) -> None:
    """The Zigbee watch's record of coordinators down (and those back), for all."""
    kept: dict[str, datetime] = hass.data.setdefault(ZHA_DOWN, {})
    for key in gone:
        kept.pop(key, None)
    for key, since in down.items():
        kept.setdefault(key, since)
