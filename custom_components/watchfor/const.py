"""Constants for the WatchFor integration."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
import logging
import re
from typing import Any, Final
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from homeassistant.const import Platform

from .api.client import normalize_server, same_origin

DOMAIN: Final = "watchfor"
LOGGER: Final = logging.getLogger(__package__)
VERSION: Final = "0.7.1"
USER_AGENT: Final = f"WatchFor-HomeAssistant/{VERSION}"

DEFAULT_SERVER: Final = "https://watchfor.io"
SIGNUP_PATH: Final = "/auth/sign-up?ref=home-assistant"
API_KEYS_PATH: Final = "/dashboard/organization/settings?tab=api-keys"
PRIVACY_URL: Final = "https://watchfor.io/home-assistant-monitoring#privacy"
PRICING_URL: Final = "https://watchfor.io/pricing"
DOCS_URL: Final = "https://watchfor.io/docs/integrations/home-assistant"
# Set by the config flow for the entry it just created: monitor and host
# devices then appear only after the "Done" dialog (which would otherwise
# list every monitor of the organization under "Name and assign").
DATA_FRESH_SETUP: Final = "watchfor_fresh_setup"
NEW_DEVICE_HOLD_SECONDS: Final = 120

PLATFORMS: Final = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.SENSOR,
    Platform.SWITCH,
]

# ----------------------------------------------------------------- entry data
CONF_AUTH_TYPE: Final = "auth_type"
AUTH_API_KEY: Final = "api_key"
AUTH_OAUTH: Final = "oauth"
CONF_SERVER: Final = "server"
CONF_ORGANIZATION_ID: Final = "organization_id"
CONF_ORGANIZATION_NAME: Final = "organization_name"
CONF_CLIENT_ID: Final = "client_id"
CONF_OUTSIDE_MONITORS: Final = "outside_monitors"
# The sidebar dashboard this entry created (never one the user made).
CONF_DASHBOARD_ID: Final = "dashboard_id"
# One home, one channel: the home WatchFor knows this install as
# (``home.py``): its id, its own ping URL and its state.
CONF_HOME: Final = "home"
# 0.7: what the connection may change in WatchFor (chosen at connect when the
# server offers "Read + this home only").
CONF_ACCESS: Final = "access"
ACCESS_WRITE: Final = "write"
ACCESS_HOME_ONLY: Final = "home_only"
ACCESS_READ: Final = "read"
# What a monitor per watch needed (0.5.x/0.6.x): entry data and options 0.7
# never reads and never removes, so going back to 0.6.x finds them as they
# were (rollback, entry minor version 2).
# 0.5/0.6's monitor per watch refs ({key: {monitor_id, ping_url}}): 0.7 reads
# only their monitor ids (never shown) and, without a home, removes them with
# the entry as 0.6.x did.
LEGACY_HEARTBEATS: Final = "heartbeats"
LEGACY_DATA_KEYS: Final = (
    LEGACY_HEARTBEATS,
    "removed_monitors",
    "sensor_groups",
    "sensor_key_salt",
)
LEGACY_OPTION_KEYS: Final = ("silence_minutes", "send_entity_ids")


def legacy_monitor_ids(data: Mapping[str, Any]) -> list[str]:
    """The monitor ids 0.6's refs name, the home's own monitor left out."""
    refs = data.get(LEGACY_HEARTBEATS)
    home = data.get(CONF_HOME)
    own = str(home.get("monitor_id") or "") if isinstance(home, Mapping) else ""
    if not isinstance(refs, Mapping):
        return []
    ids = (
        str(ref["monitor_id"])
        for ref in refs.values()
        if isinstance(ref, Mapping) and ref.get("monitor_id")
    )
    return [m for m in dict.fromkeys(ids) if m != own]


# ------------------------------------------------------------------- options
CONF_PRESETS: Final = "presets"
PRESET_ALIVE: Final = "alive"
PRESET_BACKUPS: Final = "backups"
PRESET_DEVICE_HEALTH: Final = "device_health"
PRESET_SYSTEM_HEALTH: Final = "system_health"
PRESET_ZIGBEE: Final = "zigbee"
ALL_PRESETS: Final = (
    PRESET_ALIVE,
    PRESET_BACKUPS,
    PRESET_DEVICE_HEALTH,
    PRESET_SYSTEM_HEALTH,
    PRESET_ZIGBEE,
)

CONF_SHOW_MONITORS: Final = "show_monitors"
CONF_MONITOR_SCOPE: Final = "monitor_scope"
SCOPE_ALL: Final = "all"
SCOPE_TAGS: Final = "tags"
SCOPE_NONE: Final = "none"
CONF_MONITOR_TAGS: Final = "monitor_tags"
CONF_SHOW_HOSTS: Final = "show_hosts"
CONF_SIDEBAR_DASHBOARD: Final = "sidebar_dashboard"

CONF_WATCHES: Final = "watches"
CONF_EXTRA_TAGS: Final = "extra_tags"
CONF_POLL_INTERVAL: Final = "poll_interval"
CONF_RESTART_GRACE_MINUTES: Final = "restart_grace_minutes"
CONF_UNAVAILABLE_MINUTES: Final = "unavailable_minutes"
CONF_INCLUDE_UNKNOWN: Final = "include_unknown"
CONF_BATTERY_THRESHOLD: Final = "battery_threshold"
# 0.6.0: a battery this low is critical (a second, more urgent level); the
# battery of a device a Safety watch watches has its own, higher limit.
CONF_BATTERY_CRITICAL: Final = "battery_critical"
CONF_BATTERY_CRITICAL_SAFETY: Final = "battery_critical_safety"
CONF_EXCLUDE_ENTITIES: Final = "exclude_entities"
CONF_EXCLUDE_DEVICES: Final = "exclude_devices"
# 0.6.5: integrations (config entries) System health doesn't count.
CONF_EXCLUDE_CONFIG_ENTRIES: Final = "exclude_config_entries"
CONF_UPDATE_DAYS: Final = "update_days"
CONF_BACKUP_MAX_AGE_HOURS: Final = "backup_max_age_hours"
CONF_INTEGRATION_GRACE_MINUTES: Final = "integration_grace_minutes"
CONF_VOICE_ACKNOWLEDGE: Final = "voice_acknowledge"
# 0.6.7: Assist may change WatchFor (acknowledge, maintenance, set up) — for
# administrators, and only once an administrator turned this on.
CONF_ASSIST_ACTIONS: Final = "assist_actions"
# 0.6.7: who sees the organization's monitors, hosts and incidents in the
# card, the sidebar dashboard and Assist. Home health is everyone's.
CONF_MONITORS_VISIBLE_TO: Final = "monitors_visible_to"
VISIBLE_EVERYONE: Final = "everyone"
VISIBLE_ADMINS: Final = "admins"
# Structured reports also list the sensors that are fine (within 10 KB).
CONF_REPORT_OK_ITEMS: Final = "report_ok_items"
# Private mode (0.6.0, off unless chosen): reports carry verdicts and counts
# only — no sensor, device, area or integration names, no entity ids, no
# battery %, and the person's own watches go as "Watch 1", "Watch 2" …
CONF_PRIVATE_MODE: Final = "private_mode"
# Entry data: the mode the from-outside checks were last named for.
CONF_NAMES_PRIVATE: Final = "names_private"
# Device health scope: integrations left out (new integrations are watched)
# and whether devices of disabled/not-loaded/removed integrations count.
CONF_DEVICE_INTEGRATIONS_EXCLUDED: Final = "device_integrations_excluded"
# Integrations whose batteries device health leaves out (a subset of the
# device scope). Missing on entries made before 0.2.2: batteries then follow
# the device scope, as before.
CONF_BATTERY_INTEGRATIONS_EXCLUDED: Final = "battery_integrations_excluded"
# Integrations the person chose to keep watching although their devices all
# went offline at once ("Keep watching" on the suggestion).
CONF_ABANDON_DISMISSED: Final = "abandoned_dismissed"
# New installs: a phone's battery running low is normal, not device health.
DEFAULT_BATTERY_INTEGRATIONS_EXCLUDED: Final = ("mobile_app",)
CONF_IGNORE_ORPHANED: Final = "ignore_orphaned"
# Zigbee coordinator watch: coordinators left out (keys from coordinators.py).
CONF_COORDINATORS_EXCLUDED: Final = "coordinators_excluded"
# Device health "Ignore until…" (0.3.2): device id → "until_online", battery
# entity id → "until_replaced". Device health clears them itself once the
# device has been back for a while or the battery was replaced.
CONF_SNOOZED_DEVICES: Final = "snoozed_devices"
CONF_SNOOZED_BATTERIES: Final = "snoozed_batteries"
SNOOZE_UNTIL_ONLINE: Final = "until_online"
SNOOZE_UNTIL_REPLACED: Final = "until_replaced"
# 0.6.5: an integration (config entry) left out until it is loaded again.
CONF_SNOOZED_ENTRIES: Final = "snoozed_config_entries"
SNOOZE_UNTIL_LOADED: Final = "until_loaded"
# Device health: TVs, speakers and consoles switched off are not offline.
CONF_IGNORE_MEDIA: Final = "ignore_media_devices"
# On unless someone turned it off (0.3.3; absent = on, new and older installs).
DEFAULT_IGNORE_MEDIA: Final = True
# "Count it anyway": media devices counted as offline although that switch is on.
CONF_MEDIA_COUNTED: Final = "media_counted_devices"
# When sensors disappear (0.5.0): what a watch does when every sensor it
# names is gone from Home Assistant, when only some are, and whether a
# waiting watch takes a new matching sensor by itself.
CONF_GONE_ALL: Final = "gone_all"
CONF_GONE_SOME: Final = "gone_some"
CONF_GONE_NEW_SENSOR: Final = "gone_new_sensor"
GONE_CRITICAL: Final = "critical"
GONE_WARNING: Final = "warning"
GONE_NOTIFY: Final = "notify"
GONE_NOTICE: Final = "notice"
GONE_ALL_MODES: Final = (GONE_CRITICAL, GONE_WARNING, GONE_NOTIFY)
GONE_SOME_MODES: Final = (GONE_NOTICE, GONE_WARNING)
DEFAULT_GONE_ALL: Final = GONE_WARNING
DEFAULT_GONE_SOME: Final = GONE_NOTICE
NEW_SENSOR_ASK: Final = "ask"
NEW_SENSOR_AUTO: Final = "auto"
DEFAULT_GONE_NEW_SENSOR: Final = NEW_SENSOR_ASK
# 0.6.0: a newly paired leak, smoke/gas/CO or door/window sensor joins the
# Safety watch of its kind by itself ("auto"), or Repairs asks first.
CONF_NEW_SAFETY_SENSOR: Final = "new_safety_sensor"
DEFAULT_NEW_SAFETY_SENSOR: Final = NEW_SENSOR_AUTO
# Where a person fixes it (Home Assistant's generic Repairs link).
REPAIRS_URL: Final = "https://my.home-assistant.io/redirect/repairs/"
# The same page from inside Home Assistant (0.6.5): a notification or the
# card lands on it directly, without the My Home Assistant redirect. What
# WatchFor gets (a report's fix link, a summary) keeps REPAIRS_URL: it is
# opened outside Home Assistant.
REPAIRS_PATH: Final = "/config/repairs"


def integration_url(domain: str) -> str:
    """Home Assistant's page of one integration (its entries, enable/delete)."""
    return f"https://my.home-assistant.io/redirect/integration/?domain={domain}"


