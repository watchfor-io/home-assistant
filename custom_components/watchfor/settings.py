"""Settings the WatchFor dashboard can change in place (administrators only).

Home Assistant has no supported way for a card to open an integration's
options flow at a given step, so the dashboard's settings dialog uses these
two commands instead. They change a few options with the same rules as the
options flow, then reload the entry like the options flow does. Everything
else stays in *Configure*.
"""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any, Final

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
import probatio

from .abandoned import keep_watching, stop_watching, unkeep
from .addons import ADDON_CHANGES, addon_undo, apply_addon_changes
from .cant_check import SENSOR_CHANGES, apply_sensor_changes, sensor_undo
from .const import (
    CONF_ABANDON_DISMISSED,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_BATTERY_THRESHOLD,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    CONF_EXCLUDE_CONFIG_ENTRIES,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_IGNORE_MEDIA,
    CONF_INTEGRATION_GRACE_MINUTES,
    CONF_MEDIA_COUNTED,
    CONF_MONITOR_SCOPE,
    CONF_MONITOR_TAGS,
    CONF_SHOW_HOSTS,
    CONF_SHOW_MONITORS,
    CONF_SNOOZED_BATTERIES,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_ENTRIES,
    CONF_UNAVAILABLE_MINUTES,
    CONF_UPDATE_DAYS,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_IGNORE_MEDIA,
    DEFAULT_INTEGRATION_GRACE_MINUTES,
    DEFAULT_UNAVAILABLE_MINUTES,
    DEFAULT_UPDATE_DAYS,
    DOMAIN,
    PRESET_DEVICE_HEALTH,
    SCOPE_ALL,
    SCOPE_NONE,
    SCOPE_TAGS,
    SIGNAL_STATUS_UPDATED,
    SNOOZE_UNTIL_LOADED,
    SNOOZE_UNTIL_ONLINE,
    SNOOZE_UNTIL_REPLACED,
    TAG_HOME_ASSISTANT,
)
from .coordinator import WatchForConfigEntry
from .describe import entity_name
from .errorlog import ERROR_LOG_CHANGES, apply_error_log_changes, error_log_undo
from .host import CONF_HOST, HOST_CHANGES_SCHEMA, HOST_STORED_SCHEMA, apply_host_changes
from .options_flow import (
    QUICK_ALL,
    QUICK_KEEP,
    QUICK_MQTT,
    QUICK_NONE,
    device_integrations_field,
    device_scope_options,
    monitors_options,
)
from .quiet import async_quiet_reload
from .silenced import SilencedMemo
from .watches import DeviceHealthEvaluator, entry_display_name, integration_name

LOGGER = logging.getLogger(__name__)

_THRESHOLD = probatio.All(probatio.Coerce(int), probatio.Range(min=1, max=99))
_MINUTES = probatio.All(probatio.Coerce(int), probatio.Range(min=1, max=1440))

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
        # "Count it anyway": a TV, speaker or console counted although the
        # switch above is on (0.4.5), and its way back.
        probatio.Optional("count_media_device"): cv.string,
        probatio.Optional("uncount_media_device"): cv.string,
        probatio.Optional(CONF_UNAVAILABLE_MINUTES): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=1440)
        ),
        # A failing integration (0.6.5): ignored for good, or until it's back
        # (loaded again) or for some hours; and the ways back.
        probatio.Optional("exclude_config_entry"): cv.string,
        probatio.Optional("include_config_entry"): cv.string,
        probatio.Optional("snooze_config_entry"): cv.string,
        probatio.Optional("snooze_hours"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=168)
        ),
        # The Undo of a stop: the snooze as it was.
        probatio.Optional("snooze_until"): cv.string,
        probatio.Optional("unsnooze_config_entry"): cv.string,
        # System health (0.6.5): updates count after this many days.
        probatio.Optional(CONF_UPDATE_DAYS): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=365)
        ),
        # 0.7: the host's limits (and on/off), as the card's Settings › Host.
        probatio.Optional(CONF_HOST): HOST_CHANGES_SCHEMA,
        # 0.7: a watch's sensors ignored while they can't report.
        **SENSOR_CHANGES,
        # 0.7.2, System health: an integration's error log and an app.
        **ERROR_LOG_CHANGES,
        **ADDON_CHANGES,
        # Undo of "stop checking all <integration> devices".
        probatio.Optional("include_device_integration"): cv.string,
        probatio.Optional("include_battery_integration"): cv.string,
        # Undo of a scalar Ignore (threshold, TVs and speakers, offline
        # after): put the old value back only if it is still what that
        # Ignore set (None: not set).
        probatio.Optional("restore_if"): probatio.Schema(
            {
                probatio.Optional(CONF_BATTERY_THRESHOLD): {
                    probatio.Required("expect"): probatio.Any(None, _THRESHOLD),
                    probatio.Required("value"): probatio.Any(None, _THRESHOLD),
                },
                probatio.Optional(CONF_IGNORE_MEDIA): {
                    probatio.Required("expect"): probatio.Any(None, cv.boolean),
                    probatio.Required("value"): probatio.Any(None, cv.boolean),
                },
                probatio.Optional(CONF_UNAVAILABLE_MINUTES): {
                    probatio.Required("expect"): probatio.Any(None, _MINUTES),
                    probatio.Required("value"): probatio.Any(None, _MINUTES),
                },
                probatio.Optional(CONF_HOST): {
                    probatio.Required("expect"): probatio.Any(None, HOST_STORED_SCHEMA),
                    probatio.Required("value"): probatio.Any(None, HOST_STORED_SCHEMA),
                },
            }
        ),
    }
)

