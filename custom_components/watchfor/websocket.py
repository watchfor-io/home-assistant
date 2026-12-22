"""Websocket commands for the WatchFor card.

``watchfor/status`` returns one snapshot; ``watchfor/subscribe_status``
pushes the same payload whenever it changes (coordinator update or a watch
changing state). Both are readable by any logged-in user — the data is
already visible to them through the entities. With "Administrators only"
(0.6.7), other users get the home's health only: see ``home_health_only``.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import hashlib
import json
from typing import Any, Final

from homeassistant.auth.models import User
from homeassistant.components import websocket_api
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util
import probatio

from . import describe
from .api import Monitor
from .const import (
    DOMAIN,
    LEGACY_HEARTBEATS,
    MAX_CARD_MONITORS,
    SIGNAL_STATUS_UPDATED,
)
from .coordinator import WatchForConfigEntry, monitor_expiry, scrub_target
from .dashboard import async_dashboard_opened
from .device_automation import resolve_device
from .device_trigger import available_triggers
from .extras import TIP_IDS, upcoming_maintenance
from .history import async_get_history, async_watch_incidents
from .host_sensor import host_sensor_ids
from .latest import async_get_latest
from .other_homes import other_homes_line
from .server_charts import RANGES as SERVER_CHART_RANGES, async_get_server_charts
from .silenced import silenced_payload
from .visibility import ADMINS_ONLY_NOTE, monitors_visible

# Open incidents listed for the card (unacknowledged first, newest first).
MAX_CARD_INCIDENTS: Final = 50
# 0.7.5: how often an open card hears a newer "Updated" time and the alive
# ping's when nothing else changed (a poll with the same data tells no
# listener; a ping tells none).
FRESH_PUSH_SECONDS: Final = 30
STATUS_ORDER: Final = {
    "down": 0,
    "degraded": 1,
    "unknown": 2,
    "pending": 3,
    "paused": 4,
    "up": 5,
}


# What a monitor checks, for grouping and icons in the card.
TYPE_CATEGORIES: Final = {
    **dict.fromkeys(
        (
            "http",
            "browser",
            "playwright",
            "sitemap",
            "favicon",
            "cdn",
            "brotli",
            "cms",
            "seo",
            "integrity",
            "safe_browsing",
        ),
        "website",
    ),
    **dict.fromkeys(("api", "mcp", "grpc", "websocket"), "api"),
    "ssl": "ssl",
    **dict.fromkeys(("dns", "rdap"), "dns"),
    **dict.fromkeys(
        ("smtp", "imap", "pop3", "email_roundtrip", "email_policy", "blacklist"),
        "mail",
    ),
    "heartbeat": "heartbeat",
    **dict.fromkeys(
        ("tcp", "udp", "icmp", "mtr", "ntp", "ports", "ftp", "sftp"), "network"
    ),
    "game": "game",
}


def type_category(monitor_type: str) -> str:
    """website, api, ssl, dns, mail, heartbeat, network, game or other."""
    return TYPE_CATEGORIES.get(monitor_type, "other")


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the websocket commands."""
    websocket_api.async_register_command(hass, ws_status)
    websocket_api.async_register_command(hass, ws_subscribe_status)
    websocket_api.async_register_command(hass, ws_history)
    websocket_api.async_register_command(hass, ws_latest)
    websocket_api.async_register_command(hass, ws_watch_incidents)
    websocket_api.async_register_command(hass, ws_dismiss_tip)
    websocket_api.async_register_command(hass, ws_host_metrics)
    websocket_api.async_register_command(hass, ws_dashboard_opened)


def _loaded_entries(
    hass: HomeAssistant, entry_id: str | None
) -> list[WatchForConfigEntry]:
    entries: list[WatchForConfigEntry] = [
        entry
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        if entry_id is None or entry.entry_id == entry_id
    ]
    return entries


def _knows_monitor(entry: WatchForConfigEntry, monitor_id: str) -> bool:
    """A monitor the entry shows, or its home's own monitor (0.6.5).

    In home mode a watch has no monitor of its own: its history and
    incidents are the home monitor's.
    """
    data = entry.runtime_data.coordinator.data
    if data is not None and (
        monitor_id in data.monitors or monitor_id in data.problem_monitors
    ):
        return True
    home = entry.runtime_data.heartbeats.home.monitor_id
    return bool(home) and monitor_id == home


