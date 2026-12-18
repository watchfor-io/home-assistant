"""Actions (services): incidents, monitors and maintenance windows.

All actions change things in WatchFor, so they are admin-only.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, NoReturn

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.service import async_register_admin_service
import probatio

from .api import WatchForConflictError, WatchForError, WatchForForbiddenError
from .const import CONF_HEARTBEATS, CONF_HOME, CONF_OUTSIDE_MONITORS, DOMAIN
from .coordinator import WatchForConfigEntry
from .heartbeats import monitor_name

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_INCIDENT_ID = "incident_id"
ATTR_MONITOR_ID = "monitor_id"
ATTR_DEVICE_ID = "device_id"
ATTR_DURATION = "duration"
ATTR_NAME = "name"
ATTR_WINDOW_ID = "window_id"

SERVICE_ACKNOWLEDGE = "acknowledge_incident"
SERVICE_RESOLVE = "resolve_incident"
SERVICE_PAUSE = "pause_monitor"
SERVICE_RESUME = "resume_monitor"
SERVICE_CHECK_NOW = "check_now"
SERVICE_START_MAINTENANCE = "start_maintenance"
SERVICE_COMPLETE_MAINTENANCE = "complete_maintenance"

_ENTRY = {probatio.Optional(ATTR_CONFIG_ENTRY_ID): cv.string}

INCIDENT_SCHEMA = probatio.Schema(
    {
        **_ENTRY,
        probatio.Optional(ATTR_INCIDENT_ID): probatio.Coerce(int),
        probatio.Optional(ATTR_MONITOR_ID): cv.string,
        probatio.Optional(ATTR_DEVICE_ID): cv.string,
    }
)
MONITOR_SCHEMA = probatio.Schema(
    {
        **_ENTRY,
        probatio.Optional(ATTR_MONITOR_ID): cv.string,
        probatio.Optional(ATTR_DEVICE_ID): cv.string,
    }
)
START_MAINTENANCE_SCHEMA = probatio.Schema(
    {
        **_ENTRY,
        probatio.Optional(ATTR_DURATION, default=30): probatio.All(
            probatio.Coerce(int), probatio.Range(min=5, max=43200)
        ),
        probatio.Optional(ATTR_NAME): cv.string,
        probatio.Optional(ATTR_DEVICE_ID): probatio.All(
            probatio.EnsureList(), [cv.string]
        ),
        probatio.Optional(ATTR_MONITOR_ID): probatio.All(
            probatio.EnsureList(), [cv.string]
        ),
    }
)
COMPLETE_MAINTENANCE_SCHEMA = probatio.Schema(
    {**_ENTRY, probatio.Optional(ATTR_WINDOW_ID): cv.string}
)


def _entry(hass: HomeAssistant, call: ServiceCall) -> WatchForConfigEntry:
    entry_id = call.data.get(ATTR_CONFIG_ENTRY_ID)
    entries: list[WatchForConfigEntry] = hass.config_entries.async_entries(DOMAIN)
    if entry_id:
        entries = [e for e in entries if e.entry_id == entry_id]
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="entry_not_found"
            )
    loaded = [e for e in entries if e.state is ConfigEntryState.LOADED]
    if not loaded:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="entry_not_loaded"
        )
    if len(loaded) > 1 and not entry_id:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="entry_ambiguous"
        )
    return loaded[0]


def _monitor_ids(
    hass: HomeAssistant, call: ServiceCall, *, required: bool
) -> list[str]:
    ids: list[str] = []
    raw_ids = call.data.get(ATTR_MONITOR_ID)
    if isinstance(raw_ids, str):
        ids.append(raw_ids)
    elif raw_ids:
        ids.extend(raw_ids)
    raw_devices = call.data.get(ATTR_DEVICE_ID)
    devices = [raw_devices] if isinstance(raw_devices, str) else list(raw_devices or [])
    registry = dr.async_get(hass)
    for device_id in devices:
        device = registry.async_get(device_id)
        found = False
        for pair in device.identifiers if device else ():
            if not (isinstance(pair, (tuple, list)) and len(pair) >= 2):
                continue
            domain, identifier = pair[0], pair[1]
            if (
                domain == DOMAIN
                and isinstance(identifier, str)
                and identifier.startswith("monitor_")
            ):
                ids.append(identifier.removeprefix("monitor_"))
                found = True
        if not found:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_a_monitor",
                translation_placeholders={"device_id": device_id},
            )
    if required and not ids:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="monitor_required"
        )
    return ids


def _raise(err: WatchForError) -> NoReturn:
    if isinstance(err, WatchForForbiddenError):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="forbidden",
            translation_placeholders={"error": err.message[:200]},
        ) from err
    if isinstance(err, WatchForConflictError):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="conflict",
            translation_placeholders={"error": err.message[:200]},
        ) from err
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="action_failed",
        translation_placeholders={"error": err.message[:200]},
    ) from err


async def _incident_id(
    entry: WatchForConfigEntry, hass: HomeAssistant, call: ServiceCall
) -> int:
    if (incident_id := call.data.get(ATTR_INCIDENT_ID)) is not None:
        return int(incident_id)
    ids = _monitor_ids(hass, call, required=False)
    if not ids:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="incident_required"
        )
    data = entry.runtime_data.coordinator.data
    for incident in data.incidents.values() if data else ():
        if incident.monitor_id == ids[0] and incident.status != "resolved":
            return incident.id
    monitor = data.monitors.get(ids[0]) if data else None
    if monitor and monitor.current_incident:
        return monitor.current_incident.id
    try:
        open_incidents = await entry.runtime_data.client.list_incidents(
            monitor_id=ids[0], status="firing", max_items=1
        )
    except WatchForError as err:
        _raise(err)
    if not open_incidents:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_open_incident"
        )
    return open_incidents[0].id


async def _acknowledge(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    entry = _entry(hass, call)
    incident_id = await _incident_id(entry, hass, call)
    try:
        incident = await entry.runtime_data.client.acknowledge_incident(incident_id)
    except WatchForError as err:
        _raise(err)
    await entry.runtime_data.coordinator.async_request_full_refresh()
    return {"incident_id": incident.id, "status": incident.status}


async def _resolve(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    entry = _entry(hass, call)
    incident_id = await _incident_id(entry, hass, call)
    try:
        incident = await entry.runtime_data.client.resolve_incident(incident_id)
    except WatchForError as err:
        _raise(err)
    await entry.runtime_data.coordinator.async_request_full_refresh()
    return {"incident_id": incident.id, "status": incident.status}


async def _monitor_action(
    hass: HomeAssistant, call: ServiceCall, action: str
) -> ServiceResponse:
    entry = _entry(hass, call)
    client = entry.runtime_data.client
    results: list[dict[str, Any]] = []
    for monitor_id in _monitor_ids(hass, call, required=True):
        try:
            if action == SERVICE_PAUSE:
                monitor = await client.pause_monitor(monitor_id)
                results.append({"monitor_id": monitor_id, "status": monitor.status})
            elif action == SERVICE_RESUME:
                monitor = await client.resume_monitor(monitor_id)
                results.append({"monitor_id": monitor_id, "status": monitor.status})
            else:
                message = await client.check_now(monitor_id)
                results.append({"monitor_id": monitor_id, "message": message})
        except WatchForError as err:
            _raise(err)
    await entry.runtime_data.coordinator.async_request_full_refresh()
    return {"monitors": results}  # type: ignore[dict-item]


async def _start_maintenance(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    entry = _entry(hass, call)
    ids = _monitor_ids(hass, call, required=False)
    data = entry.runtime_data.coordinator.data
    if not ids and data is not None:
        ids = list(data.monitors)
    name = call.data.get(ATTR_NAME) or monitor_name(hass, "Maintenance", entry.options)
    try:
        window = await entry.runtime_data.client.create_maintenance_window(
            name,
            duration_minutes=call.data[ATTR_DURATION],
            monitor_ids=ids or None,
            monitor_tags=None if ids else [MAINTENANCE_TAG],
            description="Started from Home Assistant",
        )
    except WatchForError as err:
        _raise(err)
    await entry.runtime_data.coordinator.async_request_full_refresh(maintenance=True)
    return {
        "window_id": window.id,
        "name": window.name,
        "duration_minutes": window.duration_minutes,
        "monitors": len(ids),
    }


# The tag maintenance covers when started with no monitor list.
MAINTENANCE_TAG = "home-assistant"


def _install_monitors(entry: WatchForConfigEntry) -> set[str]:
    """The monitors this install made: per watch, its home, from outside."""
    ids = {
        str(ref.get("monitor_id"))
        for ref in (entry.data.get(CONF_HEARTBEATS) or {}).values()
        if isinstance(ref, Mapping) and ref.get("monitor_id")
    }
    ids.update(str(m) for m in entry.data.get(CONF_OUTSIDE_MONITORS) or [])
    if home_id := str((entry.data.get(CONF_HOME) or {}).get("monitor_id") or ""):
        ids.add(home_id)
    return ids


async def _complete_maintenance(
    hass: HomeAssistant, call: ServiceCall
) -> ServiceResponse:
    entry = _entry(hass, call)
    client = entry.runtime_data.client
    completed: list[str] = []
    try:
        if window_id := call.data.get(ATTR_WINDOW_ID):
            await client.complete_maintenance_window(window_id)
            completed.append(window_id)
        else:
            # Windows Home Assistant started (by name or note), and of this
            # install only: over its monitors (by id), never another
            # install's "Home · …" or one you planned in WatchFor.
            ours = _install_monitors(entry)
            prefixes = (monitor_name(hass, ""), monitor_name(hass, "", entry.options))
            for window in await client.list_maintenance_windows(state="active"):
                named_here = window.name.startswith(prefixes)
                started_here = named_here or (window.description or "").startswith(
                    "Started from Home Assistant"
                )
                # Started by tag (WatchFor had no monitor list yet): ours by
                # name and the tag, as it covers no monitors by id.
                by_tag = (
                    named_here
                    and not window.monitor_ids
                    and MAINTENANCE_TAG in window.monitor_tags
                )
                if by_tag or (started_here and set(window.monitor_ids) & ours):
                    await client.complete_maintenance_window(window.id)
                    completed.append(window.id)
    except WatchForError as err:
        _raise(err)
    await entry.runtime_data.coordinator.async_request_full_refresh(maintenance=True)
    return {"completed": completed}  # type: ignore[dict-item]


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""

    async def acknowledge(call: ServiceCall) -> ServiceResponse:
        return await _acknowledge(hass, call)

    async def resolve(call: ServiceCall) -> ServiceResponse:
        return await _resolve(hass, call)

    async def pause(call: ServiceCall) -> ServiceResponse:
        return await _monitor_action(hass, call, SERVICE_PAUSE)

    async def resume(call: ServiceCall) -> ServiceResponse:
        return await _monitor_action(hass, call, SERVICE_RESUME)

    async def check_now(call: ServiceCall) -> ServiceResponse:
        return await _monitor_action(hass, call, SERVICE_CHECK_NOW)

    async def start_maintenance(call: ServiceCall) -> ServiceResponse:
        return await _start_maintenance(hass, call)

    async def complete_maintenance(call: ServiceCall) -> ServiceResponse:
        return await _complete_maintenance(hass, call)

    for name, func, schema in (
        (SERVICE_ACKNOWLEDGE, acknowledge, INCIDENT_SCHEMA),
        (SERVICE_RESOLVE, resolve, INCIDENT_SCHEMA),
        (SERVICE_PAUSE, pause, MONITOR_SCHEMA),
        (SERVICE_RESUME, resume, MONITOR_SCHEMA),
        (SERVICE_CHECK_NOW, check_now, MONITOR_SCHEMA),
        (SERVICE_START_MAINTENANCE, start_maintenance, START_MAINTENANCE_SCHEMA),
        (
            SERVICE_COMPLETE_MAINTENANCE,
            complete_maintenance,
            COMPLETE_MAINTENANCE_SCHEMA,
        ),
    ):
        async_register_admin_service(
            hass,
            DOMAIN,
            name,
            func,
            schema=schema,
            supports_response=SupportsResponse.OPTIONAL,
        )