def entry_page_url(domain: str, entry_id: str) -> str:
    """One config entry on its integration's page, from inside Home Assistant."""
    return (
        f"/config/integrations/integration/{quote(domain, safe='')}"
        f"#config_entry={quote(entry_id, safe='')}"
    )


def with_query(url: str, **params: str) -> str:
    """``url`` with these query parameters (merged with any it has)."""
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update(params)
    return urlunsplit(parts._replace(query=urlencode(query)))


# Text from WatchFor (names, reasons, errors) inside a Markdown description:
# escaped, one line, cut, and never a bare address that becomes a link.
# Brackets are escaped, so "(" and ")" can't make a link and stay as they are;
# "@" is, so an e-mail address is never a mailto: link (0.6.7).
_MARKDOWN_SPECIAL: Final = str.maketrans({c: f"\\{c}" for c in "\\`*_[]<>#|~@"})
_CONTROL_RE: Final = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
_AUTOLINK_RE: Final = re.compile(r"(?i)://|www\.")
MARKDOWN_TEXT_MAX: Final = 300
# A link from WatchFor shown as a Markdown link: nothing that could end the
# link early or start another one.
_LINK_RE: Final = re.compile(r"[A-Za-z0-9._~:/?#@!$&+,;=%-]{1,2000}", re.ASCII)


