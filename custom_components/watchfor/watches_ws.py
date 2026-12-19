"""Add a watch from the dashboard (0.6.5, administrators only).

``watchfor/watches/catalog`` lists what this home can watch in one click:
sensors found that no watch covers yet ("Water leak: 3 sensors found") and
the built-in checks that are off. ``watchfor/watches/add`` adds one of them
the way the options flow would, then reloads the entry. Any other rule stays
in Configure › Add a watch.
"""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
import probatio

from .const import (
    ALL_PRESETS,
    CONF_HOME,
    CONF_PRESETS,
    CONF_SERVER,
    CONF_WATCHES,
    DEFAULT_SERVER,
    DOMAIN,
    PRESET_ALIVE,
    PRESET_ZIGBEE,
    home_url,
    with_query,
)
from .coordinator import WatchForConfigEntry
from .discovery import Suggestion, async_discover
from .heartbeats import preset_label
from .home import has_home, watch_group
from .quiet import async_quiet_reload
from .watch_edit import (
    EDITABLE,
    GONE_ACTIONS,
    SEVERITIES,
    STALE_BASES,
    TRIGGERS,
    async_state_choices,
    check_watch,
    clean_target,
    editable,
    entity_names,
    shown_value,
    stored_watch,
)
from .watches import CONDITIONS, WatchSpec, resolve_entities
from .zigbee import async_find_coordinators

LOGGER = logging.getLogger(__name__)


@callback
def async_setup_watches_ws(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_catalog)
    websocket_api.async_register_command(hass, ws_add)
    websocket_api.async_register_command(hass, ws_get)
    websocket_api.async_register_command(hass, ws_states)
    websocket_api.async_register_command(hass, ws_update)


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
            # A home needs no monitor per watch: only a read-only connection
            # can't add one (it has no home).
            "can_write": entry.runtime_data.can_change_home,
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
    if not entry.runtime_data.can_change_home:
        connection.send_error(
            msg["id"], "read_only", "The WatchFor connection is read-only"
        )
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
    async_quiet_reload(hass, entry.entry_id)
    connection.send_result(msg["id"], {"added": label})


# ------------------------------------------------- edit a watch (0.7.1)


def _watch(entry: WatchForConfigEntry, watch_id: str) -> dict[str, Any] | None:
    """A watch of your own by its id, as the card has it or as the options do.

    The card knows a watch by its status id ("watch_<id>", the watch's key);
    the options keep "<id>". Either finds it.
    """
    return next(
        (
            dict(w)
            for w in entry.options.get(CONF_WATCHES) or []
            if isinstance(w, dict)
            and w.get("id")
            and watch_id in (w["id"], WatchSpec.from_dict(w).key)
        ),
        None,
    )


def _shown(watch: Mapping[str, Any]) -> dict[str, Any]:
    """The editor's view of a watch, its id as the card knows it (round trips)."""
    return {**editable(watch), "id": WatchSpec.from_dict(watch).key}