# Scalars an Ignore can set; their Undo is compare-and-swap.
UNDO_SCALARS: Final = (
    CONF_BATTERY_THRESHOLD,
    CONF_IGNORE_MEDIA,
    CONF_UNAVAILABLE_MINUTES,
    CONF_HOST,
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


def _media_left_out(entry: WatchForConfigEntry) -> list[tuple[str, str, str]]:
    runner = entry.runtime_data.heartbeats.runners.get(PRESET_DEVICE_HEALTH)
    evaluator = runner.evaluator if runner else None
    return (
        list(evaluator.media_left_out)
        if isinstance(evaluator, DeviceHealthEvaluator)
        else []
    )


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
            "ignore_media": bool(options.get(CONF_IGNORE_MEDIA, DEFAULT_IGNORE_MEDIA)),
            # Offline TVs, speakers and consoles that switch leaves out now,
            # and those counted anyway (0.4.5).
            "not_counted": [
                {"id": device_id, "name": name, "kind": kind}
                for device_id, name, kind in _media_left_out(entry)
            ],
            "counted_media": [
                {"id": device_id, "name": _device_name(devices, device_id)}
                for device_id in options.get(CONF_MEDIA_COUNTED) or []
            ],
            "unavailable_minutes": int(
                options.get(CONF_UNAVAILABLE_MINUTES, DEFAULT_UNAVAILABLE_MINUTES)
            ),
            # Kept although their devices all went offline ("keep watching").
            "kept": [
                {"domain": d, "name": integration_name(hass, d)}
                for d in options.get(CONF_ABANDON_DISMISSED) or []
            ],
        },
        # 0.6.5: System health's own settings and the integrations left out.
        "system_health": {
            "update_days": int(options.get(CONF_UPDATE_DAYS, DEFAULT_UPDATE_DAYS)),
            "integration_grace_minutes": int(
                options.get(
                    CONF_INTEGRATION_GRACE_MINUTES, DEFAULT_INTEGRATION_GRACE_MINUTES
                )
            ),
            "ignored": [
                {
                    "id": entry_id,
                    "name": entry_display_name(hass, entry_id),
                    "until": None,
                }
                for entry_id in options.get(CONF_EXCLUDE_CONFIG_ENTRIES) or []
            ]
            + [
                {
                    "id": entry_id,
                    "name": entry_display_name(hass, entry_id),
                    "until": until,
                }
                for entry_id, until in (options.get(CONF_SNOOZED_ENTRIES) or {}).items()
            ],
        },
        "monitors": {
            "scope": scope,
            "tags": list(options.get(CONF_MONITOR_TAGS) or [TAG_HOME_ASSISTANT]),
            "show_hosts": bool(options.get(CONF_SHOW_HOSTS, True)),
        },
        # 0.7: the machine Home Assistant runs on (its limits, in % / min / GB).
        "host": entry.runtime_data.heartbeats.host.settings(),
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
            for k in (
                "stop_watching",
                "keep_watching",
                "exclude_device_integration",
                "include_device_integration",
                "include_battery_integration",
            )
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
    if CONF_UPDATE_DAYS in changes:
        options[CONF_UPDATE_DAYS] = changes[CONF_UPDATE_DAYS]
    if CONF_HOST in changes:
        options[CONF_HOST] = apply_host_changes(options, changes[CONF_HOST])
    apply_sensor_changes(options, changes, dt_util.utcnow())
    apply_error_log_changes(options, changes)
    apply_addon_changes(options, changes)
    for key in ("exclude_config_entry", "snooze_config_entry"):
        if key in changes and hass.config_entries.async_get_entry(changes[key]) is None:
            connection.send_error(msg["id"], "not_found", "Unknown integration")
            return
    for key, add in (("exclude_config_entry", True), ("include_config_entry", False)):
        if key in changes:
            ignored_entries = [
                x
                for x in options.get(CONF_EXCLUDE_CONFIG_ENTRIES) or []
                if x != changes[key]
            ]
            if add:
                ignored_entries.append(changes[key])
            if ignored_entries:
                options[CONF_EXCLUDE_CONFIG_ENTRIES] = sorted(ignored_entries)
            else:
                options.pop(CONF_EXCLUDE_CONFIG_ENTRIES, None)
    if "snooze_config_entry" in changes:
        until = changes.get("snooze_until") or (
            (dt_util.utcnow() + timedelta(hours=changes["snooze_hours"])).isoformat()
            if "snooze_hours" in changes
            else SNOOZE_UNTIL_LOADED
        )
        options[CONF_SNOOZED_ENTRIES] = {
            **(options.get(CONF_SNOOZED_ENTRIES) or {}),
            changes["snooze_config_entry"]: until,
        }
    if "unsnooze_config_entry" in changes:
        left_snoozed = {
            k: v
            for k, v in (options.get(CONF_SNOOZED_ENTRIES) or {}).items()
            if k != changes["unsnooze_config_entry"]
        }
        if left_snoozed:
            options[CONF_SNOOZED_ENTRIES] = left_snoozed
        else:
            options.pop(CONF_SNOOZED_ENTRIES, None)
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
    if (
        "include_device_integration" in changes
        or "include_battery_integration" in changes
    ):
        # Undo of "stop checking all <integration> devices", on today's scope.
        battery_excluded = options.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []
        devices_on = list(ticked)
        batteries_on = [d for d in ticked if d not in battery_excluded]
        if (domain := changes.get("include_device_integration")) and (
            domain not in devices_on
        ):
            devices_on.append(domain)
        if (
            (domain := changes.get("include_battery_integration"))
            and domain in devices_on
            and domain not in batteries_on
        ):
            batteries_on.append(domain)
        options.update(
            device_scope_options(listed, devices_on, batteries_on, QUICK_KEEP, options)
        )
    for key, add in (("count_media_device", True), ("uncount_media_device", False)):
        if key not in changes:
            continue
        if add and devices.async_get(changes[key]) is None:
            connection.send_error(msg["id"], "not_found", "Unknown device")
            return
        counted = [
            d for d in options.get(CONF_MEDIA_COUNTED) or [] if d != changes[key]
        ]
        if add:
            counted.append(changes[key])
        if counted:
            options[CONF_MEDIA_COUNTED] = sorted(counted)
        else:
            options.pop(CONF_MEDIA_COUNTED, None)
    for key in (CONF_IGNORE_MEDIA, CONF_UNAVAILABLE_MINUTES):
        if key in changes:
            options[key] = changes[key]
    # A scalar's Undo only if nothing changed it since ("changed since").
    skipped: list[str] = []
    for key, swap in (changes.get("restore_if") or {}).items():
        if entry.options.get(key) != swap["expect"]:
            skipped.append(key)
        elif swap["value"] is None:
            options.pop(key, None)
        else:
            options[key] = swap["value"]
    if "stop_watching" in changes:
        options = stop_watching(options, changes["stop_watching"])
    if "keep_watching" in changes:
        options = keep_watching(options, changes["keep_watching"])
    if "unkeep" in changes:
        options = unkeep(options, changes["unkeep"])
    changed = sorted(
        k for k in {*options, *entry.options} if options.get(k) != entry.options.get(k)
    )
    undo = {
        **_undo(entry.options, options, changes, ticked),
        **sensor_undo(entry.options, changes),
        **error_log_undo(entry.options, changes),
        **addon_undo(entry.options, changes),
    }
    if changed:
        LOGGER.info(
            "Options changed from the WatchFor dashboard by %s: %s",
            connection.user.name if connection.user else "?",
            ", ".join(changed),
        )
        hass.config_entries.async_update_entry(entry, options=options)
        # Ignored & paused (0.5.0): who left it out, for the card.
        memo = SilencedMemo(entry.runtime_data.extras)
        for key, prefix in (
            ("exclude_device", "exd"),
            ("exclude_entity", "exe"),
            ("snooze_device", "dev"),
            ("snooze_battery", "bat"),
            ("exclude_config_entry", "exi"),
            ("snooze_config_entry", "sni"),
            # 0.7.2: an integration's error log, an app.
            ("ignore_error_log", "exr"),
            ("snooze_error_log", "snr"),
            ("ignore_addon", "exa"),
            ("snooze_addon", "sna"),
        ):
            if key in changes and connection.user is not None:
                memo.note_by(f"{prefix}:{changes[key]}", connection.user.name or "?")
        # 0.7: sensors ignored while they can't report (one or several).
        for key, prefix in (("snooze_sensor", "sns"), ("ignore_sensor", "exs")):
            for entity_id in changes.get(key) or []:
                if connection.user is not None:
                    memo.note_by(f"{prefix}:{entity_id}", connection.user.name or "?")
        # Remembering "keep watching" changes nothing that runs: no reload,
        # but the dashboard's suggestion card must update now.
        if changed != [CONF_ABANDON_DISMISSED]:
            async_quiet_reload(hass, entry.entry_id)
        else:
            async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)
    connection.send_result(
        msg["id"], {"changed": changed, "undo": undo or None, "skipped": skipped}
    )