def markdown_text(value: object, limit: int = MARKDOWN_TEXT_MAX) -> str:
    """Text shown in a Markdown description exactly as written (0.6.7).

    ``o***@…`` is no bold and ``[x](y)`` no link: every Markdown character
    is escaped, line breaks and control characters become a space (no new
    heading, list or quote), ``https://…`` and ``www.…`` stay text, and at
    most ``limit`` characters are shown.
    """
    text = _CONTROL_RE.sub(" ", str(value)).strip()
    if len(text) > limit:
        text = f"{text[: limit - 1].rstrip()}…"
    text = text.translate(_MARKDOWN_SPECIAL)
    return _AUTOLINK_RE.sub(
        lambda m: m.group().replace("/", "\\/").replace(".", "\\."), text
    )


def link_safe(url: str) -> bool:
    """Only characters that keep a Markdown link (and an href) what it says."""
    return bool(_LINK_RE.fullmatch(url))


def page_link(url: str) -> str | None:
    """An http(s) address or a path of Home Assistant itself, else None.

    Never ``javascript:`` or another scheme, never ``//host`` (another
    site), never a character that could end the Markdown link it goes into.
    """
    if url.startswith("/") and not url.startswith("//"):
        return url if link_safe(url) else None
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018 - raises on a broken port or IPv6 address
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return None
    return url if link_safe(url) and "@" not in parts.netloc else None


