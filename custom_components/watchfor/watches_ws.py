"""Add a watch from the dashboard (0.6.5, administrators only).

``watchfor/watches/catalog`` lists what this home can watch in one click:
sensors found that no watch covers yet ("Water leak: 3 sensors found") and
the built-in checks that are off. ``watchfor/watches/add`` adds one of them
the way the options flow would, then reloads the entry. Any other rule stays
in Configure › Add a watch.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
import probatio

from .const import (
    ALL_PRESETS,
    CONF_PRESETS,
    CONF_WATCHES,
    DOMAIN,
    PRESET_ALIVE,
    PRESET_ZIGBEE,
)
from .coordinator import WatchForConfigEntry
from .discovery import Suggestion, async_discover
from .heartbeats import preset_label
from .zigbee import async_find_coordinators

LOGGER = logging.getLogger(__name__)


@callback
def async_setup_watches_ws(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_catalog)
    websocket_api.async_register_command(hass, ws_add)


def _entry(hass: HomeAssistant, entry_id: str | None) -> WatchForConfigEntry | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED and (
            entry_id is None or entry.entry_id == entry_id
        ):
            return entry
    return None


def _found(hass: HomeAssistant, entry: WatchForConfigEntry) -> dict[str, Suggestion]:
    """Suggestions whose sensors no watch covers yet."""
    existing = {
        tuple(sorted((w.get("target") or {}).get("entity_id") or []))
        for w in entry.options.get(CONF_WATCHES) or []
    }
    return {
        s.key: s
        for s in async_discover(hass)
        if tuple(sorted(s.spec["target"]["entity_id"])) not in existing
    }


def _builtin(hass: HomeAssistant, entry: WatchForConfigEntry) -> list[str]:
    """Built-in checks that are off (Zigbee only with a coordinator)."""
    presets = entry.options.get(CONF_PRESETS) or {}
    has_zigbee = bool(async_find_coordinators(hass))
    return [
        key
        for key in ALL_PRESETS
        if key != PRESET_ALIVE
        and not presets.get(key)
        and (key != PRESET_ZIGBEE or has_zigbee)
    ]


def _plan_full(entry: WatchForConfigEntry) -> bool:
    """No WatchFor monitor left for a new watch (a home needs none)."""
    runtime = entry.runtime_data
    if runtime.heartbeats.home.active:
        return False
    plan = runtime.coordinator.plan
    return (
        plan is not None and plan.monitors_left is not None and (plan.monitors_left < 1)
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/watches/catalog",
        probatio.Optional("entry_id"): str,
    }
)
@callback
def ws_catalog(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """What can be added in one click."""
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    connection.send_result(
        msg["id"],
        {
            "entry_id": entry.entry_id,
            "found": [
                {
                    "key": s.key,
                    "label": s.label,
                    "found": s.found,
                    "preview": s.preview,
                    "count": s.count,
                }
                for s in _found(hass, entry).values()
            ],
            "builtin": [
                {"key": key, "label": preset_label(hass, key)}
                for key in _builtin(hass, entry)
            ],
            "can_write": entry.runtime_data.can_write,
            "plan_full": _plan_full(entry),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/watches/add",
        probatio.Optional("entry_id"): str,
        probatio.Exclusive("suggestion", "what"): str,
        probatio.Exclusive("preset", "what"): str,
    }
)
@callback
def ws_add(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Add one found suggestion or turn one built-in check on; reload."""
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    if not entry.runtime_data.can_write:
        connection.send_error(
            msg["id"], "read_only", "The WatchFor connection is read-only"
        )
        return
    if _plan_full(entry):
        connection.send_error(msg["id"], "plan_full", "No WatchFor monitor left")
        return
    options = dict(entry.options)
    if (key := msg.get("preset")) is not None:
        if key not in _builtin(hass, entry):
            connection.send_error(msg["id"], "not_found", "No such built-in check")
            return
        options[CONF_PRESETS] = {**(options.get(CONF_PRESETS) or {}), key: True}
        label = preset_label(hass, key)
    elif (
        suggestion := _found(hass, entry).get(msg.get("suggestion") or "")
    ) is not None:
        options[CONF_WATCHES] = [*(options.get(CONF_WATCHES) or []), suggestion.spec]
        label = suggestion.label
    else:
        connection.send_error(msg["id"], "not_found", "Nothing like that to add")
        return
    LOGGER.info(
        "Watch added from the WatchFor dashboard by %s: %s",
        connection.user.name if connection.user else "?",
        label,
    )
    hass.config_entries.async_update_entry(entry, options=options)
    hass.config_entries.async_schedule_reload(entry.entry_id)
    connection.send_result(msg["id"], {"added": label})