def _undo(
    before: Any, after: dict[str, Any], changes: dict[str, Any], ticked: list[str]
) -> dict[str, Any]:
    """The way back from what this change did - a delta, never a snapshot.

    An older Undo must not wipe a later Ignore: each exclusion or snooze is
    taken back on its own, on the options as they are then; a scalar only if
    it still holds what this change set.
    """
    undo: dict[str, Any] = {}

    def added(field: str, value: str) -> bool:
        return value not in (before.get(field) or []) and value in (
            after.get(field) or []
        )

    def removed(field: str, value: str) -> bool:
        return value in (before.get(field) or []) and value not in (
            after.get(field) or []
        )

    for key, field, back in (
        ("exclude_device", CONF_EXCLUDE_DEVICES, "include_device"),
        ("exclude_entity", CONF_EXCLUDE_ENTITIES, "include_entity"),
        ("snooze_device", CONF_SNOOZED_DEVICES, "unsnooze_device"),
        ("snooze_battery", CONF_SNOOZED_BATTERIES, "unsnooze_battery"),
        ("count_media_device", CONF_MEDIA_COUNTED, "uncount_media_device"),
    ):
        if key in changes and added(field, changes[key]):
            undo[back] = changes[key]
    # The way back from "Include again" / "Don't count it" (inline Undo).
    for key, field, back in (
        ("include_device", CONF_EXCLUDE_DEVICES, "exclude_device"),
        ("include_entity", CONF_EXCLUDE_ENTITIES, "exclude_entity"),
        ("unsnooze_device", CONF_SNOOZED_DEVICES, "snooze_device"),
        ("unsnooze_battery", CONF_SNOOZED_BATTERIES, "snooze_battery"),
        ("uncount_media_device", CONF_MEDIA_COUNTED, "count_media_device"),
    ):
        if key in changes and removed(field, changes[key]):
            undo[back] = changes[key]
    # An integration (0.6.5): ignored for good / again, snoozed / not.
    entry_id = changes.get("exclude_config_entry")
    if entry_id and added(CONF_EXCLUDE_CONFIG_ENTRIES, entry_id):
        undo["include_config_entry"] = entry_id
    entry_id = changes.get("include_config_entry")
    if entry_id and removed(CONF_EXCLUDE_CONFIG_ENTRIES, entry_id):
        undo["exclude_config_entry"] = entry_id
    snoozed_before = before.get(CONF_SNOOZED_ENTRIES) or {}
    entry_id = changes.get("snooze_config_entry")
    if entry_id and entry_id not in snoozed_before:
        undo["unsnooze_config_entry"] = entry_id
    entry_id = changes.get("unsnooze_config_entry")
    if entry_id and entry_id in snoozed_before:
        undo["snooze_config_entry"] = entry_id
        undo["snooze_until"] = snoozed_before[entry_id]
    if (domain := changes.get("exclude_device_integration")) and domain in ticked:
        undo["include_device_integration"] = domain
        if domain not in (before.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []):
            undo["include_battery_integration"] = domain
    for key in UNDO_SCALARS:
        if key in changes and after.get(key) != before.get(key):
            undo.setdefault("restore_if", {})[key] = {
                "expect": after.get(key),
                "value": before.get(key),
            }
    return undo