def _choices() -> dict[str, list[str]]:
    return {
        "conditions": list(CONDITIONS),
        "severities": list(SEVERITIES),
        "gone_actions": list(GONE_ACTIONS),
        "triggers": list(TRIGGERS),
        "stale_bases": list(STALE_BASES),
    }


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/watches/get",
        probatio.Optional("entry_id"): str,
        probatio.Required("watch_id"): str,
    }
)
@websocket_api.async_response
async def ws_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """A watch of your own's settings, for the dashboard's editor.

    Anyone may read them; only an administrator with a connection that may
    change the home can save (``can_edit``, with the reason when not).
    ``states``: what its sensors can be (``watchfor/watches/states``).
    ``urgency``: WatchFor sets how urgent per group, never from the watch's
    own ``severity`` (QA 0.7.1): its group, and for an administrator the
    home's Alerting tab.
    """
    entry = _entry(hass, msg.get("entry_id"))
    watch = _watch(entry, msg["watch_id"]) if entry is not None else None
    if entry is None or watch is None:
        connection.send_error(msg["id"], "not_found", "No such watch")
        return
    admin = connection.user is not None and connection.user.is_admin
    writable = entry.runtime_data.can_change_home
    shown = _shown(watch)
    ids = resolve_entities(hass, shown["target"], shown["integration"])
    shown["value"] = shown_value(hass, shown["condition"], ids, shown["value"])
    reason = None
    if not admin:
        reason = "admin_only"
    elif not writable:
        reason = "read_only"
    alerting = (
        with_query(
            home_url(
                str(entry.data.get(CONF_SERVER) or DEFAULT_SERVER),
                entry.data.get(CONF_HOME),
            ),
            tab="alerting",
        )
        if admin and has_home(entry)
        else None
    )
    connection.send_result(
        msg["id"],
        {
            "entry_id": entry.entry_id,
            "watch": shown,
            "urgency": {
                "group": watch_group(hass, WatchSpec.from_dict(watch)),
                "url": alerting,
            },
            "choices": _choices(),
            "can_edit": reason is None,
            "reason": reason,
            "entities": entity_names(
                hass,
                shown["target"],
                entry.runtime_data.heartbeats.gone.memory.snapshots,
            ),
            "states": await async_state_choices(hass, ids),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/watches/states",
        probatio.Optional("entry_id"): str,
        probatio.Required("target"): dict,
        probatio.Optional("integration", default=""): str,
    }
)
@websocket_api.async_response
async def ws_states(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """What the editor's chosen sensors can be, as Home Assistant says it.

    Asked again whenever the sensors change in the editor: administrators
    only (the editor is read-only for anyone else; ``get`` gives them the
    watch's own sensors' states).
    """
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    target = clean_target(msg["target"])
    ids = resolve_entities(hass, target, msg["integration"])
    connection.send_result(
        msg["id"],
        {
            "entities": entity_names(
                hass, target, entry.runtime_data.heartbeats.gone.memory.snapshots
            ),
            **await async_state_choices(hass, ids),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/watches/update",
        probatio.Optional("entry_id"): str,
        probatio.Required("watch_id"): str,
        probatio.Required("watch"): dict,
    }
)
@callback
def ws_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save a watch of your own from the dashboard (the options flow's checks).

    Field errors come back as ``{"saved": false, "errors": {field: code}}``.
    Saved: the options change and the entry reloads quietly; its check key
    stays, so WatchFor's check (its history, an open alarm) is the same one.
    """
    entry = _entry(hass, msg.get("entry_id"))
    watch = _watch(entry, msg["watch_id"]) if entry is not None else None
    if entry is None or watch is None:
        connection.send_error(msg["id"], "not_found", "No such watch")
        return
    if not entry.runtime_data.can_change_home:
        connection.send_error(
            msg["id"], "read_only", "The WatchFor connection is read-only"
        )
        return
    fields = {k: v for k, v in msg["watch"].items() if k in EDITABLE}
    cleaned, errors = check_watch(
        {**editable(watch), **fields}, stored_name=str(watch.get("name") or "")
    )
    if errors:
        connection.send_result(msg["id"], {"saved": False, "errors": errors})
        return
    stored = stored_watch(cleaned, previous=watch)
    watches = [
        stored if isinstance(w, dict) and w.get("id") == watch["id"] else w
        for w in entry.options.get(CONF_WATCHES) or []
    ]
    if WatchSpec.from_dict(stored) == WatchSpec.from_dict(watch):
        # Nothing that matters changed: no reload, nothing sent.
        connection.send_result(msg["id"], {"saved": True, "watch": _shown(stored)})
        return
    LOGGER.info(
        "Watch changed from the WatchFor dashboard by %s: %s",
        connection.user.name if connection.user else "?",
        stored.get("name"),
    )
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_WATCHES: watches}
    )
    async_quiet_reload(hass, entry.entry_id)
    connection.send_result(msg["id"], {"saved": True, "watch": _shown(stored)})