def _reloading(hass: HomeAssistant, entry_id: str | None) -> bool:
    """Return True while a WatchFor entry is between unload and setup."""
    return any(
        entry.state
        in (
            ConfigEntryState.NOT_LOADED,
            ConfigEntryState.SETUP_IN_PROGRESS,
            ConfigEntryState.UNLOAD_IN_PROGRESS,
        )
        and entry.disabled_by is None
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry_id is None or entry.entry_id == entry_id
    )


def _card_status(monitor: Monitor) -> str:
    if monitor.status == "unknown" and monitor.status_reason in ("no_data", "resuming"):
        return "pending"
    if monitor.unconfirmed_failure:
        # As the Status entity, uptime and notifications: no incident, not down.
        return "up"
    return monitor.status


def build_entry_payload(
    hass: HomeAssistant, entry: WatchForConfigEntry
) -> dict[str, Any]:
    """Return the card payload for one organization."""
    runtime = entry.runtime_data
    coordinator = runtime.coordinator
    client = runtime.client
    data = coordinator.data
    registry = er.async_get(hass)
    org_id = runtime.organization_id
    lang = describe.language(hass)

    def entity_for(kind: str, object_id: str, key: str) -> str | None:
        return registry.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{org_id}_{kind}_{object_id}_{key}"
        )

    devices = dr.async_get(hass)

    def device_for(kind: str, object_id: str) -> str | None:
        # The card opens Home Assistant's automation editor for this device.
        device = devices.async_get_device_by_identifier(
            (DOMAIN, f"{kind}_{object_id}"), entry.entry_id
        )
        return device.id if device else None

    offered: dict[str, list[dict[str, Any]]] = {}

    def triggers_for(device_id: str | None, watch_ref: str | None = None) -> list[str]:
        # The card's "Automate…" offers what the automation editor would: a
        # disabled entity's triggers are left out.
        key = device_id or ""
        if key not in offered:
            target = resolve_device(hass, key) if key else None
            offered[key] = available_triggers(target) if target else []
        return [
            item["type"]
            for item in offered[key]
            if watch_ref is None or item.get("entity_id") == watch_ref
        ]

    watches = runtime.heartbeats.watches_payload()
    for watch in watches:
        found = registry.async_get(
            registry.async_get_entity_id(
                "binary_sensor", DOMAIN, f"{org_id}_watch_{watch['id']}"
            )
            or ""
        )
        watch["entity_id"] = found.entity_id if found else None
        watch["device_id"] = runtime.org_device_id
        watch["triggers"] = (
            triggers_for(runtime.org_device_id, found.id) if found else []
        )

    monitors: list[dict[str, Any]] = []
    if data is not None:
        all_monitors = list(data.monitors.values()) + list(
            data.problem_monitors.values()
        )
        all_monitors.sort(
            key=lambda m: (STATUS_ORDER.get(_card_status(m), 9), m.name.casefold())
        )
        now = dt_util.utcnow()
        for monitor in all_monitors[:MAX_CARD_MONITORS]:
            metrics = data.metrics.get(monitor.id)
            expiry = monitor_expiry(data, monitor.id, now)
            incident = None
            if monitor.current_incident is not None:
                current = monitor.current_incident
                full = data.incidents.get(current.id)
                incident = {
                    "id": current.id,
                    "url": client.dashboard_url(f"/incidents/{current.id}"),
                    "title": describe.incident_title(
                        lang, full, rule=runtime.heartbeats.home.rule_label(full)
                    )
                    if full
                    else (current.message or monitor.name),
                    "started_at": current.started_at.isoformat()
                    if current.started_at
                    else None,
                    "acknowledged": current.status == "acknowledged",
                    "severity": current.severity,
                }
            monitors.append(
                {
                    "id": monitor.id,
                    "name": monitor.name,
                    "type": monitor.type,
                    "category": type_category(monitor.type),
                    "target": monitor.target,
                    "status": _card_status(monitor),
                    "response_time_ms": metrics.last_check_duration_ms
                    if metrics
                    else None,
                    "uptime_pct_30d": metrics.uptime_30d if metrics else None,
                    "last_check_at": metrics.last_check_at.isoformat()
                    if metrics and metrics.last_check_at
                    else None,
                    "ssl_days_left": expiry.cert_days_left,
                    "ssl_expires_at": expiry.cert_expires_at.isoformat()
                    if expiry.cert_expires_at
                    else None,
                    "domain_days_left": expiry.domain_days_left,
                    "domain_expires_at": expiry.domain_expires_at.isoformat()
                    if expiry.domain_expires_at
                    else None,
                    "open_incident": incident,
                    "entity_id": entity_for("monitor", monitor.id, "problem"),
                    "device_id": (device_id := device_for("monitor", monitor.id)),
                    "triggers": triggers_for(device_id),
                    "tags": list(monitor.tags),
                    "dashboard_url": client.dashboard_url(f"/monitors/{monitor.id}"),
                    "maintenance": monitor.maintenance,
                    "last_check_failed": monitor.unconfirmed_failure,
                    "in_home_assistant": monitor.id in data.monitors,
                }
            )
    hosts: list[dict[str, Any]] = []
    if data is not None:
        for host in sorted(data.hosts.values(), key=lambda h: h.name.casefold()):
            hosts.append(
                {
                    "id": host.id,
                    "name": host.name,
                    "status": host.status,
                    "cpu_pct": host.cpu_pct,
                    "mem_pct": host.memory_pct,
                    "disk_pct": host.disk_pct,
                    "last_seen_at": host.last_seen_at.isoformat()
                    if host.last_seen_at
                    else None,
                    "entity_id": entity_for("host", host.id, "online"),
                    "device_id": (host_device := device_for("host", host.id)),
                    "triggers": triggers_for(host_device),
                    "dashboard_url": client.dashboard_url(f"/hosts/{host.id}"),
                }
            )
    summary = data.summary if data else None
    incidents = sorted(
        (data.incidents.values() if data else ()),
        key=lambda i: (
            i.status == "acknowledged",
            -(i.started_at.timestamp() if i.started_at else 0),
        ),
    )[:MAX_CARD_INCIDENTS]
    return {
        "entry_id": entry.entry_id,
        "organization": {
            "id": org_id,
            "name": runtime.organization_name,
            "dashboard_url": client.dashboard_url(),
        },
        "updated_at": (data.updated_at if data else dt_util.utcnow()).isoformat(),
        "open_incidents": summary.open_incidents if summary else 0,
        "health_score": summary.health_score if summary else None,
        "monitors_total": summary.monitors_total if summary else 0,
        "monitors_truncated": bool(data and data.monitors_truncated),
        "expiry_pending": data.expiry_pending if data else 0,
        "expiring": [
            {
                "monitor_id": item.monitor_id,
                "name": item.name,
                "kind": item.kind,
                "target": scrub_target(item.target),
                "expires_at": item.expires_at.isoformat() if item.expires_at else None,
                "days_left": item.days_left,
            }
            for item in (summary.expiring if summary else ())
        ],
        "monitors": monitors,
        "incidents": [
            {
                "id": incident.id,
                # 0.7 QA: a home check as named here now (its key, never the
                # rule's name in the language of the day it was made).
                "title": describe.incident_title(
                    lang, incident, rule=runtime.heartbeats.home.rule_label(incident)
                ),
                "monitor_id": incident.monitor_id,
                "monitor_name": incident.monitor_name,
                # 0.7: the alert rule's name. In home mode the rules carry the
                # checks' names, so the card finds a watch's incidents (and
                # whether someone acknowledged them) on the home's monitor.
                "rule_name": incident.rule_name,
                # 0.7 QA: the home check it is about, by key (in any language).
                "check_key": incident.check_key,
                # 0.7.3 review: its reason is the home's own words (the card
                # leads with them), never WatchFor's fixed English.
                "home_words": runtime.heartbeats.home.home_words(incident),
                # 0.7.3 QA: the language its title and reason are in (the
                # card names it in the user's when theirs differs), and the
                # deadline a "must happen by" watch's incident missed.
                "lang": lang,
                "missed_time": runtime.heartbeats.home.missed_time(incident),
                "severity": incident.severity,
                "acknowledged": incident.status == "acknowledged",
                "started_at": incident.started_at.isoformat()
                if incident.started_at
                else None,
                "reason": incident.reason or incident.detected or None,
                "url": client.dashboard_url(f"/incidents/{incident.id}"),
            }
            for incident in incidents
        ],
        "hosts": hosts,
        "watches": watches,
        # 0.6.0: the home in WatchFor (None before it is registered).
        "home": runtime.heartbeats.home.facts(),
        # 0.7: no homes for this organization yet (nothing goes to WatchFor),
        # and what the connection may change there (write, home_only, read).
        "homes_unavailable": runtime.heartbeats.home.unavailable,
        # QA 0.7: an install updated from 0.5/0.6 (its refs kept) is told to
        # stay on 0.6.x while Homes isn't available; a new one isn't.
        "upgraded": LEGACY_HEARTBEATS in entry.data,
        # POST /homes said 403: this connection can't add the home (Repairs
        # offers to reconnect).
        "home_blocked": runtime.heartbeats.home.blocked,
        # 0.7: removed in WatchFor; Repairs offers to add it again.
        "home_removed": runtime.heartbeats.home.removed,
        "access": runtime.access,
        # 0.7: other homes in the organization with a problem (their checks
        # are never shown here): how many, and the Homes page. None: none.
        "other_homes": other_homes_line(data, client),
        # 0.7: the machine Home Assistant runs on (the Host tile and dialog).
        "host": {
            **runtime.heartbeats.host.card(),
            "sensors": host_sensor_ids(hass, runtime.organization_id),
            # One of the home's checks in WatchFor (Home health counts it).
            "check": runtime.heartbeats.home.host_reported(),
        },
        # 0.5.0: Zigbee2MQTT's Availability is off and a sensor here would
        # miss it (the card's calm tip); None when there's nothing to offer.
        "z2m_availability": runtime.heartbeats.z2m.facts(),
        # 0.6.5: integrations that can't reach their device and haven't run
        # for a week: the card's "still offline" nudge (never sent anywhere).
        "long_offline": runtime.heartbeats.long_offline(),
        # 0.5.0: Ignored & paused (muted, ignored, waiting, paused) and its reminder.
        "silenced": silenced_payload(hass, entry),
        "extras": _extras(hass, entry, monitors),
        "available": coordinator.last_update_success,
    }


