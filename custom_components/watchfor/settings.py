"""Settings the WatchFor dashboard can change in place (administrators only).

Home Assistant has no supported way for a card to open an integration's
options flow at a given step, so the dashboard's settings dialog uses these
two commands instead. They change a few options with the same rules as the
options flow, then reload the entry like the options flow does. Everything
else stays in *Configure*.
"""

from __future__ import annotations

import logging
from typing import Any, Final

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_send
import probatio

from .abandoned import keep_watching, stop_watching, unkeep
from .const import (
    CONF_ABANDON_DISMISSED,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_BATTERY_THRESHOLD,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_IGNORE_MEDIA,
    CONF_MONITOR_SCOPE,
    CONF_MONITOR_TAGS,
    CONF_SHOW_HOSTS,
    CONF_SHOW_MONITORS,
    CONF_SNOOZED_BATTERIES,
    CONF_SNOOZED_DEVICES,
    CONF_UNAVAILABLE_MINUTES,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_UNAVAILABLE_MINUTES,
    DOMAIN,
    SCOPE_ALL,
    SCOPE_NONE,
    SCOPE_TAGS,
    SIGNAL_STATUS_UPDATED,
    SNOOZE_UNTIL_ONLINE,
    SNOOZE_UNTIL_REPLACED,
    TAG_HOME_ASSISTANT,
)
from .coordinator import WatchForConfigEntry
from .describe import entity_name
from .options_flow import (
    QUICK_ALL,
    QUICK_KEEP,
    QUICK_MQTT,
    QUICK_NONE,
    device_integrations_field,
    device_scope_options,
    monitors_options,
)
from .watches import integration_name

LOGGER = logging.getLogger(__name__)

CHANGES_SCHEMA: Final = probatio.Schema(
    {
        probatio.Optional("device_integrations"): [cv.string],
        probatio.Optional("battery_integrations"): [cv.string],
        probatio.Optional("quick", default=QUICK_KEEP): probatio.In(
            [QUICK_KEEP, QUICK_MQTT, QUICK_NONE, QUICK_ALL]
        ),
        probatio.Optional(CONF_BATTERY_THRESHOLD): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=99)
        ),
        probatio.Optional(CONF_MONITOR_SCOPE): probatio.In(
            [SCOPE_ALL, SCOPE_TAGS, SCOPE_NONE]
        ),
        probatio.Optional(CONF_MONITOR_TAGS): [cv.string],
        probatio.Optional(CONF_SHOW_HOSTS): cv.boolean,
        probatio.Optional("exclude_device"): cv.string,
        probatio.Optional("include_device"): cv.string,
        probatio.Optional("exclude_entity"): cv.entity_id,
        probatio.Optional("include_entity"): cv.entity_id,
        # "Looks like you stopped using <integration>": the two answers.
        probatio.Optional("stop_watching"): cv.string,
        probatio.Optional("keep_watching"): cv.string,
        # Undo a "keep watching" (suggest it again if it stays offline).
        probatio.Optional("unkeep"): cv.string,
        # "Ignore" on a device health line (0.3.2).
        probatio.Optional("snooze_device"): cv.string,
        probatio.Optional("unsnooze_device"): cv.string,
        probatio.Optional("snooze_battery"): cv.entity_id,
        probatio.Optional("unsnooze_battery"): cv.entity_id,
        probatio.Optional("exclude_device_integration"): cv.string,
        probatio.Optional(CONF_IGNORE_MEDIA): cv.boolean,
        probatio.Optional(CONF_UNAVAILABLE_MINUTES): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=1440)
        ),
        # Undo: put these options back as they were (None: not set).
        probatio.Optional("restore"): probatio.Schema(
            {
                probatio.Optional(CONF_EXCLUDE_DEVICES): probatio.Any(
                    None, [cv.string]
                ),
                probatio.Optional(CONF_EXCLUDE_ENTITIES): probatio.Any(
                    None, [cv.string]
                ),
                probatio.Optional(CONF_SNOOZED_DEVICES): probatio.Any(
                    None, {cv.string: probatio.In([SNOOZE_UNTIL_ONLINE])}
                ),
                probatio.Optional(CONF_SNOOZED_BATTERIES): probatio.Any(
                    None, {cv.string: probatio.In([SNOOZE_UNTIL_REPLACED])}
                ),
                probatio.Optional(CONF_DEVICE_INTEGRATIONS_EXCLUDED): probatio.Any(
                    None, [cv.string]
                ),
                probatio.Optional(CONF_BATTERY_INTEGRATIONS_EXCLUDED): probatio.Any(
                    None, [cv.string]
                ),
                probatio.Optional(CONF_BATTERY_THRESHOLD): probatio.Any(
                    None,
                    probatio.All(probatio.Coerce(int), probatio.Range(min=1, max=99)),
                ),
                probatio.Optional(CONF_IGNORE_MEDIA): probatio.Any(None, cv.boolean),
                probatio.Optional(CONF_UNAVAILABLE_MINUTES): probatio.Any(
                    None,
                    probatio.All(probatio.Coerce(int), probatio.Range(min=1, max=1440)),
                ),
            }
        ),
    }
)

