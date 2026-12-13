"""Shared lookups for WatchFor device triggers, conditions and actions.

Device automations work from what Home Assistant already has (the device and
entity registries, entity states and the integration's events), so they cost
no extra requests to WatchFor and keep working while the integration starts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN
from .coordinator import WatchForConfigEntry

type DeviceKind = Literal["monitor", "host", "organization"]

# Settings the automation editor asks for (shown with the type's translation).
CONF_DAYS = "days"
CONF_PERCENT = "percent"
CONF_DURATION = "duration"
DEFAULT_DAYS = 14
DEFAULT_PERCENT = 90
DEFAULT_DURATION = 30

# Monitor entity keys (see sensor.py / binary_sensor.py).
KEY_STATUS = "status"
KEY_SSL_DAYS = "ssl_days_left"
KEY_DOMAIN_DAYS = "domain_days_left"
KEY_PROBLEM = "problem"
# Host entity key and the rounded disk use it carries (not recorded).
KEY_ONLINE = "online"
ATTR_DISK_USED = "disk_used_percent"


@dataclass(frozen=True)
class DeviceTarget:
    """A WatchFor device and the integration's enabled entities on it."""

    device_id: str
    kind: DeviceKind
    object_id: str
    config_entry_ids: frozenset[str]
    # Entity key → entity_id (monitors and hosts).
    entities: dict[str, str] = field(default_factory=dict)
    # Watches on the organization device: entity_id → registry entry id.
    watches: dict[str, str] = field(default_factory=dict)


def resolve_device(hass: HomeAssistant, device_id: str) -> DeviceTarget | None:
    """Return what the device is and which of our entities it has, or None."""
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        return None
    kind: DeviceKind | None = None
    object_id = ""
    for domain, identifier in device.identifiers:
        if domain != DOMAIN:
            continue
        for prefix, found in (
            ("monitor_", "monitor"),
            ("host_", "host"),
            ("org_", "organization"),
        ):
            if identifier.startswith(prefix):
                kind, object_id = found, identifier.removeprefix(prefix)  # type: ignore[assignment]
    if kind is None:
        return None
    entities: dict[str, str] = {}
    watches: dict[str, str] = {}
    registry = er.async_get(hass)
    # Disabled entities are left out (they have no state to act on).
    for entry in er.async_entries_for_device(registry, device_id):
        if entry.platform != DOMAIN:
            continue
        unique_id = entry.unique_id
        if kind == "organization":
            if "_watch_" in unique_id:
                watches[entry.entity_id] = entry.id
            continue
        marker = f"_{kind}_{object_id}_"
        if marker in unique_id:
            entities[unique_id.rsplit(marker, 1)[1]] = entry.entity_id
    return DeviceTarget(
        device_id=device_id,
        kind=kind,
        object_id=object_id,
        # One config entry per device (HA 2026.12+), several only when composite.
        config_entry_ids=frozenset(device.config_entries)
        if device.is_composite_device
        else frozenset({device.config_entry_id}),
        entities=entities,
        watches=watches,
    )


def loaded_entry(
    hass: HomeAssistant, target: DeviceTarget
) -> WatchForConfigEntry | None:
    """The loaded config entry the device belongs to (None while starting)."""
    for entry_id in target.config_entry_ids:
        entry = hass.config_entries.async_get_entry(entry_id)
        if (
            entry is not None
            and entry.domain == DOMAIN
            and entry.state is ConfigEntryState.LOADED
        ):
            return entry
    return None


def has_open_incident(hass: HomeAssistant, target: DeviceTarget) -> bool:
    """True while the monitor has an incident that isn't resolved."""
    entry = loaded_entry(hass, target)
    data = entry.runtime_data.coordinator.data if entry else None
    if data is None:
        return False
    if any(
        incident.monitor_id == target.object_id and incident.status != "resolved"
        for incident in data.incidents.values()
    ):
        return True
    monitor = data.monitors.get(target.object_id)
    return bool(monitor and monitor.current_incident)


def number_state(hass: HomeAssistant, entity_id: str | None) -> float | None:
    """An entity's numeric state, or None when unknown."""
    state = hass.states.get(entity_id) if entity_id else None
    if state is None:
        return None
    try:
        return float(state.state)
    except ValueError:
        return None