def _extras(
    hass: HomeAssistant, entry: WatchForConfigEntry, monitors: list[dict[str, Any]]
) -> dict[str, Any]:
    """For "Needs attention" when all is clear: coming up, recently, one tip."""
    runtime = entry.runtime_data
    data = runtime.coordinator.data
    client = runtime.client
    extras = runtime.extras
    shown = [m for m in monitors if m.get("in_home_assistant")]
    devices = {
        device.id
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
    }
    return {
        "maintenance": upcoming_maintenance(
            data.maintenance if data else (),
            {str(m["id"]) for m in shown},
            {str(t).casefold() for m in shown for t in m.get("tags") or []},
            dt_util.utcnow(),
            client.dashboard_url("/maintenance"),
        ),
        "last_resolved": extras.last_resolved if extras else None,
        "usage": extras.usage(devices) if extras else {},
        "tips_dismissed": extras.dismissed if extras else [],
    }


def build_payload(hass: HomeAssistant, entry_id: str | None) -> dict[str, Any]:
    """Return the payload for every loaded organization (or one)."""
    return {
        "entries": [
            build_entry_payload(hass, entry)
            for entry in _loaded_entries(hass, entry_id)
        ]
    }


# ------------------------------------------- who sees monitors (0.6.7)

# What a user who may not see the organization's monitors gets instead.
_HIDDEN: Final[dict[str, Any]] = {
    "organization": None,
    "open_incidents": 0,
    "health_score": None,
    "monitors_total": 0,
    "monitors_truncated": False,
    "expiry_pending": 0,
    "other_homes": None,
}
_HIDDEN_LISTS: Final = ("expiring", "monitors", "incidents", "hosts")