def server_link(url: object, server: str, built: str) -> str:
    """A link WatchFor sent, used only when it is on this install's server.

    Another host or scheme, or a character that would break the Markdown
    link it goes into: ``built``, the same page's link made here.
    """
    text = str(url or "")
    if text and same_origin(text, server) and link_safe(text):
        return text
    return built


def backoff(current: float, first: float, most: float) -> float:
    """The next wait after a failure: ``first``, then doubling up to ``most``."""
    return min(max(current * 2, first), most)


def home_url(server: str, home: Mapping[str, Any] | None) -> str:
    """The home's page in WatchFor (0.6.7: never a link from another host).

    WatchFor's ``dashboard_url`` when it is on the entry's server (it may
    carry the organization in its query), else built here from the home id;
    the homes list without one.
    """
    home = home or {}
    base = f"{normalize_server(server)}/dashboard/organization/homes"
    home_id = str(home.get("id") or "")
    built = f"{base}/{quote(home_id, safe='')}" if home_id else base
    return server_link(home.get("dashboard_url"), server, built)


DEFAULT_POLL_INTERVAL: Final = 60
MIN_POLL_INTERVAL: Final = 30
DEFAULT_RESTART_GRACE_MINUTES: Final = 15
DEFAULT_UNAVAILABLE_MINUTES: Final = 15
DEFAULT_BATTERY_THRESHOLD: Final = 20
DEFAULT_BATTERY_CRITICAL: Final = 5
DEFAULT_BATTERY_CRITICAL_SAFETY: Final = 10
DEFAULT_UPDATE_DAYS: Final = 14
DEFAULT_BACKUP_MAX_AGE_HOURS: Final = 72
DEFAULT_INTEGRATION_GRACE_MINUTES: Final = 15
# A Zigbee coordinator (bridge or radio) counts as down after this long.
COORDINATOR_GRACE: Final = timedelta(minutes=2)