# What "restore" (undo) may put back: device health's exclusions and limits.
RESTORABLE: Final = (
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_BATTERIES,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_BATTERY_THRESHOLD,
    CONF_IGNORE_MEDIA,
    CONF_UNAVAILABLE_MINUTES,
)


@callback
def async_setup_settings(hass: HomeAssistant) -> None:
    """Register the dashboard's settings commands."""
    websocket_api.async_register_command(hass, ws_settings_get)
    websocket_api.async_register_command(hass, ws_settings_set)


def _entry(hass: HomeAssistant, entry_id: str | None) -> WatchForConfigEntry | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED and (
            entry_id is None or entry.entry_id == entry_id
        ):
            return entry
    return None


def _device_name(devices: dr.DeviceRegistry, device_id: str) -> str | None:
    device = devices.async_get(device_id)
    return (device.name_by_user or device.name) if device else None


def settings_payload(hass: HomeAssistant, entry: WatchForConfigEntry) -> dict[str, Any]:
    """What the settings dialog shows."""
    options = entry.options
    device_excluded = options.get(CONF_DEVICE_INTEGRATIONS_EXCLUDED) or []
    battery_excluded = options.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []
    selector, ticked, _ = device_integrations_field(hass, device_excluded)
    devices = dr.async_get(hass)
    excluded_devices = []
    for device_id in options.get(CONF_EXCLUDE_DEVICES) or []:
        device = devices.async_get(device_id)
        excluded_devices.append(
            {
                "id": device_id,
                "name": (device.name_by_user or device.name) if device else None,
            }
        )
    scope = options.get(CONF_MONITOR_SCOPE, SCOPE_ALL)
    if not options.get(CONF_SHOW_MONITORS, True):
        scope = SCOPE_NONE
    return {
        "entry_id": entry.entry_id,
        "device_health": {
            "integrations": [
                {"domain": o["value"], "label": o["label"]}
                for o in selector.config["options"]
                if isinstance(o, dict)
            ],
            "devices": ticked,
            "batteries": [d for d in ticked if d not in battery_excluded],
            "battery_threshold": int(
                options.get(CONF_BATTERY_THRESHOLD, DEFAULT_BATTERY_THRESHOLD)
            ),
            "excluded_devices": excluded_devices,
            "excluded_entities": list(options.get(CONF_EXCLUDE_ENTITIES) or []),
            # "Ignore until…": back online / battery replaced (0.3.2).
            "snoozed": [
                {
                    "kind": "device",
                    "id": device_id,
                    "name": _device_name(devices, device_id),
                    "until": until,
                }
                for device_id, until in (
                    options.get(CONF_SNOOZED_DEVICES) or {}
                ).items()
            ]
            + [
                {
                    "kind": "battery",
                    "id": entity_id,
                    "name": entity_name(hass, entity_id),
                    "until": until,
                }
                for entity_id, until in (
                    options.get(CONF_SNOOZED_BATTERIES) or {}
                ).items()
            ],
            "ignore_media": bool(options.get(CONF_IGNORE_MEDIA, False)),
            "unavailable_minutes": int(
                options.get(CONF_UNAVAILABLE_MINUTES, DEFAULT_UNAVAILABLE_MINUTES)
            ),
            # Kept although their devices all went offline ("keep watching").
            "kept": [
                {"domain": d, "name": integration_name(hass, d)}
                for d in options.get(CONF_ABANDON_DISMISSED) or []
            ],
        },
        "monitors": {
            "scope": scope,
            "tags": list(options.get(CONF_MONITOR_TAGS) or [TAG_HOME_ASSISTANT]),
            "show_hosts": bool(options.get(CONF_SHOW_HOSTS, True)),
        },
    }


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/settings/get",
        probatio.Optional("entry_id"): str,
    }
)
@callback
def ws_settings_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Current values for the dashboard's settings dialog."""
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    connection.send_result(msg["id"], settings_payload(hass, entry))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/settings/set",
        probatio.Optional("entry_id"): str,
        probatio.Required("changes"): dict,
    }
)
@callback
def ws_settings_set(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Change a few options, with the options flow's rules, and reload."""
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    try:
        changes = CHANGES_SCHEMA(msg["changes"])
    except probatio.Invalid as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    options = dict(entry.options)
    _, ticked, listed = device_integrations_field(
        hass, options.get(CONF_DEVICE_INTEGRATIONS_EXCLUDED) or []
    )
    asked = (
        set(changes.get("device_integrations") or [])
        | set(changes.get("battery_integrations") or [])
        | {
            changes[k]
            for k in ("stop_watching", "keep_watching", "exclude_device_integration")
            if k in changes
        }
    )
    if unknown := sorted(asked - set(listed)):
        connection.send_error(
            msg["id"], "invalid_format", f"Unknown integrations: {', '.join(unknown)}"
        )
        return
    if (
        "device_integrations" in changes
        or "battery_integrations" in changes
        or changes["quick"] != QUICK_KEEP
    ):
        battery_excluded = options.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []
        options.update(
            device_scope_options(
                listed,
                changes.get("device_integrations", ticked),
                changes.get(
                    "battery_integrations",
                    [d for d in ticked if d not in battery_excluded],
                ),
                changes["quick"],
                options,
            )
        )
    if CONF_BATTERY_THRESHOLD in changes:
        options[CONF_BATTERY_THRESHOLD] = changes[CONF_BATTERY_THRESHOLD]
    if any(
        k in changes for k in (CONF_MONITOR_SCOPE, CONF_MONITOR_TAGS, CONF_SHOW_HOSTS)
    ):
        current = settings_payload(hass, entry)["monitors"]
        options.update(
            monitors_options(
                changes.get(CONF_MONITOR_SCOPE, current["scope"]),
                changes.get(CONF_MONITOR_TAGS, current["tags"]),
                changes.get(CONF_SHOW_HOSTS, current["show_hosts"]),
            )
        )
    for key, field, add in (
        ("exclude_device", CONF_EXCLUDE_DEVICES, True),
        ("include_device", CONF_EXCLUDE_DEVICES, False),
        ("exclude_entity", CONF_EXCLUDE_ENTITIES, True),
        ("include_entity", CONF_EXCLUDE_ENTITIES, False),
    ):
        if key not in changes:
            continue
        if (
            field == CONF_EXCLUDE_DEVICES
            and add
            and dr.async_get(hass).async_get(changes[key]) is None
        ):
            connection.send_error(msg["id"], "not_found", "Unknown device")
            return
        current_list = [x for x in options.get(field) or [] if x != changes[key]]
        options[field] = sorted([*current_list, changes[key]] if add else current_list)
    devices = dr.async_get(hass)
    for key, field, until in (
        ("snooze_device", CONF_SNOOZED_DEVICES, SNOOZE_UNTIL_ONLINE),
        ("snooze_battery", CONF_SNOOZED_BATTERIES, SNOOZE_UNTIL_REPLACED),
    ):
        if key not in changes:
            continue
        if field == CONF_SNOOZED_DEVICES and devices.async_get(changes[key]) is None:
            connection.send_error(msg["id"], "not_found", "Unknown device")
            return
        options[field] = {**(options.get(field) or {}), changes[key]: until}
    for key, field in (
        ("unsnooze_device", CONF_SNOOZED_DEVICES),
        ("unsnooze_battery", CONF_SNOOZED_BATTERIES),
    ):
        if key in changes:
            left = {
                k: v for k, v in (options.get(field) or {}).items() if k != changes[key]
            }
            if left:
                options[field] = left
            else:
                options.pop(field, None)
    if "exclude_device_integration" in changes:
        # "Stop checking all <integration> devices": as unticking it in the
        # scope (its batteries go with it, as in the settings dialog).
        domain = changes["exclude_device_integration"]
        battery_excluded = options.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []
        options.update(
            device_scope_options(
                listed,
                [d for d in ticked if d != domain],
                [d for d in ticked if d != domain and d not in battery_excluded],
                QUICK_KEEP,
                options,
            )
        )
    for key in (CONF_IGNORE_MEDIA, CONF_UNAVAILABLE_MINUTES):
        if key in changes:
            options[key] = changes[key]
    for key, value in (changes.get("restore") or {}).items():
        if value is None:
            options.pop(key, None)
        else:
            options[key] = value
    if "stop_watching" in changes:
        options = stop_watching(options, changes["stop_watching"])
    if "keep_watching" in changes:
        options = keep_watching(options, changes["keep_watching"])
    if "unkeep" in changes:
        options = unkeep(options, changes["unkeep"])
    changed = sorted(
        k for k in {*options, *entry.options} if options.get(k) != entry.options.get(k)
    )
    # The way back: what these options were (the card's Undo sends it).
    undo = {k: entry.options.get(k) for k in changed if k in RESTORABLE}
    if changed:
        LOGGER.info(
            "Options changed from the WatchFor dashboard by %s: %s",
            connection.user.name if connection.user else "?",
            ", ".join(changed),
        )
        hass.config_entries.async_update_entry(entry, options=options)
        # Remembering "keep watching" changes nothing that runs: no reload,
        # but the dashboard's suggestion card must update now.
        if changed != [CONF_ABANDON_DISMISSED]:
            hass.config_entries.async_schedule_reload(entry.entry_id)
        else:
            async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)
    connection.send_result(
        msg["id"], {"changed": changed, "undo": {"restore": undo} if undo else None}
    )