def home_health_only(payload: dict[str, Any]) -> dict[str, Any]:
    """An entry's card payload with the home's health only.

    The watches, their states and Ignored & paused stay; monitors, hosts,
    incidents, expiring items, the organization and WatchFor links go.
    """
    home = payload.get("home")
    return {
        **payload,
        **_HIDDEN,
        **{key: [] for key in _HIDDEN_LISTS},
        # No WatchFor links at all (the home's, where to free a slot, plans).
        "home": {k: None if k.endswith("url") else v for k, v in home.items()}
        if home
        else None,
        "extras": {
            **payload["extras"],
            "maintenance": [],
            "last_resolved": None,
        },
        "monitors_hidden": True,
    }


def build_payload_for(
    hass: HomeAssistant, entry_id: str | None, user: User | None
) -> dict[str, Any]:
    """The payload as ``user`` may see it (home health only where admins-only)."""
    return {
        "entries": [
            _admin_links(
                build_entry_payload(hass, entry)
                if monitors_visible(entry, user)
                else home_health_only(build_entry_payload(hass, entry)),
                user,
            )
            for entry in _loaded_entries(hass, entry_id)
        ]
    }


def _admin_links(payload: dict[str, Any], user: User | None) -> dict[str, Any]:
    """The home's Alerting page for administrators only (0.7.1, as the editor's)."""
    home = payload.get("home")
    if not home or (user is not None and user.is_admin):
        return payload
    return {**payload, "home": {**home, "alerting_url": None}}