# Organizations up to this size show every monitor and host by default.
SMART_SCOPE_LIMIT: Final = 25
# Hard caps on devices created in Home Assistant (bounded memory + registry).
MAX_MONITOR_DEVICES: Final = 200
MAX_HOST_DEVICES: Final = 50
# The card payload lists at most this many monitors (problems first).
MAX_CARD_MONITORS: Final = 200

TAG_HOME_ASSISTANT: Final = "home-assistant"

# Sidebar dashboard (a storage dashboard using the card's strategy).
DASHBOARD_URL_PATH: Final = "watchfor"
DASHBOARD_TITLE: Final = "WatchFor"
DASHBOARD_ICON: Final = "mdi:pulse"
DASHBOARD_STRATEGY: Final = "custom:watchfor"

# Polling cadence (WatchFor → Home Assistant).
FULL_REFRESH_INTERVAL: Final = timedelta(minutes=5)
# The plan is read again this often (an upgrade or downgrade shows up).
PLAN_REFRESH: Final = timedelta(hours=1)
METRICS_REFRESH_INTERVAL: Final = timedelta(minutes=5)
MAINTENANCE_REFRESH_INTERVAL: Final = timedelta(minutes=15)
# 0.7.1: the urgency WatchFor alerts the home's checks with (GET
# /homes/{id}/alerting) is read this often, and after an incident event.
HOME_ALERTING_REFRESH: Final = timedelta(minutes=5)
# 0.7.1 review: that read runs beside the poll (never holding it), once at a
# time, as one request with no retries and at most this long; an incident
# event of this home reads it again at most once a minute.
HOME_ALERTING_TIMEOUT: Final = timedelta(seconds=10)
HOME_ALERTING_FORCE_GAP: Final = timedelta(seconds=60)
# Certificate and domain expiry from a monitor's own page (all plans): each
# monitor is re-read every few hours, a few monitors per poll.
DETAIL_REFRESH_INTERVAL: Final = timedelta(hours=6)
DETAIL_FETCHES_PER_POLL: Final = 3
# Uptime over 30 days changes the sensor at most hourly.
UPTIME_SENSOR_INTERVAL: Final = timedelta(hours=1)

# The home (Home Assistant → WatchFor): its alive ping until WatchFor says.
ALIVE_PERIOD_SECONDS: Final = 60
EVALUATION_DEBOUNCE_SECONDS: Final = 3.0
# Device health reports again soon after devices, entities or integrations
# change (removed ZHA → "22 devices offline" goes within a minute): this long
# after the last change, and at most one such extra report in this window.
REPORT_SOON_SECONDS: Final = 45.0
REPORT_SOON_MIN_GAP_SECONDS: Final = 180.0
# However often things change, the report goes at most this long after the first change.
REPORT_SOON_MAX_SECONDS: Final = 120.0

EVENT_INCIDENT: Final = "watchfor_incident"
EVENT_TYPE_OPENED: Final = "incident_opened"
EVENT_TYPE_ACKNOWLEDGED: Final = "incident_acknowledged"
EVENT_TYPE_RESOLVED: Final = "incident_resolved"
INCIDENT_EVENT_TYPES: Final = [
    EVENT_TYPE_OPENED,
    EVENT_TYPE_ACKNOWLEDGED,
    EVENT_TYPE_RESOLVED,
]

CARD_URL_PATH: Final = "/watchfor_static"
CARD_FILENAME: Final = "watchfor-card.js"

SIGNAL_WATCHES_UPDATED: Final = "watchfor_watches_updated_{}"
SIGNAL_STATUS_UPDATED: Final = "watchfor_status_updated"
# The plan read again and different ({} = config entry id).
SIGNAL_PLAN_UPDATED: Final = "watchfor_plan_updated_{}"

# Options of the monitor status sensor.
MONITOR_STATUSES: Final = ["up", "degraded", "down", "paused", "unknown"]