def _home_monitor_ids(entry: WatchForConfigEntry) -> set[str]:
    """The home's own monitor: home health."""
    home = entry.runtime_data.heartbeats.home.monitor_id
    return {home} if home else set()


def _monitor_entries(
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    entries: list[WatchForConfigEntry],
) -> list[WatchForConfigEntry] | None:
    """The entries whose monitor the user sees; None after "admins only".

    The home's own monitors are home health: everyone's in both modes.
    """
    visible = [
        entry
        for entry in entries
        if monitors_visible(entry, connection.user)
        or msg["monitor_id"] in _home_monitor_ids(entry)
    ]
    if entries and not visible:
        connection.send_error(
            msg["id"], websocket_api.ERR_UNAUTHORIZED, ADMINS_ONLY_NOTE
        )
        return None
    return visible


@websocket_api.websocket_command(
    {probatio.Required("type"): "watchfor/dashboard_opened"}
)
@websocket_api.async_response
async def ws_dashboard_opened(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """A WatchFor dashboard is on screen (or the card found one): the note goes (0.7.3).

    0.7.4: and stays away after a later setup.
    """
    await async_dashboard_opened(hass)
    connection.send_result(msg["id"], {"dismissed": "add_dashboard"})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/tips/dismiss",
        probatio.Optional("entry_id"): str,
        probatio.Required("tip"): probatio.In(TIP_IDS),
    }
)
@callback
def ws_dismiss_tip(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Close a dashboard tip for good (every user, every device)."""
    entries = _loaded_entries(hass, msg.get("entry_id"))
    if not entries:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    changed = False
    for entry in entries:
        if (extras := entry.runtime_data.extras) is not None:
            changed = extras.dismiss(msg["tip"]) or changed
    if changed:
        async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)
    connection.send_result(msg["id"], {"dismissed": msg["tip"]})


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/status",
        probatio.Optional("entry_id"): str,
    }
)
@callback
def ws_status(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the current status payload."""
    connection.send_result(
        msg["id"], build_payload_for(hass, msg.get("entry_id"), connection.user)
    )


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/subscribe_status",
        probatio.Optional("entry_id"): str,
    }
)
@callback
def ws_subscribe_status(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Push the status payload whenever it changes.

    ``updated_at`` (the last poll of WatchFor) changes at every poll, but a
    poll with the same data tells no listener: it is left out of the
    comparison and goes on its own every ``FRESH_PUSH_SECONDS`` when it moved,
    with whatever else changed unsignalled (the alive ping's time). 0.7.5: an
    open dashboard kept "Updated 3 min ago" and an old last ping until a
    reload.
    """
    entry_id: str | None = msg.get("entry_id")
    last_hash: list[str] = [""]
    last_updated: list[str] = [""]

    @callback
    def push(fresh: bool = False) -> None:
        payload = build_payload_for(hass, entry_id, connection.user)
        if not payload["entries"] and _reloading(hass, entry_id):
            # An options change reloads the entry: keep the last payload on
            # screen instead of flashing "not set up".
            return
        updated = max(
            (str(e.get("updated_at") or "") for e in payload["entries"]), default=""
        )
        digest = hashlib.sha256(
            json.dumps(
                {
                    **payload,
                    "entries": [
                        {k: v for k, v in e.items() if k != "updated_at"}
                        for e in payload["entries"]
                    ],
                },
                sort_keys=True,
                default=str,
            ).encode()
        ).hexdigest()
        if digest == last_hash[0] and not (fresh and updated != last_updated[0]):
            return
        last_hash[0] = digest
        last_updated[0] = updated
        connection.send_message(websocket_api.event_message(msg["id"], payload))

    @callback
    def fresh_tick(_: datetime) -> None:
        push(fresh=True)

    @callback
    def entry_changed(_: ConfigEntryChange, entry: ConfigEntry) -> None:
        # A reload (options saved from the card: Ignore, Stop ignoring, ...)
        # signals its first payload during setup, before the entry counts as
        # loaded (the push above keeps the old one then). Send it as soon as
        # it is loaded, not at WatchFor's next poll (QA: the card waited 87 s).
        if entry.domain == DOMAIN and entry.state is ConfigEntryState.LOADED:
            push()

    # One global signal: it outlives entry reloads and covers entries that
    # load after the card subscribed.
    unsubscribers = [
        async_dispatcher_connect(hass, SIGNAL_STATUS_UPDATED, push),
        async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, entry_changed),
        async_track_time_interval(
            hass,
            fresh_tick,
            timedelta(seconds=FRESH_PUSH_SECONDS),
            name="WatchFor card status",
            cancel_on_shutdown=True,
        ),
    ]

    @callback
    def unsubscribe() -> None:
        for unsub in unsubscribers:
            unsub()

    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])
    push()


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/history",
        probatio.Required("monitor_id"): str,
        probatio.Optional("range", default="24h"): probatio.In(["24h", "7d", "30d"]),
        probatio.Optional("entry_id"): str,
        # 0.7.3: a dialog a person opened (the whole budget), not a card's bars.
        probatio.Optional("on_demand", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_history(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return downsampled response times and uptime bars for one monitor."""
    entries = _monitor_entries(
        connection, msg, _loaded_entries(hass, msg.get("entry_id"))
    )
    if entries is None:
        return
    for entry in entries:
        if _knows_monitor(entry, msg["monitor_id"]) or len(entries) == 1:
            result = await async_get_history(
                hass, entry, msg["monitor_id"], msg["range"], on_demand=msg["on_demand"]
            )
            connection.send_result(msg["id"], result)
            return
    connection.send_error(msg["id"], "not_found", "Unknown monitor")


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/latest",
        probatio.Required("monitor_id"): str,
        probatio.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_latest(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the headline numbers of one monitor's latest check (on demand)."""
    entries = _monitor_entries(
        connection, msg, _loaded_entries(hass, msg.get("entry_id"))
    )
    if entries is None:
        return
    for entry in entries:
        if _knows_monitor(entry, msg["monitor_id"]):
            result = await async_get_latest(hass, entry, msg["monitor_id"])
            connection.send_result(msg["id"], result)
            return
    connection.send_error(msg["id"], "not_found", "Unknown monitor")


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/watch/incidents",
        probatio.Required("watch"): str,
        probatio.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_watch_incidents(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """A home watch's own incidents of the last 30 days (0.6.6)."""
    entries = _loaded_entries(hass, msg.get("entry_id"))
    if not entries:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    # Only the home monitor's incidents of this watch: home health, which
    # stays everyone's with "Administrators only" too (0.6.7), without the
    # links into WatchFor (as in home_health_only).
    result = await async_watch_incidents(hass, entries[0], msg["watch"])
    if not monitors_visible(entries[0], connection.user):
        result = {
            **result,
            "all_url": None,
            "incidents": [{**i, "url": None} for i in result.get("incidents", [])],
        }
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/host/metrics",
        probatio.Required("host_id"): str,
        probatio.Optional("range", default="24h"): probatio.In(SERVER_CHART_RANGES),
        probatio.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_host_metrics(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """A WatchFor server's charts, read when its dialog opens (0.7.1).

    Servers are the organization's, like its monitors: with "Administrators
    only" other users are refused with the same note. Only a server the
    entry lists is read (never an id from elsewhere).
    """
    entries = _loaded_entries(hass, msg.get("entry_id"))
    visible = [entry for entry in entries if monitors_visible(entry, connection.user)]
    if entries and not visible:
        connection.send_error(
            msg["id"], websocket_api.ERR_UNAUTHORIZED, ADMINS_ONLY_NOTE
        )
        return
    for entry in visible:
        data = entry.runtime_data.coordinator.data
        host = data.hosts.get(msg["host_id"]) if data is not None else None
        if host is not None:
            result = await async_get_server_charts(hass, entry, host, msg["range"])
            connection.send_result(msg["id"], result)
            return
    connection.send_error(msg["id"], "not_found", "Unknown host")
