"""Home Assistant → WatchFor: heartbeat monitors, pings and planned restarts.

One heartbeat monitor per watch. While a watch is fine Home Assistant sends
a success ping; when it breaks it sends ``/fail`` with a short human reason,
and a success ping again on recovery. Pings go out on change (debounced,
at most one per monitor every 10 s) plus a keepalive every 10 minutes, so a
quiet home sends a handful of requests an hour.

The "Home Assistant online" monitor is the dead-man switch: a ping every
minute, and WatchFor alerts when they stop. A clean stop (restart, update)
opens a short maintenance window first, so planned restarts never alert;
if Home Assistant does not come back before the window ends, the alert
goes out as usual.

Sensor groups (0.4.0): when WatchFor switches sensor groups on for a watch's
monitor, that watch stops judging and sends its sensors' values instead
(``watchfor.report/v2``, ``sensor_groups.py``); WatchFor judges them. When
WatchFor stops offering it, the watch judges and reports as before.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import hashlib
import re
import secrets
import time
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import quote

import aiohttp
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntryState,
)
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import (
    CALLBACK_TYPE,
    CoreState,
    Event,
    HassJob,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    instance_id,
    issue_registry as ir,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from . import describe
from .abandoned import async_sync_issues, async_sync_stuck_issues, suggestions
from .api import (
    MaintenanceWindow,
    Monitor,
    WatchForClient,
    WatchForConflictError,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    WatchForValidationError,
    normalize_server,
    send_ping,
)
from .const import (
    ALIVE_PERIOD_SECONDS,
    ALL_PRESETS,
    CONF_ABANDON_DISMISSED,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_EXTRA_TAGS,
    CONF_HEARTBEATS,
    CONF_HOME,
    CONF_NAMES_PRIVATE,
    CONF_OUTSIDE_MONITORS,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_REMOVED_MONITORS,
    CONF_REPORT_OK_ITEMS,
    CONF_RESTART_GRACE_MINUTES,
    CONF_SEND_ENTITY_IDS,
    CONF_SENSOR_GROUPS,
    CONF_SENSOR_KEY_SALT,
    CONF_SERVER,
    CONF_SIDEBAR_DASHBOARD,
    CONF_SILENCE_MINUTES,
    CONF_SNOOZED_BATTERIES,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_ENTRIES,
    CONF_WATCHES,
    DEFAULT_RESTART_GRACE_MINUTES,
    DEFAULT_SILENCE_MINUTES,
    DOMAIN,
    EVALUATION_DEBOUNCE_SECONDS,
    LOGGER,
    MIN_PING_GAP_SECONDS,
    PRESET_ALIVE,
    PRESET_BACKUPS,
    PRESET_DEVICE_HEALTH,
    PRESET_SYSTEM_HEALTH,
    PRESET_ZIGBEE,
    REPAIRS_URL,
    REPORT_SOON_MAX_SECONDS,
    REPORT_SOON_MIN_GAP_SECONDS,
    REPORT_SOON_SECONDS,
    SIGNAL_PLAN_UPDATED,
    SIGNAL_STATUS_UPDATED,
    SIGNAL_WATCHES_UPDATED,
    TAG_HOME_ASSISTANT,
    USER_AGENT,
    VALUES_REFUSED_BACKOFF,
    VALUES_REFUSED_BACKOFF_MAX,
    VERSION,
    WATCH_GRACE_SECONDS,
    WATCH_KEEPALIVE_SECONDS,
    integration_url,
    markdown_text,
)
from .gone import GoneSensors
from .home import (
    PING_URL_REFUSED,
    PRIVATE_HOME_NAME,
    HomeChannel,
    async_ensure_home_pinger,
    async_get_home_pinger,
    async_ping_refused,
    async_stop_home_pinger,
    home_name,
    is_home_mode,
    is_private,
    private_check,
    private_watch_name,
    spec_family,
)
from .home_report import GROUP_DEVICES_OFFLINE, GROUP_WATCHES, Check
from .host import HostMonitor
from .report import CAUSE_SENSORS_GONE, build_report, card_items
from .safety import SafetySensors
from .sensor_groups import Capabilities, ValuesSender, refused_backoff, timestamp
from .sensors import GONE, sensor_status
from .values import Envelope, sendable, units_system
from .watches import (
    PENDING_FIRST_CHECK,
    BackupEvaluator,
    CustomEvaluator,
    DeviceHealthEvaluator,
    Evaluator,
    Memory,
    SystemHealthEvaluator,
    WatchResult,
    WatchSpec,
    ZigbeeEvaluator,
    describe_rule,
    integration_name,
    memory_key,
    watch_icon,
)
from .z2m import Z2mAvailability

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

PRESET_LABELS: Final = {
    PRESET_ALIVE: "Home Assistant online",
    PRESET_BACKUPS: "Backups",
    PRESET_DEVICE_HEALTH: "Device health",
    PRESET_SYSTEM_HEALTH: "System health",
    PRESET_ZIGBEE: "Zigbee coordinator",
}
# Icon hints (watches.watch_icon) as Material Design Icons for the card.
ICON_HINTS_MDI: Final = {
    "ha": "mdi:home-assistant",
    "backup": "mdi:backup-restore",
    "devices": "mdi:devices",
    "system": "mdi:cog-outline",
    "zigbee": "mdi:zigbee",
    "leak": "mdi:water",
    "smoke": "mdi:smoke-detector",
    "door": "mdi:door",
    "temperature": "mdi:thermometer",
    "battery": "mdi:battery",
    "schedule": "mdi:clock-check-outline",
    "custom": "mdi:eye-check-outline",
}
RESTART_WINDOW_SUFFIX: Final = "Home Assistant restart"
# A heartbeat period WatchFor refused, with no minimum in its message: try this.
INTERVAL_FALLBACK_SECONDS: Final = 300
# "Check interval must be at least 3 min for heartbeat monitors on your plan."
_AT_LEAST = re.compile(r"at least\s+((?:\d+\s*(?:h|min|s)\b\s*)+)", re.IGNORECASE)
_UNITS: Final = {"h": 3600, "min": 60, "s": 1}
# After a failed attempt to fit the online monitor to the plan, wait this long.
RECONCILE_RETRY: Final = timedelta(hours=1)


def alive_period(plan_min_seconds: int | None) -> int:
    """The online monitor's period: a minute, or the plan's heartbeat minimum."""
    return max(ALIVE_PERIOD_SECONDS, plan_min_seconds or 0)


def alive_grace(silence_minutes: int, period: int) -> int:
    """Grace after the period, so WatchFor alerts after the chosen silence.

    WatchFor alerts when no ping came for period + grace; at least a minute
    of grace stays (a longer plan minimum then lengthens the silence).
    """
    return max(silence_minutes * 60 - period, 60)


def alive_detect_seconds(silence_minutes: int, period: int) -> int:
    """How long Home Assistant can be silent before WatchFor alerts."""
    return period + alive_grace(silence_minutes, period)


def alive_fit(
    options: Mapping[str, Any], period: int, plan_min: int | None
) -> dict[str, str]:
    """What the online monitor was set to, kept with its entry data.

    ``plan_min`` is the plan's minimum when it was set: the period is fitted
    again only when that changes (WatchFor may have insisted on longer).
    """
    silence = int(options.get(CONF_SILENCE_MINUTES, DEFAULT_SILENCE_MINUTES))
    return {
        "period": str(period),
        "grace": str(alive_grace(silence, period)),
        "plan_min": str(plan_min or 0),
    }


def interval_floor(err: WatchForError) -> int | None:
    """The shortest period WatchFor would take, from its refusal (else None).

    "... at least 3 min ..." gives 180; a refusal about the interval without
    a number gives INTERVAL_FALLBACK_SECONDS.
    """
    if err.status is None or not 400 <= err.status < 500:
        return None
    if match := _AT_LEAST.search(err.message):
        total = sum(
            int(n) * _UNITS[unit.lower()]
            for n, unit in re.findall(r"(\d+)\s*(h|min|s)\b", match.group(1), re.I)
        )
        if total > 0:
            return total
    if "interval" in err.message.lower():
        return INTERVAL_FALLBACK_SECONDS
    return None


STOP_CALL_TIMEOUT: Final = 6.0
RESTART_WINDOW_CLEANUP_DELAY: Final = 90.0
OCCURRENCE_MIN_GAP: Final = 60.0
# At start-up the first reports wait this long at most for WatchFor's answer.
SENSOR_GROUPS_FIRST_READ_SECONDS: Final = 15.0
# The card lists at most this many of the sensors a watch sends.
MAX_LISTED_SENSORS: Final = 100
# … and at most this many entities that keep a watch from sensor groups.
MAX_LISTED_BLOCKERS: Final = 10


async def async_instance_tag(hass: HomeAssistant) -> str:
    """Return a short tag that identifies this Home Assistant instance."""
    uuid = await instance_id.async_get(hass)
    return "ha-" + hashlib.sha256(uuid.encode()).hexdigest()[:8]


def preset_label(hass: HomeAssistant, key: str) -> str:
    """Name of a built-in watch in the system language ("Device health")."""
    return describe.text(describe.language(hass), f"preset_{key}")


def monitor_name(
    hass: HomeAssistant, label: str, options: Mapping[str, Any] | None = None
) -> str:
    """Return '<home name> · <label>'.

    In private mode (``options``) the home is "Home": Home Assistant's
    location name is often an address, and a monitor's name is in every
    alert about it.
    """
    if options is not None and is_private(options):
        return f"{PRIVATE_HOME_NAME} · {label}"[:120]
    home = (hass.config.location_name or "Home").strip() or "Home"
    return f"{home} · {label}"[:120]


async def async_monitor_tags(
    hass: HomeAssistant, options: Mapping[str, Any]
) -> list[str]:
    """Tags for every monitor this integration creates."""
    tags = [TAG_HOME_ASSISTANT, await async_instance_tag(hass)]
    for tag in options.get(CONF_EXTRA_TAGS) or []:
        clean = str(tag).strip().lower()
        if clean and clean not in tags:
            tags.append(clean)
    return tags


def _heartbeat_settings(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    key: str,
    spec: WatchSpec | None,
    period: int = ALIVE_PERIOD_SECONDS,
) -> tuple[str, str, dict[str, Any]]:
    """Name, description and heartbeat schedule of one preset or watch."""
    if spec is not None and is_private(options):
        # Private mode: no name or rule of the person's in WatchFor.
        index = next(
            (
                n
                for n, raw in enumerate(options.get(CONF_WATCHES) or [], start=1)
                if WatchSpec.from_dict(raw).key == spec.key
            ),
            0,
        )
        name = monitor_name(hass, private_watch_name(hass, spec, index), options)
        description = "Created by Home Assistant (WatchFor integration)."
    elif spec is not None:
        name = monitor_name(hass, spec.name)
        description = (
            "Created by Home Assistant (WatchFor integration). "
            + describe_rule(hass, spec)
        )
    else:
        name = monitor_name(hass, preset_label(hass, key), options)
        description = (
            "Created by Home Assistant (WatchFor integration): "
            + PRESET_LABELS[key]
            + "."
        )
    if key == PRESET_ALIVE:
        silence = int(options.get(CONF_SILENCE_MINUTES, DEFAULT_SILENCE_MINUTES))
        schedule: dict[str, Any] = {
            "scheduleMode": "period",
            "periodSeconds": period,
            "graceSeconds": alive_grace(silence, period),
        }
    elif spec is not None and spec.is_schedule:
        schedule = {
            "scheduleMode": "cron",
            "cronExpression": spec.cron_expression(),
            "timezone": str(hass.config.time_zone),
            "graceSeconds": int(max(spec.for_minutes, 1) * 60),
        }
    else:
        schedule = {
            "scheduleMode": "period",
            "periodSeconds": WATCH_KEEPALIVE_SECONDS,
            "graceSeconds": WATCH_GRACE_SECONDS,
        }
    return name, description, schedule


async def async_create_heartbeat(
    hass: HomeAssistant,
    client: WatchForClient,
    options: Mapping[str, Any],
    *,
    key: str,
    spec: WatchSpec | None = None,
    min_period: int | None = None,
) -> dict[str, str]:
    """Create the heartbeat monitor for one preset or watch.

    ``min_period`` is the plan's heartbeat minimum (for the online monitor's
    period); a refusal that names a longer one is retried once with it.

    Returns ``{"monitor_id", "ping_url", "name"}`` for the entry data.
    Raises WatchForError (WatchForForbiddenError for plan limits and
    read-only keys) when WatchFor refuses.
    """
    tags = await async_monitor_tags(hass, options)
    period = alive_period(min_period)

    async def create(period: int) -> tuple[Monitor, str]:
        name, description, schedule = _heartbeat_settings(
            hass, options, key, spec, period
        )
        monitor = await client.create_heartbeat(
            name,
            period_seconds=schedule.get("periodSeconds"),
            grace_seconds=schedule["graceSeconds"],
            cron_expression=schedule.get("cronExpression"),
            timezone=schedule.get("timezone"),
            tags=tags,
            description=description,
        )
        return monitor, name

    try:
        monitor, name = await create(period)
    except WatchForError as err:
        # The plan wants a longer period than we knew: once, with its minimum.
        floor = interval_floor(err) if key == PRESET_ALIVE else None
        if floor is None or floor <= period:
            raise
        period = floor
        monitor, name = await create(period)
    await _tune_rules(client, monitor, key=key, spec=spec, fresh=True)
    if not monitor.ping_url:
        refreshed = await client.get_monitor(monitor.id)
        monitor = refreshed
    ref = {"monitor_id": monitor.id, "ping_url": monitor.ping_url or "", "name": name}
    if key == PRESET_ALIVE:
        ref.update(alive_fit(options, period, min_period))
    return ref


# What renaming one monitor came to.
RENAME_DONE: Final = "done"
RENAME_GONE: Final = "gone"
RENAME_REFUSED: Final = "refused"
RENAME_FAILED: Final = "failed"


def _stuck_url(evaluator: object, *, private: bool = False) -> str | None:
    """Where to fix device health's first failing integration, if any.

    Private: the page without the integration (PRIVACY.md), as in a home's
    report.
    """
    if isinstance(evaluator, DeviceHealthEvaluator) and evaluator.stuck:
        url = integration_url(min(i.domain for i in evaluator.stuck.values()))
        return url.partition("?")[0] if private else url
    return None


def removed_monitor_names(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    key: str,
    spec: WatchSpec | None,
) -> dict[str, str]:
    """A kept or paused monitor of a removed watch: its names in both modes.

    Kept so that turning private mode on (or off) renames it too.
    """
    names: dict[str, str] = {}
    for mode, private in (("standard", False), ("private", True)):
        name, description, _ = _heartbeat_settings(
            hass, {**options, CONF_PRIVATE_MODE: private}, key, spec
        )
        names[mode] = name
        names[f"{mode}_description"] = description
    return names


async def async_update_heartbeat(
    hass: HomeAssistant,
    client: WatchForClient,
    options: Mapping[str, Any],
    *,
    key: str,
    spec: WatchSpec | None,
    ref: Mapping[str, Any],
    min_period: int | None = None,
    period: int | None = None,
) -> dict[str, str]:
    """Change an existing heartbeat monitor in place.

    Keeps the monitor id, its history, notification routing and ping URL.
    Only when the monitor no longer exists in WatchFor is a new one created.
    ``period`` keeps the online monitor's period (only its grace changes).
    """
    monitor_id = str(ref.get("monitor_id") or "")
    if period is None:
        period = alive_period(min_period)

    async def update(period: int) -> tuple[Monitor, str]:
        name, description, schedule = _heartbeat_settings(
            hass, options, key, spec, period
        )
        monitor = await client.update_monitor(
            monitor_id,
            {"name": name, "description": description, "config": schedule},
        )
        return monitor, name

    try:
        try:
            monitor, name = await update(period)
        except WatchForNotFoundError:
            raise
        except WatchForError as err:
            floor = interval_floor(err) if key == PRESET_ALIVE else None
            if floor is None or floor <= period:
                raise
            period = floor
            monitor, name = await update(period)
    except WatchForNotFoundError:
        return await async_create_heartbeat(
            hass, client, options, key=key, spec=spec, min_period=min_period
        )
    await _tune_rules(client, monitor, key=key, spec=spec)
    result = {
        "monitor_id": monitor_id,
        "ping_url": str(monitor.ping_url or ref.get("ping_url") or ""),
        "name": name,
    }
    if key == PRESET_ALIVE:
        result.update(alive_fit(options, period, min_period))
    return result


async def _tune_rules(
    client: WatchForClient,
    monitor: Monitor,
    *,
    key: str,
    spec: WatchSpec | None,
    fresh: bool = False,
) -> None:
    """Watches alert on /fail only; the online monitor covers silence.

    Reconciles both ways, so editing a watch can also undo earlier tweaks.
    A fresh monitor has WatchFor's defaults (Missed Schedule on, Run Failed
    warning), so nothing is read when those are already right.
    """
    want_missed = key == PRESET_ALIVE or (spec is not None and spec.is_schedule)
    critical = spec is not None and spec.severity == "critical"
    severity = "critical" if critical else "warning"
    if fresh and want_missed and not critical:
        return
    try:
        rules = await client.list_alert_rules(monitor.id)
        for rule in rules:
            if "heartbeat.missed" in rule.metric and rule.enabled != want_missed:
                await client.update_alert_rule(
                    monitor.id, rule.id, {"enabled": want_missed}
                )
            elif "heartbeat.run_failed" in rule.metric and rule.severity != severity:
                await client.update_alert_rule(
                    monitor.id, rule.id, {"severity": severity}
                )
    except WatchForError as err:
        LOGGER.debug("Could not tune alert rules of %s: %s", monitor.id, err)


@dataclass(slots=True)
class Runner:
    """Ping state of one heartbeat monitor."""

    key: str
    name: str
    kind: str
    monitor_id: str
    ping_url: str
    evaluator: Evaluator | None = None
    result: WatchResult | None = None
    sent_ok: bool | None = None
    sent_reason: str | None = None
    # When WatchFor was last told "OK" after a problem (it closes the incident).
    ok_reported_at: datetime | None = None
    last_ping: datetime | None = None
    last_error: str | None = None
    pending: bool = False
    timer: CALLBACK_TYPE | None = None
    # "Report soon" after a registry / integration change (device health).
    soon_timer: CALLBACK_TYPE | None = None
    last_soon: float | None = None
    soon_first: float = 0.0
    missing: bool = False
    last_occurrence: datetime | None = None
    icon: str = "custom"
    extra: dict[str, Any] = field(default_factory=dict)
    # Sensor groups: the values sender while WatchFor judges this watch, and
    # after a refusal (4xx) until when Home Assistant judges it again.
    values: ValuesSender | None = None
    values_blocked_until: float = 0.0
    values_backoff: float = 0.0
    values_warned: bool = False
    # 0.5.0: the open problem WatchFor has is only about gone sensors (maybe
    # at another severity), and until when a rule change settles in WatchFor.
    gone_fail_open: bool = False
    settle_until: float | None = None

    @property
    def state(self) -> str:
        """ok, failing or unknown (for the card and diagnostics)."""
        ok = self.shown_ok
        if ok is None:
            return "unknown"
        return "ok" if ok else "failing"

    @property
    def shown_ok(self) -> bool | None:
        """The outcome to show: a moment's doubt keeps what WatchFor was told."""
        result = self.result
        if result is None:
            return None
        if result.ok is None and result.hold:
            return self.sent_ok
        return result.ok


# Options whose change doesn't reload the entry (nothing that runs uses them).
# Snoozes are cleared by device health itself, which has dropped them already.
NO_RELOAD_OPTIONS: Final = frozenset(
    {
        CONF_ABANDON_DISMISSED,
        CONF_SIDEBAR_DASHBOARD,
        CONF_SNOOZED_DEVICES,
        CONF_SNOOZED_BATTERIES,
    }
)
# After an options change, how long reports wait for the reload at most.
HOLD_MAX_SECONDS: Final = 30

# Config entry states that are on their way somewhere else.
TRANSITIONAL_STATES: Final = frozenset(
    {
        ConfigEntryState.SETUP_IN_PROGRESS,
        ConfigEntryState.SETUP_RETRY,
        ConfigEntryState.UNLOAD_IN_PROGRESS,
    }
)


class HeartbeatManager:
    """Runs every watch of one config entry."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        client: WatchForClient,
        *,
        can_write: bool,
    ) -> None:
        """Prepare runners from the entry data; nothing starts yet."""
        self.hass = hass
        self.entry = entry
        self.client = client
        self.can_write = can_write
        self.session: aiohttp.ClientSession = async_get_clientsession(hass)
        self.runners: dict[str, Runner] = {}
        self._unsubs: list[CALLBACK_TYPE] = []
        self._stopping = False
        self._abandoned_signature: object = None
        self._stuck_signature: object = None
        # Options changed, reload pending: no report from the old evaluators.
        self._held = False
        self._hold_release: CALLBACK_TYPE | None = None
        self._options_at_start: dict[str, Any] = {}
        self.pings_sent = 0
        # Sensor groups: what WatchFor wants per monitor, the install's salt
        # for opaque sensor keys, this instance's hash, and (set up while Home
        # Assistant starts, not a reload) when it booted.
        self.capabilities = Capabilities(
            entry.data.get(CONF_SENSOR_GROUPS) or {}, timestamp()
        )
        self.sensor_salt = str(entry.data.get(CONF_SENSOR_KEY_SALT) or "")
        self.instance = ""
        # Fitting the online monitor's period to the plan (a task at a time).
        self._reconcile_task: asyncio.Task[None] | None = None
        self._reconcile_failed: datetime | None = None
        self.booted_at = None if hass.state is CoreState.running else dt_util.utcnow()
        self._reading_groups = False
        # Sensors that left Home Assistant (0.5.0).
        self.gone = GoneSensors(self)
        # A planned outage (a Zigbee2MQTT restart started from here): until
        # then a new problem isn't reported (the last report stands).
        self.quiet_until: datetime | None = None
        # The Zigbee2MQTT Availability tip (0.5.0).
        self.z2m = Z2mAvailability(hass, entry.entry_id)
        # One home, one channel (0.6.0): in home mode every watch's verdict
        # goes in one report to the home's token instead of its own monitor.
        self.home = HomeChannel(self)
        # Newly paired leak, smoke and door sensors join their watch (0.6.0).
        self.safety = SafetySensors(hass, entry)
        # Host resources (0.7): CPU, memory, disk and database of this machine.
        self.host = HostMonitor(hass, entry, self.home.host_changed)

    # ------------------------------------------------------------ lifecycle

    def _enabled_keys(self) -> dict[str, WatchSpec | None]:
        options = self.entry.options
        presets = options.get(CONF_PRESETS) or {}
        keys: dict[str, WatchSpec | None] = {
            key: None for key in ALL_PRESETS if presets.get(key)
        }
        for raw in options.get(CONF_WATCHES) or []:
            spec = WatchSpec.from_dict(raw)
            keys[spec.key] = spec
        return keys

    def _evaluator(self, key: str, spec: WatchSpec | None) -> Evaluator | None:
        options = self.entry.options
        name = spec.name if spec else preset_label(self.hass, key)
        if spec is not None:
            custom = CustomEvaluator(self.hass, spec)
            if self.booted_at is not None:
                # Starting: integrations bring their entities late.
                custom.missing_after += self.restart_grace
            self.gone.configure(custom)
            return custom
        if key == PRESET_BACKUPS:
            return BackupEvaluator(self.hass, key, name, options)
        if key == PRESET_DEVICE_HEALTH:
            presets = options.get(CONF_PRESETS) or {}
            health = DeviceHealthEvaluator(
                self.hass,
                key,
                name,
                options,
                coordinator_watched=bool(presets.get(PRESET_ZIGBEE)),
            )
            # Battery levels across restarts.
            health.memory = Memory(self.hass, memory_key(self.entry.entry_id, key))
            return health
        if key == PRESET_SYSTEM_HEALTH:
            system = SystemHealthEvaluator(self.hass, key, name, options)
            # When each pending update first showed up, across restarts.
            system.memory = Memory(self.hass, memory_key(self.entry.entry_id, key))
            # An integration that can't reach its device is device health's
            # only while device health watches it (0.6.5).
            system.covers_entry = self._device_health_covers
            return system
        if key == PRESET_ZIGBEE:
            return ZigbeeEvaluator(self.hass, key, name, options)
        return None

    def _device_health(self) -> DeviceHealthEvaluator | None:
        """Device health's evaluator, when that watch is on."""
        runner = self.runners.get(PRESET_DEVICE_HEALTH)
        evaluator = runner.evaluator if runner is not None else None
        return evaluator if isinstance(evaluator, DeviceHealthEvaluator) else None

    def _device_health_covers(self, entry_id: str) -> bool:
        """Whether device health watches a config entry's devices."""
        health = self._device_health()
        return health is not None and health.covers_entry(entry_id)

    def long_offline(self) -> list[dict[str, Any]]:
        """Leftover integrations for the card's "still offline" nudge (0.6.5)."""
        health = self._device_health()
        return list(health.long_offline) if health is not None else []

    async def async_provision_missing(self) -> list[str]:
        """Create monitors for enabled watches that have none yet."""
        if not self.can_write:
            return []
        stored: dict[str, Any] = dict(self.entry.data.get(CONF_HEARTBEATS) or {})
        created: list[str] = []
        failed: list[str] = []
        for key, spec in self._enabled_keys().items():
            if key in stored:
                continue
            try:
                stored[key] = await async_create_heartbeat(
                    self.hass,
                    self.client,
                    self.entry.options,
                    key=key,
                    spec=spec,
                    min_period=self.plan_heartbeat_min(),
                )
                created.append(key)
            except WatchForForbiddenError as err:
                failed.append(key)
                self._issue_heartbeat_failed(err, plan_limit=err.is_plan_limit)
                break
            except WatchForError as err:
                failed.append(key)
                self._issue_heartbeat_failed(err, plan_limit=False)
        if created:
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, CONF_HEARTBEATS: stored}
            )
        if not failed:
            ir.async_delete_issue(
                self.hass, DOMAIN, f"heartbeat_failed_{self.entry.entry_id}"
            )
        return created

    def plan_heartbeat_min(self) -> int | None:
        """The plan's heartbeat minimum, from the plan the coordinator read."""
        runtime = getattr(self.entry, "runtime_data", None)
        coordinator = getattr(runtime, "coordinator", None)
        plan = getattr(coordinator, "plan", None)
        return plan.heartbeat_min_seconds if plan is not None else None

    def alive_period_now(self) -> int:
        """The online monitor's period as set in WatchFor (60 s before 0.4.1)."""
        ref = (self.entry.data.get(CONF_HEARTBEATS) or {}).get(PRESET_ALIVE) or {}
        period = str(ref.get("period") or "")
        return int(period) if period.isdigit() else ALIVE_PERIOD_SECONDS

    @callback
    def _plan_changed(self) -> None:
        """A plan read or new settings: fit the online monitor when it differs."""
        ref = (self.entry.data.get(CONF_HEARTBEATS) or {}).get(PRESET_ALIVE)
        if (
            not ref
            or self.home.active
            or not self.can_write
            or self._stopping
            or PRESET_ALIVE not in self._enabled_keys()
            or (self._reconcile_task is not None and not self._reconcile_task.done())
            or (
                self._reconcile_failed is not None
                and dt_util.utcnow() - self._reconcile_failed < RECONCILE_RETRY
            )
        ):
            return
        refit = self._alive_refit(ref)
        if refit is None:
            return
        self._reconcile_task = self.entry.async_create_background_task(
            self.hass,
            self._async_fit_alive(keep_period=refit == "grace"),
            "watchfor online heartbeat period",
        )

    def _alive_refit(self, ref: Mapping[str, Any]) -> str | None:
        """'period' when the plan's minimum changed, 'grace' when only the silence did.

        The period is fitted again only when the plan's minimum differs from
        the one it was set for - not when WatchFor insisted on longer.
        """
        runtime = getattr(self.entry, "runtime_data", None)
        plan = getattr(getattr(runtime, "coordinator", None), "plan", None)
        period = self.alive_period_now()
        if plan is not None:
            stored_min = ref.get("plan_min")
            if stored_min is None:
                # Set before 0.4.2: fit when the period differs.
                if alive_period(plan.heartbeat_min_seconds) != period:
                    return "period"
            elif str(plan.heartbeat_min_seconds or 0) != str(stored_min):
                return "period"
        silence = int(
            self.entry.options.get(CONF_SILENCE_MINUTES, DEFAULT_SILENCE_MINUTES)
        )
        if str(alive_grace(silence, period)) != str(ref.get("grace") or ""):
            return "grace"
        return None

    async def _async_fit_alive(self, *, keep_period: bool = False) -> None:
        """One write: the online monitor's period and grace (or only its grace)."""
        stored = dict(self.entry.data.get(CONF_HEARTBEATS) or {})
        try:
            ref = await async_update_heartbeat(
                self.hass,
                self.client,
                self.entry.options,
                key=PRESET_ALIVE,
                spec=None,
                ref=stored[PRESET_ALIVE],
                min_period=self.plan_heartbeat_min(),
                period=self.alive_period_now() if keep_period else None,
            )
        except WatchForError as err:
            self._reconcile_failed = dt_util.utcnow()
            LOGGER.debug("Could not fit the online monitor: %s", err)
            return
        self._reconcile_failed = None
        stored[PRESET_ALIVE] = {**stored[PRESET_ALIVE], **ref}
        self.hass.config_entries.async_update_entry(
            self.entry, data={**self.entry.data, CONF_HEARTBEATS: stored}
        )
        self._notify()

    @callback
    def _issue_heartbeat_failed(self, err: WatchForError, *, plan_limit: bool) -> None:
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"heartbeat_failed_{self.entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="plan_limit" if plan_limit else "heartbeat_failed",
            translation_placeholders={
                "organization": markdown_text(self.entry.title),
                "error": markdown_text(err.message, 200),
            },
            learn_more_url="https://watchfor.io/pricing" if plan_limit else None,
        )

    async def async_start(self) -> None:
        """Create missing monitors, start evaluators, timers and listeners."""
        self._options_at_start = dict(self.entry.options)
        self._unsubs.append(
            async_dispatcher_connect(
                self.hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._entry_updated
            )
        )
        self.instance = (await async_instance_tag(self.hass)).removeprefix("ha-")
        if not self.sensor_salt:
            # Once per entry, kept for good: WatchFor's per-sensor rules are
            # keyed by it.
            self.sensor_salt = secrets.token_hex(16)
            self.hass.config_entries.async_update_entry(
                self.entry,
                data={**self.entry.data, CONF_SENSOR_KEY_SALT: self.sensor_salt},
            )
        if not self.home.active:
            await self.async_provision_missing()
        await self.gone.async_load()
        self.gone.drop_stale_issues()
        if self.home.active:
            # "Monitor deleted" of a watch the home now reports (raised while
            # the claim converted): never true, never to be acted on.
            self.clear_home_missing()
        # The plan may have changed (an upgrade, a downgrade): fit the online
        # monitor's period now and whenever the plan is read again.
        self._plan_changed()
        runtime = getattr(self.entry, "runtime_data", None)
        if (coordinator := getattr(runtime, "coordinator", None)) is not None:
            self._unsubs.append(coordinator.async_add_listener(self._plan_changed))
        # A new plan with unchanged monitor data reaches no listener: a signal.
        self._unsubs.append(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_PLAN_UPDATED.format(self.entry.entry_id),
                self._plan_changed,
            )
        )
        stored: Mapping[str, Any] = self.entry.data.get(CONF_HEARTBEATS) or {}
        for key, spec in self._enabled_keys().items():
            ref = stored.get(key) or {}
            # Home mode: every watch reports in the home's report, whether
            # or not it ever had a monitor of its own.
            if not self.home.active and not ref.get("ping_url"):
                continue
            evaluator = self._evaluator(key, spec)
            runner = Runner(
                key=key,
                name=spec.name if spec else preset_label(self.hass, key),
                kind="custom" if spec else "preset",
                monitor_id=str(ref.get("monitor_id", "")),
                ping_url=str(ref.get("ping_url") or ""),
                evaluator=evaluator,
                icon=watch_icon(self.hass, key, spec),
            )
            self.runners[key] = runner
            if isinstance(evaluator, CustomEvaluator):
                evaluator.on_entity_change = self._make_on_entity_change(runner)
            if evaluator is not None:
                await evaluator.async_start(
                    self._make_on_change(runner), self._make_on_occurrence(runner)
                )
            if isinstance(evaluator, DeviceHealthEvaluator):
                self._watch_for_changes(runner)

        if PRESET_ALIVE in self.runners or self.home.active:
            # The pings themselves come from the AlivePinger, which runs even
            # while the WatchFor API is unreachable. Here: show it as OK and
            # remove a planned-restart window once Home Assistant is back.
            if PRESET_ALIVE in self.runners:
                self.runners[PRESET_ALIVE].result = WatchResult(True, "")
            async_ensure_alive_pinger(self.hass, self.entry)
            self._unsubs.append(
                async_call_later(
                    self.hass,
                    RESTART_WINDOW_CLEANUP_DELAY,
                    HassJob(
                        self._schedule_restart_cleanup,
                        "watchfor restart cleanup",
                        cancel_on_shutdown=True,
                    ),
                )
            )
            # A plain listener: its remover stays valid after the event fired
            # (a listen_once remover would log an error on a later unload).
            self._unsubs.append(
                self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._on_stop)
            )
        self._unsubs.append(
            async_track_time_interval(
                self.hass,
                self._tick,
                timedelta(seconds=60),
                name="WatchFor watches",
                cancel_on_shutdown=True,
            )
        )
        self._remove_stale_watch_entities()
        self.gone.async_start()
        if coordinator is not None:
            coordinator.quiet_monitor = self.gone.quiet_monitor
            coordinator.gone_monitor = self.gone.gone_monitor
            coordinator.on_incident_resolved = self.gone.incident_resolved
        try:
            await self.z2m.async_start()
        except HomeAssistantError as err:
            # MQTT loaded but not set up (yet): the tip waits; WatchFor runs.
            LOGGER.debug("Zigbee2MQTT tip not started: %s", err)
        await self.home.async_start()
        self.safety.start()
        self._notify()
        self._unsubs.append(async_at_started(self.hass, self._on_started))
        self._background(self._async_sync_private_names(), "watchfor private names")
        # Host resources (0.7): read in the background (the first CPU reading
        # takes half a second); the home picks the check up when it comes.
        self._background(self.host.async_start(), "watchfor host resources")

    async def _async_sync_private_names(self) -> None:
        """Private mode switched: this install's monitors renamed to match.

        "Home · Water leak", "Home · Watch 3" in private mode, the location's
        name and the watches' own names otherwise. Best effort: a monitor
        that refuses is logged and tried again at the next start.
        """
        want = is_private(self.entry.options)
        done = self.entry.data.get(CONF_NAMES_PRIVATE)
        if done is None and not want:
            # Named as always (standard mode): nothing to change.
            self._set_names_private(want)
            return
        if done == want or not self.can_write:
            return
        failed = False
        enabled = self._enabled_keys()
        retired = self.home.active
        home_monitor = self.home.monitor_id if retired else ""
        # The monitors per watch: live ones, and (with a home) the retired
        # ones that keep the history; the home's own is named by WatchFor.
        for key, ref in (self.entry.data.get(CONF_HEARTBEATS) or {}).items():
            monitor_id = str((ref or {}).get("monitor_id") or "")
            if not monitor_id or key not in enabled or monitor_id == home_monitor:
                continue
            name, description, _ = _heartbeat_settings(
                self.hass, self.entry.options, key, enabled[key]
            )
            # A retired history holder WatchFor won't rename (409/400) is
            # done: nothing more can be changed on it.
            outcome = await self._async_rename(
                monitor_id, {"name": name, "description": description}
            )
            failed |= outcome == RENAME_FAILED or (
                outcome == RENAME_REFUSED and not retired
            )
        # Monitors of removed watches, kept or paused: their names as made
        # (unless in use again: then named as above).
        live = {
            str((ref or {}).get("monitor_id") or "")
            for ref in (self.entry.data.get(CONF_HEARTBEATS) or {}).values()
        }
        mode = "private" if want else "standard"
        removed = dict(self.entry.data.get(CONF_REMOVED_MONITORS) or {})
        gone: list[str] = []
        for monitor_id, names in removed.items():
            if monitor_id in live or not isinstance(names, Mapping):
                continue
            if not names.get(mode):
                continue
            outcome = await self._async_rename(
                str(monitor_id),
                {"name": names[mode], "description": names.get(f"{mode}_description")},
            )
            if outcome == RENAME_GONE:
                gone.append(monitor_id)
            failed |= outcome in (RENAME_FAILED, RENAME_REFUSED)
        failed |= not await self._async_rename_outside(want)
        if self._stopping:
            return
        if gone:
            # Deleted in WatchFor since: nothing left to rename.
            current = dict(self.entry.data.get(CONF_REMOVED_MONITORS) or {})
            for monitor_id in gone:
                current.pop(monitor_id, None)
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, CONF_REMOVED_MONITORS: current}
            )
        if not failed:
            self._set_names_private(want)

    async def _async_rename(self, monitor_id: str, body: dict[str, Any]) -> str:
        """Rename one monitor: done, gone (404), refused (409/400) or failed."""
        try:
            await self.client.update_monitor(monitor_id, body)
        except WatchForNotFoundError:
            return RENAME_GONE
        except WatchForError as err:
            LOGGER.warning(
                "Could not rename a WatchFor monitor for private mode (%s)",
                err.status,
            )
            if isinstance(err, (WatchForConflictError, WatchForValidationError)):
                return RENAME_REFUSED
            return RENAME_FAILED
        return RENAME_DONE

    async def _async_rename_outside(self, private: bool) -> bool:
        """The from-outside checks: their home part of the name swapped.

        Read from WatchFor (not the cached list, which may leave them out);
        one that can't be read is tried again at the next start.
        """
        place = (self.hass.config.location_name or "Home").strip() or "Home"
        old, new = (place, PRIVATE_HOME_NAME) if private else (PRIVATE_HOME_NAME, place)
        ok = True
        for monitor_id in self.entry.data.get(CONF_OUTSIDE_MONITORS) or []:
            try:
                monitor = await self.client.get_monitor(monitor_id)
            except WatchForError as err:
                LOGGER.debug("From-outside check not read: %s", err.status)
                ok = False
                continue
            name = monitor.name or ""
            if old == new or not name.startswith(f"{old} · "):
                continue
            renamed = f"{new} · {name.removeprefix(f'{old} · ')}"[:120]
            ok &= await self._async_rename(monitor_id, {"name": renamed}) in (
                RENAME_DONE,
                RENAME_GONE,
            )
        return ok

    @callback
    def _set_names_private(self, private: bool) -> None:
        self.hass.config_entries.async_update_entry(
            self.entry, data={**self.entry.data, CONF_NAMES_PRIVATE: private}
        )

    @callback
    def _remove_stale_watch_entities(self) -> None:
        """Drop the problem sensors of watches that were removed."""
        registry = er.async_get(self.hass)
        prefix = f"{self.entry.runtime_data.organization_id}_watch_"
        wanted = set(self._enabled_keys())
        for entity in er.async_entries_for_config_entry(registry, self.entry.entry_id):
            if not entity.unique_id.startswith(prefix):
                continue
            if entity.unique_id.removeprefix(prefix) not in wanted:
                registry.async_remove(entity.entity_id)

    @callback
    def _on_started(self, _: HomeAssistant) -> None:
        self._background(self._first_round(), "watchfor first heartbeat round")

    @callback
    def _background(self, coro: Coroutine[Any, Any, Any], name: str) -> None:
        """Run a task that is cancelled when the entry unloads."""
        if self._stopping:
            coro.close()
            return
        self.entry.async_create_background_task(self.hass, coro, name)

    background = _background

    @property
    def paused(self) -> bool:
        """Stopping, or holding reports while new options load."""
        return self._stopping or self._held

    @property
    def stopping(self) -> bool:
        """Home Assistant (or this entry) is stopping: nothing more is undone."""
        return self._stopping

    async def _first_round(self) -> None:
        if self.home.active:
            # Every watch once, then the whole home in one report.
            self.gone.batching = True
            try:
                for runner in self.runners.values():
                    if runner.evaluator is not None:
                        await self._evaluate_and_ping(runner, force=True)
            finally:
                self.gone.batching = False
            if not self._stopping:
                self.gone.sync_round()
                self.home.request_refresh()
            return
        # Ask WatchFor first, so a watch it judges never starts with a v1
        # report (a failing one would open a "Run Failed" incident for nothing).
        # A slow answer doesn't hold the reports up: the last one stands.
        try:
            async with asyncio.timeout(SENSOR_GROUPS_FIRST_READ_SECONDS):
                await self._refresh_sensor_groups()
        except TimeoutError:
            LOGGER.debug("Sensor groups not read in time; the last answer stands")
            self._sync_all_values()
        self.gone.batching = True
        try:
            for runner in self.runners.values():
                if runner.evaluator is None or runner.values is not None:
                    continue
                if runner.evaluator.sends_keepalive:
                    await self._evaluate_and_ping(runner, force=True)
                else:
                    await self._arm(runner)
        finally:
            self.gone.batching = False
        if not self._stopping:
            self.gone.sync_round()

    async def _arm(self, runner: Runner) -> None:
        """Arm a "must happen by" schedule without counting as a check-in.

        WatchFor only expects a heartbeat after its first ping. A /start ping
        arms the schedule but is not a check-in, so a daily deadline alerts
        even if the event never happened yet.
        """
        if self.home.active or runner.missing or await self.gone.async_paused(runner):
            return
        try:
            await send_ping(
                self.session,
                runner.ping_url,
                "start",
                None,
                server=self.client.server,
                user_agent=USER_AGENT,
            )
        except WatchForError as err:
            runner.last_error = err.code or str(err.status)
            self.ping_refused(runner.key, err)
            LOGGER.debug("Could not arm %s: %s", runner.key, err)

    @callback
    def _entry_updated(self, change: Any, entry: Any) -> None:
        """New options are coming: report nothing evaluated with the old ones.

        Options changes reload the entry (options flow, dashboard settings,
        Repairs, Assist), and the reloaded entry reports at once with the new
        options. Until then a report from the old evaluators (a tick, a
        keepalive, a queued one) could open an incident that the next report
        closes again. Should no reload come, reports resume after
        HOLD_MAX_SECONDS.
        """
        if entry.entry_id != self.entry.entry_id:
            return
        changed = {
            k
            for k in {*entry.options, *self._options_at_start}
            if entry.options.get(k) != self._options_at_start.get(k)
        }
        self._options_at_start = dict(entry.options)
        if changed - NO_RELOAD_OPTIONS:
            self._hold()

    @callback
    def _hold(self) -> None:
        self._held = True
        for runner in self.runners.values():
            for name in ("timer", "soon_timer"):
                if (cancel := getattr(runner, name)) is not None:
                    cancel()
                    setattr(runner, name, None)
        if self._hold_release is not None:
            self._hold_release()

        @callback
        def release(_: datetime) -> None:
            self._held = False
            self._hold_release = None

        self._hold_release = async_call_later(self.hass, HOLD_MAX_SECONDS, release)

    @callback
    def async_stop(self) -> None:
        """Stop evaluators and timers (entry unload)."""
        self._stopping = True
        while self._unsubs:
            self._unsubs.pop()()
        self.home.stop()
        self.host.stop()
        self.safety.stop()
        self.gone.async_stop()
        self.z2m.async_stop()
        if self._hold_release is not None:
            self._hold_release()
            self._hold_release = None
        for runner in self.runners.values():
            if runner.timer:
                runner.timer()
                runner.timer = None
            if runner.soon_timer:
                runner.soon_timer()
                runner.soon_timer = None
            if runner.values is not None:
                runner.values.stop()
                runner.values = None
            if runner.evaluator is not None:
                runner.evaluator.stop()

    @callback
    def _notify(self) -> None:
        """Tell entities and the card that a watch changed."""
        async_dispatcher_send(
            self.hass, SIGNAL_WATCHES_UPDATED.format(self.entry.entry_id)
        )
        async_dispatcher_send(self.hass, SIGNAL_STATUS_UPDATED)

    # --------------------------------------------------------------- pinging

    def _watch_for_changes(self, runner: Runner) -> None:
        """Re-report device health soon after devices, entities or integrations change."""
        hass = self.hass

        @callback
        def registry_changed(event: Event[Any]) -> None:
            # WatchFor's own devices and entities (created while it starts) are no news.
            if (entity_id := event.data.get("entity_id")) is not None:
                entity = er.async_get(hass).async_get(entity_id)
                if entity is not None and entity.platform == DOMAIN:
                    return
            if (device_id := event.data.get("device_id")) is not None:
                device = dr.async_get(hass).async_get(device_id)
                if device is not None and any(
                    isinstance(pair, tuple) and pair[:1] == (DOMAIN,)
                    for pair in device.identifiers
                ):
                    return
            self._report_soon(runner)

        @callback
        def entry_changed(change: Any, entry: Any) -> None:
            # Our own options change reloads WatchFor, which reports at start.
            # A foreign entry passing through a transitional state (one stuck
            # retrying its setup flips every few minutes) is no news either.
            if entry.domain != DOMAIN and entry.state not in TRANSITIONAL_STATES:
                self._report_soon(runner)

        self._unsubs += [
            hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, registry_changed),
            async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, entry_changed),
        ]

    @callback
    def _report_soon(self, runner: Runner) -> None:
        """Evaluate and send a report shortly after the last change (debounced, capped).

        Its listeners go with the entry (async_stop), so this never runs while stopping.
        Each change restarts the wait, but never past REPORT_SOON_MAX_SECONDS
        after the first one: a stream of registry events (a busy
        integration) never pushes the report back for good.
        """
        now = time.monotonic()
        if runner.soon_timer is not None:
            runner.soon_timer()
        else:
            runner.soon_first = now
        wait = min(
            REPORT_SOON_SECONDS, runner.soon_first + REPORT_SOON_MAX_SECONDS - now
        )
        if runner.last_soon is not None:
            wait = max(wait, runner.last_soon + REPORT_SOON_MIN_GAP_SECONDS - now)

        @callback
        def fire(_: datetime) -> None:
            runner.soon_timer = None
            runner.last_soon = time.monotonic()
            self._background(
                self._evaluate_and_ping(runner, force=True),
                f"watchfor report {runner.key}",
            )

        runner.soon_timer = async_call_later(self.hass, wait, fire)

    def _make_on_change(self, runner: Runner) -> Callable[[], None]:
        @callback
        def on_change() -> None:
            if runner.timer is not None or self._stopping:
                return

            @callback
            def fire(_: datetime) -> None:
                runner.timer = None
                self._background(
                    self._evaluate_and_ping(runner), f"watchfor evaluate {runner.key}"
                )

            runner.timer = async_call_later(
                self.hass, EVALUATION_DEBOUNCE_SECONDS, fire
            )

        return on_change

    def _make_on_occurrence(self, runner: Runner) -> Callable[[str], None]:
        @callback
        def on_occurrence(what: str) -> None:
            now = dt_util.utcnow()
            if (
                runner.last_occurrence is not None
                and (now - runner.last_occurrence).total_seconds() < OCCURRENCE_MIN_GAP
            ):
                return
            runner.last_occurrence = now
            runner.result = WatchResult(True, what)
            self._notify()
            if self.home.active:
                self.home.occurrence(runner)
                return
            self._background(
                self._ping(runner, ok=True, body=f"Happened: {what}"[:200]),
                f"watchfor occurrence {runner.key}",
            )

        return on_occurrence

    async def _tick(self, now: datetime) -> None:
        if not self.home.active:
            self._background(self._refresh_sensor_groups(), "watchfor sensor groups")
        # Every watch first, then Repairs (a move is one issue, never a flash
        # of per-watch ones).
        self.gone.batching = True
        try:
            for runner in list(self.runners.values()):
                evaluator = runner.evaluator
                if evaluator is None or not evaluator.sends_keepalive:
                    continue
                await self._evaluate_and_ping(runner)
        finally:
            self.gone.batching = False
        if not self._stopping:
            self.gone.sync_round()
            self.home.tick()

    async def _evaluate_and_ping(self, runner: Runner, *, force: bool = False) -> None:
        evaluator = runner.evaluator
        if evaluator is None or self._stopping or self._held:
            return
        now = dt_util.utcnow()
        if isinstance(evaluator, DeviceHealthEvaluator):
            # Batteries of leak, smoke and door sensors: their own limit.
            evaluator.safety_devices = self.home.safety_devices()
        result = evaluator.evaluate(now)
        if (
            self.quiet_until is not None
            and now < self.quiet_until
            and result.ok is False
            and (runner.result is None or runner.result.ok is not False)
        ):
            # A planned outage started from here (a Zigbee2MQTT restart): its
            # offline devices are no news; the last result and report stand.
            return
        changed = runner.result != result or (
            runner.result is not None and runner.result.note != result.note
        )
        runner.result = result
        if isinstance(evaluator, DeviceHealthEvaluator):
            self._sync_abandoned(evaluator, now)
            self._sync_stuck(evaluator, now)
            self._rearm(evaluator)
        if isinstance(evaluator, (DeviceHealthEvaluator, SystemHealthEvaluator)):
            self._rearm_entries(evaluator)
        if isinstance(evaluator, CustomEvaluator):
            self.gone.after_evaluate(runner, evaluator)
        if changed:
            self._notify()
        if self.home.active and self.home.covers(runner.key):
            # One report for the whole home: the channel sends it.
            if isinstance(evaluator, CustomEvaluator):
                self.gone.home_result(runner, evaluator, result)
            self.home.observe(runner)
            return
        if self.home.active and not runner.ping_url:
            # Beyond the home's 64 checks and never a monitor of its own.
            return
        # Beyond the home's 64 checks (rare): its own monitor, kept alive.
        if runner.values is not None:
            # WatchFor judges this watch from the values; no v1 report.
            return
        if isinstance(
            evaluator, CustomEvaluator
        ) and not await self.gone.async_before_report(runner, result):
            return
        since_last = (
            (now - runner.last_ping).total_seconds() if runner.last_ping else None
        )
        keepalive_due = since_last is None or since_last >= WATCH_KEEPALIVE_SECONDS
        if result.ok is None:
            # Undecided (just restarted, devices still coming back): nothing
            # new to say, but WatchFor still hears from us - the last report
            # again, so its state stays as it was.
            if keepalive_due and runner.sent_ok is not None:
                await self._ping(
                    runner, ok=runner.sent_ok, body=runner.sent_reason, again=True
                )
            return
        state_changed = result.ok != runner.sent_ok
        reason_changed = result.reason != runner.sent_reason
        if not (
            force
            or state_changed
            or keepalive_due
            or (reason_changed and not result.ok and (since_last or 0) >= 60)
        ):
            return
        if since_last is not None and since_last < MIN_PING_GAP_SECONDS:
            delay = MIN_PING_GAP_SECONDS - since_last
            if runner.timer is None:

                @callback
                def later(_: datetime) -> None:
                    runner.timer = None
                    self._background(
                        self._evaluate_and_ping(runner),
                        f"watchfor evaluate {runner.key}",
                    )

                runner.timer = async_call_later(self.hass, delay, later)
            return
        await self._ping(runner, ok=bool(result.ok), body=result.reason)

    def _report(
        self, runner: Runner, *, ok: bool, summary: str, again: bool = False
    ) -> str:
        """The structured ``watchfor.report/v1`` body of a ping."""
        result = runner.result
        gone = result is not None and (
            result.gone_only or (result.silent and result.gone == "all")
        )
        items = runner.result.items if runner.result and not again else ()
        if self.home.private:
            # Verdict and counts only: a generic summary, no rows.
            rows = [i for i in items if i.group is None and not i.quiet]
            evaluator = runner.evaluator
            summary = private_check(
                Check(
                    key="watch",
                    group=GROUP_DEVICES_OFFLINE
                    if runner.key == PRESET_DEVICE_HEALTH
                    else GROUP_WATCHES,
                    name="",
                    status="ok" if ok else "problem",
                    cause=CAUSE_SENSORS_GONE if gone else "",
                    counts=(
                        sum(1 for i in rows if not i.ok),
                        sum(1 for i in rows if i.ok),
                    ),
                ),
                describe.language(self.hass),
                spec_family(self.hass, evaluator.spec)
                if isinstance(evaluator, CustomEvaluator)
                else "",
            ).summary
            items = ()
        return build_report(
            # Private: no place in the report either.
            source_name=home_name(self.hass, self.entry.options),
            version=VERSION,
            ok=ok,
            summary=summary,
            # A repeated report has its summary only: the items of now are
            # not what it said.
            items=items,
            include_ok=bool(self.entry.options.get(CONF_REPORT_OK_ITEMS, True)),
            instance=self.instance or None,
            values_capable=self.values_capable(runner),
            cause=CAUSE_SENSORS_GONE if gone else None,
            severity=result.severity if result and result.gone_only else None,
            fix_url=REPAIRS_URL
            if gone
            else _stuck_url(runner.evaluator, private=is_private(self.entry.options)),
        )

    async def _ping(
        self, runner: Runner, *, ok: bool, body: str | None, again: bool = False
    ) -> bool:
        """Send ``body`` (the summary line) as a structured report.

        ``again`` repeats the last report (same state and summary). Nothing
        goes to a monitor paused in WatchFor (by a person, or by Home
        Assistant while the watch waits for a sensor) until it is resumed.
        """
        if runner.missing or await self.gone.async_paused(runner):
            return False
        try:
            await send_ping(
                self.session,
                runner.ping_url,
                "success" if ok else "fail",
                self._report(runner, ok=ok, summary=body or "", again=again),
                server=self.client.server,
                user_agent=USER_AGENT,
                content_type="application/json",
            )
        except WatchForRateLimitError:
            runner.last_error = "rate_limited"
            return False
        except WatchForConnectionError as err:
            runner.last_error = "connection"
            LOGGER.debug("Ping for %s not delivered: %s", runner.key, err)
            return False
        except WatchForError as err:
            runner.last_error = err.code or str(err.status)
            self.ping_refused(runner.key, err)
            if err.status == 404:
                runner.missing = True
                self._issue_missing(runner)
            elif err.status == 410:
                # Grouped into the home (0.6.0): never recreated.
                runner.missing = True
                self.home.legacy_retired()
            return False
        self.pings_sent += 1
        runner.last_ping = dt_util.utcnow()
        if ok and runner.sent_ok is False:
            runner.ok_reported_at = runner.last_ping
        elif not ok:
            runner.ok_reported_at = None
        runner.sent_ok = ok
        self.ping_refused(runner.key, None)
        runner.sent_reason = (
            body
            if not ok or again
            else (runner.result.reason if runner.result else None)
        )
        runner.last_error = None
        if isinstance(runner.evaluator, CustomEvaluator) and not again:
            self.gone.after_report(runner, ok=ok, result=runner.result)
        return True

    @callback
    def ping_refused(self, source: str, err: WatchForError | None) -> None:
        """A watch's ping refused for its address (Repairs), or delivered."""
        async_ping_refused(
            self.hass,
            self.entry.entry_id,
            source,
            refused=err is not None and err.code == PING_URL_REFUSED,
        )

    # For GoneSensors (0.5.0).
    ping = _ping

    def issue_missing(self, runner: Runner) -> None:
        """The monitor is gone from WatchFor: the recreate repair."""
        self._issue_missing(runner)

    def enabled_specs(self) -> dict[str, WatchSpec | None]:
        """Enabled watches by key (None for built-in ones)."""
        return self._enabled_keys()

    def severity_of(self, runner: Runner) -> str:
        """Critical or warning: the watch's own severity."""
        return self._severity(runner)

    @callback
    def evaluate_later(self, runner: Runner, wait: float) -> None:
        """Evaluate and report again in ``wait`` seconds (once)."""
        if runner.timer is not None:
            return

        @callback
        def later(_: datetime) -> None:
            runner.timer = None
            self._background(
                self._evaluate_and_ping(runner), f"watchfor evaluate {runner.key}"
            )

        runner.timer = async_call_later(self.hass, wait, later)

    @callback
    def plan_quiet(self, until: datetime) -> None:
        """A planned outage until then: devices going offline are no news."""
        self.quiet_until = until
        for runner in self.runners.values():
            if isinstance(runner.evaluator, CustomEvaluator):
                runner.evaluator.quiet_until = until

    @callback
    def update_options_quietly(self, options: dict[str, Any]) -> None:
        """Change options that nothing running uses: no hold, no reload."""
        self._options_at_start = dict(options)
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    def reports_through_home(self, key: str) -> bool:
        """A check of this install's home (registered: linked, or deferred).

        Its monitor per watch is the claim's to retire: WatchFor's API then
        answers 404 for it (a retired monitor lists nowhere), which is no
        "deleted" news. Nothing to re-create, nothing to remove.
        """
        return bool(self.home.home_id) and self.home.covers(key)

    @callback
    def clear_home_missing(self) -> None:
        """Drop "monitor deleted" Repairs of the home's checks (raised before)."""
        prefix = f"heartbeat_missing_{self.entry.entry_id}_"
        for domain, issue_id in list(ir.async_get(self.hass).issues):
            if domain != DOMAIN or not issue_id.startswith(prefix):
                continue
            key = issue_id.removeprefix(prefix)
            if key == PRESET_ALIVE or self.reports_through_home(key):
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    @callback
    def _issue_missing(self, runner: Runner) -> None:
        if self.reports_through_home(runner.key):
            # Retired with the claim (or about to be): the home reports it.
            LOGGER.debug(
                "The monitor per watch of %s is gone; the home reports it", runner.key
            )
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"heartbeat_missing_{self.entry.entry_id}_{runner.key}",
            is_fixable=True,
            severity=ir.IssueSeverity.ERROR,
            translation_key="heartbeat_missing",
            translation_placeholders={"watch": runner.name},
            data={
                "entry_id": self.entry.entry_id,
                "key": runner.key,
                "watch": runner.name,
            },
        )

    # ---------------------------------------------------------- sensor groups

    @property
    def restart_grace(self) -> timedelta:
        """How long devices may take to come back after a restart."""
        return timedelta(
            minutes=float(
                self.entry.options.get(
                    CONF_RESTART_GRACE_MINUTES, DEFAULT_RESTART_GRACE_MINUTES
                )
            )
        )

    @staticmethod
    def _custom_watch(runner: Runner) -> CustomEvaluator | None:
        """A custom watch over entities (not "must happen by", not built in)."""
        evaluator = runner.evaluator
        if isinstance(evaluator, CustomEvaluator) and not evaluator.spec.is_schedule:
            return evaluator
        return None

    @property
    def send_entity_ids(self) -> bool:
        """Send entity ids with sensor values (on unless switched off)."""
        return bool(self.entry.options.get(CONF_SEND_ENTITY_IDS, True))

    def values_entities(self, runner: Runner) -> list[str]:
        """The sensors a watch would send for sensor groups (sorted ids).

        Sensors and binary sensors that are not a person, a phone or a place.
        """
        evaluator = self._custom_watch(runner)
        if evaluator is None:
            return []
        return sorted(e for e in self._present(evaluator) if sendable(self.hass, e))

    def _present(self, evaluator: CustomEvaluator) -> list[str]:
        """What a watch covers minus sensors gone from Home Assistant.

        A gone sensor is never sent as a member (WatchFor would show it
        offline for good); it is the watch's business (Repairs, the card).
        """
        return [e for e in evaluator.entity_ids if sensor_status(self.hass, e) != GONE]

    def values_blockers(self, runner: Runner) -> list[str]:
        """Entities that keep a custom watch from sensor groups (sorted ids).

        What it watches that can't be sent: a lock, a switch, a person …
        """
        evaluator = self._custom_watch(runner)
        if evaluator is None:
            return []
        return sorted(e for e in self._present(evaluator) if not sendable(self.hass, e))

    def values_capable(self, runner: Runner) -> bool:
        """Could WatchFor judge this whole watch from values (told in v1)?

        Only when every entity it watches can be sent: a watch that also
        covers a lock or a switch stays judged in Home Assistant, or that
        part would be judged by nobody.
        """
        evaluator = self._custom_watch(runner)
        if evaluator is None or evaluator.spec.waiting or self.home.private:
            # Private mode sends no values (no names, no entity ids).
            return False
        present = self._present(evaluator)
        return bool(present) and all(sendable(self.hass, e) for e in present)

    def values_envelope(self, interval: int) -> Envelope:
        """Who sends: this home, this version, this instance."""
        return Envelope(
            home=home_name(self.hass, self.entry.options),
            version=VERSION,
            instance=self.instance,
            interval=interval,
            units_system=units_system(self.hass),
        )

    def _make_on_entity_change(
        self, runner: Runner
    ) -> Callable[[str, State | None, State | None], None]:
        @callback
        def on_entity_change(
            entity_id: str, new: State | None, old: State | None
        ) -> None:
            if runner.values is not None:
                runner.values.entity_changed(entity_id, new, old)

        return on_entity_change

    async def _refresh_sensor_groups(self) -> None:
        """Ask WatchFor about a few watches' monitors, then switch modes.

        One read at a time; the watches' own reports never wait for it (the
        tick starts it in the background).
        """
        if self._stopping or self._reading_groups:
            return
        self._reading_groups = True
        try:
            now = timestamp()
            remaining = self.client.rate_limit_remaining
            capable = [
                r.monitor_id
                for r in self.runners.values()
                # Every custom watch: one that isn't eligible is shown so.
                if r.monitor_id and not r.missing and self._custom_watch(r) is not None
            ]
            due = self.capabilities.due(capable, now)
            if due and (remaining is None or remaining >= 10):
                await self.capabilities.async_refresh(self.client, due, now)
                stored = self.capabilities.stored()
                if stored != (self.entry.data.get(CONF_SENSOR_GROUPS) or {}):
                    self.hass.config_entries.async_update_entry(
                        self.entry, data={**self.entry.data, CONF_SENSOR_GROUPS: stored}
                    )
        finally:
            self._reading_groups = False
        self._sync_all_values()

    @callback
    def _sync_all_values(self) -> None:
        now = timestamp()
        for runner in list(self.runners.values()):
            self._sync_values(runner, now)

    @callback
    def _sync_values(self, runner: Runner, now: float) -> None:
        """Values while WatchFor wants them, else Home Assistant judges (v1)."""
        if self._stopping:
            return
        groups = None
        if (
            not self.home.active
            and not runner.missing
            and now >= runner.values_blocked_until
            and self.values_capable(runner)
        ):
            groups = self.capabilities.enabled(runner.monitor_id, now)
        if groups is not None:
            if runner.values is None:
                LOGGER.debug("WatchFor judges %s now (sensor groups)", runner.key)
                runner.values = ValuesSender(self, runner, groups)
                runner.values.start()
                self._notify()
            elif groups != runner.values.groups:
                runner.values.update(groups)
            return
        if runner.values is None:
            return
        LOGGER.debug("Home Assistant judges %s again", runner.key)
        runner.values.stop()
        runner.values = None
        # WatchFor has heard no v1 report for a while: the next evaluation
        # reports whatever it finds (also when the 10 s gap defers it).
        runner.sent_ok = None
        runner.sent_reason = None
        self._notify()
        # Tell WatchFor at once what the watch says (state as of now).
        self._background(
            self._evaluate_and_ping(runner, force=True),
            f"watchfor evaluate {runner.key}",
        )

    @callback
    def values_delivered(self, runner: Runner) -> None:
        """A values ping arrived (it is a success ping for WatchFor too)."""
        self.pings_sent += 1
        runner.last_ping = dt_util.utcnow()
        runner.last_error = None
        runner.sent_ok = True
        runner.sent_reason = None
        runner.values_backoff = 0.0
        runner.values_warned = False

    @callback
    def values_refused(self, runner: Runner, status: int) -> None:
        """WatchFor refused a values ping: judge in Home Assistant for a while."""
        if status == 404:
            runner.missing = True
            self._issue_missing(runner)
        else:
            runner.values_backoff = refused_backoff(
                runner.values_backoff,
                VALUES_REFUSED_BACKOFF,
                VALUES_REFUSED_BACKOFF_MAX,
            )
            runner.values_blocked_until = timestamp() + runner.values_backoff
            if not runner.values_warned:
                runner.values_warned = True
                LOGGER.warning(
                    "WatchFor refused the sensor values of %s (HTTP %s); "
                    "Home Assistant judges this watch again and retries in "
                    "%d minutes",
                    runner.name,
                    status,
                    runner.values_backoff // 60,
                )
        self._sync_values(runner, timestamp())

    def sensor_groups_facts(self, runner: Runner) -> dict[str, Any] | None:
        """For the card: is this watch judged by WatchFor, with what sensors."""
        groups = self.capabilities.advertised(runner.monitor_id)
        if groups is None or not groups.enabled or runner.evaluator is None:
            return None
        sender = runner.values
        now = timestamp()
        blockers = self.values_blockers(runner)
        if sender is not None:
            state = "active"
        elif now < runner.values_blocked_until:
            state = "refused"
        elif blockers:
            state = "not_eligible"
        elif not self.values_capable(runner):
            state = "no_sensors"
        else:
            state = "waiting"
        if sender is not None and sender.sensors:
            sensors = sender.sensors
        else:
            sensors = [
                (entity_id, describe.entity_name(self.hass, entity_id), "")
                for entity_id in self.values_entities(runner)
            ]
        return {
            "state": state,
            "count": len(sensors),
            "sensors": [
                {
                    "entity_id": entity_id,
                    "name": name,
                    "online_only": scope == "availability",
                }
                for entity_id, name, scope in sensors[:MAX_LISTED_SENSORS]
            ],
            "more": max(len(sensors) - MAX_LISTED_SENSORS, 0),
            # Entities that keep the watch from sensor groups (not eligible).
            "blockers": blockers[:MAX_LISTED_BLOCKERS],
            "blockers_more": max(len(blockers) - MAX_LISTED_BLOCKERS, 0),
            "dropped": sender.dropped if sender else 0,
            "interval_s": sender.interval if sender else None,
            "last_values_at": sender.last_values_at.isoformat()
            if sender and sender.last_values_at
            else None,
            "rule_set": groups.rule_set_name,
            "url": self.client.dashboard_url(
                f"/monitors/{quote(runner.monitor_id, safe='')}?tab=alerting"
            ),
        }

    # ------------------------------------------------------- planned restarts

    def _restart_window_name(self) -> str:
        # Private: the window's name in WatchFor names no place.
        return monitor_name(self.hass, RESTART_WINDOW_SUFFIX, self.entry.options)

    def _restart_window_names(self) -> set[str]:
        """Ours, whichever mode opened it (private mode changes the name)."""
        return {
            monitor_name(self.hass, RESTART_WINDOW_SUFFIX),
            f"{PRIVATE_HOME_NAME} · {RESTART_WINDOW_SUFFIX}",
        }

    def _own_monitors(self) -> list[str]:
        """What a planned restart's window covers: in home mode the home only."""
        if self.home.active:
            monitor_ids = [self.home.monitor_id] if self.home.monitor_id else []
        else:
            monitor_ids = [r.monitor_id for r in self.runners.values() if r.monitor_id]
        return monitor_ids + list(self.entry.data.get(CONF_OUTSIDE_MONITORS) or [])

    async def _on_stop(self, _: Event[Any]) -> None:
        """Open a short maintenance window so a restart does not alert."""
        self._stopping = True
        if not self.can_write:
            return
        monitor_ids = self._own_monitors()
        minutes = int(
            self.entry.options.get(
                CONF_RESTART_GRACE_MINUTES, DEFAULT_RESTART_GRACE_MINUTES
            )
        )
        try:
            async with asyncio.timeout(STOP_CALL_TIMEOUT):
                await self.client.create_maintenance_window(
                    self._restart_window_name(),
                    duration_minutes=minutes,
                    monitor_ids=monitor_ids,
                    description=(
                        "Home Assistant is restarting. Alerts resume on their "
                        f"own after {minutes} minutes if it does not come back."
                    ),
                    exclude_from_sla=True,
                )
        except (TimeoutError, WatchForError) as err:
            LOGGER.debug("Could not open the restart window: %s", err)

    @callback
    def _schedule_restart_cleanup(self, _: datetime) -> None:
        self._background(
            self._cleanup_restart_windows(), "watchfor restart window cleanup"
        )

    async def _cleanup_restart_windows(self, *, home: bool | None = None) -> None:
        """Remove our restart window once pings flow again.

        Only a window of our name over this install's monitors alone (a
        window that also covers someone's router is theirs too). A home
        (``home``, default: in home mode) counts the home's monitor, the
        monitors per watch it made before 0.6.0 (the window a 0.5.x restart
        opened over them would hold every home alert after an upgrade) and
        its from-outside checks. Never while stopping: the window opened
        just now is the one that must stay.
        """
        if not self.can_write or self._stopping:
            return
        names = self._restart_window_names()
        home_mode = self.home.active if home is None else home
        ours = set(self._own_monitors())
        if home_mode:
            ours |= {self.home.monitor_id} - {""}
            ours |= {
                str(ref.get("monitor_id"))
                for ref in (self.entry.data.get(CONF_HEARTBEATS) or {}).values()
                if isinstance(ref, Mapping) and ref.get("monitor_id")
            }
        try:
            # Active, and upcoming: WatchFor shows a window that has just
            # begun as upcoming for up to a minute, which is when a 0.5.x
            # restart's window meets the claim at the upgrade.
            windows: dict[str, MaintenanceWindow] = {}
            for state in ("active", "upcoming"):
                for window in await self.client.list_maintenance_windows(
                    state=state, max_items=50
                ):
                    windows.setdefault(window.id, window)
            for window in windows.values():
                covered = set(window.monitor_ids)
                if window.name not in names or not covered or not covered <= ours:
                    continue
                if self._stopping:
                    return
                await self.client.delete_maintenance_window(window.id)
        except WatchForError as err:
            LOGGER.debug("Could not clean up the restart window: %s", err)

    async def async_cleanup_restart_windows_for_home(self) -> None:
        """Right after a claim converts: the home alerts at once, not in 15 min."""
        await self._cleanup_restart_windows(home=True)

    # ----------------------------------------------------------- inspection

    def _scope_facts(self, runner: Runner) -> dict[str, Any]:
        """Device health: what it watches, and integrations that look abandoned."""
        if isinstance(runner.evaluator, DeviceHealthEvaluator):
            return {
                "scope": runner.evaluator.scope,
                # For "Ignore": watched devices per integration (of the
                # problems only), the battery threshold, and how many are
                # left out by hand ("Ignored: N").
                "integrations": self._problem_integrations(runner),
                "battery_threshold": runner.evaluator.battery_threshold,
                "ignored": self._ignored_count(runner.evaluator),
                # Offline TVs, speakers and consoles the switch leaves out now.
                "not_counted": len(runner.evaluator.media_left_out),
                "abandoned": [
                    {
                        "domain": info.domain,
                        "name": info.name,
                        "count": info.count,
                        "since": info.since.isoformat(),
                    }
                    for info in suggestions(
                        self.entry.options,
                        runner.evaluator.abandoned,
                        dt_util.utcnow(),
                    )
                ],
            }
        return {}

    def _problem_integrations(self, runner: Runner) -> dict[str, dict[str, Any]]:
        evaluator = runner.evaluator
        assert isinstance(evaluator, DeviceHealthEvaluator)
        counts = evaluator.integration_devices
        domains = {
            item.integration
            for item in (runner.result.items if runner.result else ())
            if not item.ok and item.integration
        }
        return {
            domain: {
                "name": integration_name(self.hass, domain),
                "devices": counts.get(domain, 0),
            }
            for domain in sorted(domains)
        }

    def _ignored_count(self, evaluator: DeviceHealthEvaluator) -> int:
        # Left out by hand: excluded or snoozed ("Not counted" is apart).
        options = self.entry.options
        return (
            len(options.get(CONF_EXCLUDE_DEVICES) or [])
            + len(options.get(CONF_EXCLUDE_ENTITIES) or [])
            + len(options.get(CONF_SNOOZED_DEVICES) or {})
            + len(options.get(CONF_SNOOZED_BATTERIES) or {})
        )

    @callback
    def _rearm(self, evaluator: DeviceHealthEvaluator) -> None:
        """Drop the snoozes device health ended (back online, battery replaced)."""
        devices, batteries = evaluator.rearmed_devices, evaluator.rearmed_batteries
        if not devices and not batteries:
            return
        options = dict(self.entry.options)
        for key, done in (
            (CONF_SNOOZED_DEVICES, devices),
            (CONF_SNOOZED_BATTERIES, batteries),
        ):
            left = {k: v for k, v in (options.get(key) or {}).items() if k not in done}
            if left:
                options[key] = left
            else:
                options.pop(key, None)
        evaluator.rearmed_devices = set()
        evaluator.rearmed_batteries = set()
        LOGGER.debug("Device health checks again: %s", sorted(devices | batteries))
        # One options update, no reload (device health has dropped them).
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    @callback
    def _rearm_entries(
        self, evaluator: DeviceHealthEvaluator | SystemHealthEvaluator
    ) -> None:
        """Drop the integrations' snoozes that ended (loaded again, 24 h over)."""
        done = evaluator.rearmed_entries
        if not done:
            return
        evaluator.rearmed_entries = set()
        options = dict(self.entry.options)
        left = {
            k: v
            for k, v in (options.get(CONF_SNOOZED_ENTRIES) or {}).items()
            if k not in done
        }
        if left == (options.get(CONF_SNOOZED_ENTRIES) or {}):
            return
        if left:
            options[CONF_SNOOZED_ENTRIES] = left
        else:
            options.pop(CONF_SNOOZED_ENTRIES, None)
        LOGGER.debug("Integrations count again: %s", sorted(done))
        # No reload: the evaluators have dropped them.
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    def _sync_stuck(self, evaluator: DeviceHealthEvaluator, now: datetime) -> None:
        """Repairs: an integration that ran lately and keeps failing (on change)."""
        signature = tuple(
            sorted((d, i.count, i.since) for d, i in evaluator.stuck.items())
        )
        if signature == self._stuck_signature:
            return
        self._stuck_signature = signature
        lang = describe.language(self.hass)
        async_sync_stuck_issues(
            self.hass,
            self.entry.entry_id,
            evaluator.stuck,
            {
                d: (
                    describe.text(
                        lang, "since", time=describe.format_time(i.since, now)
                    ),
                    describe.plural(lang, "device", i.count),
                    describe.plural(
                        lang,
                        "counted_entry" if i.label else "counted_integration",
                        i.count,
                    ),
                    describe.plural(lang, "moved_devices", i.count),
                )
                for d, i in evaluator.stuck.items()
            },
        )

    def _sync_abandoned(self, evaluator: DeviceHealthEvaluator, now: datetime) -> None:
        """Keep the Repairs suggestions in step (only when the set changes)."""
        found = evaluator.abandoned
        due = {info.domain for info in suggestions(self.entry.options, found, now)}
        # "Due" is part of it: the issue appears once the 6 hours have passed.
        signature = (
            tuple(sorted((d, i.count, d in due) for d, i in found.items())),
            tuple(self.entry.options.get(CONF_ABANDON_DISMISSED) or []),
        )
        if signature == self._abandoned_signature:
            return
        self._abandoned_signature = signature
        lang = describe.language(self.hass)
        async_sync_issues(
            self.hass,
            self.entry.entry_id,
            self.entry.options,
            found,
            {
                d: describe.text(lang, "since", time=describe.format_time(i.since, now))
                for d, i in found.items()
            },
            now=now,
        )

    def _ping_facts(self, runner: Runner) -> dict[str, Any]:
        """When Home Assistant last reported this watch and how WatchFor waits."""
        last = runner.last_ping
        if runner.key == PRESET_ALIVE and self.home.active:
            home_pinger = async_get_home_pinger(self.hass, self.entry.entry_id)
            silence = int(self.home.data.get("silence_seconds") or 0)
            return {
                "last_ping_at": home_pinger.last_ping.isoformat()
                if home_pinger and home_pinger.last_ping
                else None,
                "ping_every_s": home_pinger.period if home_pinger else None,
                "alert_after_s": silence or None,
            }
        if runner.key == PRESET_ALIVE:
            pinger = async_get_alive_pinger(self.hass, self.entry.entry_id)
            last = pinger.last_ping if pinger else None
            silence = int(
                self.entry.options.get(CONF_SILENCE_MINUTES, DEFAULT_SILENCE_MINUTES)
            )
            # Pinged every minute; WatchFor alerts after period + grace.
            every: int | None = ALIVE_PERIOD_SECONDS
            alert_after: int | None = alive_detect_seconds(
                silence, self.alive_period_now()
            )
        elif runner.evaluator is not None and not runner.evaluator.sends_keepalive:
            every, alert_after = None, None
        else:
            every, alert_after = WATCH_KEEPALIVE_SECONDS, None
        return {
            "last_ping_at": last.isoformat() if last else None,
            "ping_every_s": every,
            "alert_after_s": alert_after,
        }

    def _severity(self, runner: Runner) -> str:
        """Critical for Home Assistant online and custom watches set so; warning otherwise."""
        if runner.key == PRESET_ALIVE:
            return "critical"
        spec = self._enabled_keys().get(runner.key)
        return (
            "critical"
            if spec is not None and spec.severity == "critical"
            else "warning"
        )

    def watches_payload(self) -> list[dict[str, Any]]:
        """The ``watches`` list of the card payload."""
        result: list[dict[str, Any]] = []
        # Home mode (0.6.5): the names its checks have in WatchFor (and so
        # its rules), to pick a watch's incidents from the home monitor's.
        names = self.home.check_names() if self.home.active else {}
        for runner in self.runners.values():
            reason = runner.result.reason if runner.result else None
            if runner.result is not None and runner.result.note:
                # Can't report right now: told on the card only.
                reason = ". ".join(filter(None, (reason, runner.result.note)))
            result.append(
                {
                    "id": runner.key,
                    "name": runner.name,
                    "kind": runner.kind,
                    "state": runner.state,
                    "reason": reason or None,
                    "monitor_id": runner.monitor_id,
                    **({"check_names": names.get(runner.key)} if names else {}),
                    # How WatchFor alerts on it: the card colours a failing
                    # watch red (critical) or amber (warning) from this.
                    "severity": self._severity(runner),
                    # Named in the watch, gone from Home Assistant (0.4.3+).
                    "missing": list(runner.evaluator.missing)
                    if isinstance(runner.evaluator, CustomEvaluator)
                    else [],
                    # The card shows "recovering" while WatchFor closes the
                    # incident that this OK report ends.
                    "ok_reported_at": runner.ok_reported_at.isoformat()
                    if runner.ok_reported_at
                    else None,
                    "icon": ICON_HINTS_MDI.get(runner.icon, ICON_HINTS_MDI["custom"]),
                    "icon_hint": runner.icon,
                    "problems": runner.result.problems if runner.result else 0,
                    "items": card_items(runner.result.items) if runner.result else [],
                    # Undecided (0.6.5): why, and until when if known, so the
                    # card never shows a bare "Unknown".
                    **self._pending_facts(runner),
                    **self._ping_facts(runner),
                    **self._scope_facts(runner),
                    **self._backup_facts(runner),
                    "sensor_groups": self.sensor_groups_facts(runner),
                    **self.gone.facts(runner),
                }
            )
        return result

    @staticmethod
    def _pending_facts(runner: Runner) -> dict[str, Any]:
        """Why a watch shows no verdict, and until when (if known)."""
        if runner.state != "unknown":
            return {}
        result = runner.result
        if result is None:
            return {"pending": PENDING_FIRST_CHECK}
        return {
            "pending": result.pending or PENDING_FIRST_CHECK,
            "pending_until": result.until.isoformat() if result.until else None,
        }

    def _backup_facts(self, runner: Runner) -> dict[str, Any]:
        """Backups: when the last successful backup was ("Recently" on the card)."""
        if runner.key != PRESET_BACKUPS or not runner.result or not runner.result.items:
            return {}
        since = runner.result.items[0].since
        return {"last_success_at": since.isoformat() if since else None}

    def sensor_groups_offer(self) -> str | None:
        """A watch's monitor WatchFor offers sensor groups for, while none is on.

        For the card's tip; None when no watch could have them or one has.
        """
        offered: str | None = None
        for runner in self.runners.values():
            if (
                not isinstance(runner.evaluator, CustomEvaluator)
                or not runner.monitor_id
            ):
                continue
            groups = self.capabilities.advertised(runner.monitor_id)
            if groups is None:
                continue
            if groups.enabled:
                return None
            offered = offered or runner.monitor_id
        return offered


DATA_ALIVE: Final = f"{DOMAIN}_alive_pingers"


class AlivePinger:
    """The "Home Assistant online" dead-man switch.

    Needs only the stored ping URL (no API key, no OAuth token), starts at the
    very beginning of setup and keeps running while the WatchFor API is down,
    rate-limited or the sign-in expired — those must never look like
    "Home Assistant offline". Stops when the entry is unloaded, removed or
    disabled.
    """

    def __init__(
        self, hass: HomeAssistant, entry_id: str, ping_url: str, server: str
    ) -> None:
        """Remember where to ping (only ever on ``server`` or its ingest host)."""
        self.hass = hass
        self.entry_id = entry_id
        self.ping_url = ping_url
        self.server = normalize_server(server)
        self.session: aiohttp.ClientSession = async_get_clientsession(hass)
        self.pings_sent = 0
        self.last_ping: datetime | None = None
        self.last_error: str | None = None
        self.missing = False
        self._unsubs: list[CALLBACK_TYPE] = []
        self._task: asyncio.Task[None] | None = None

    @callback
    def start(self) -> None:
        """Ping now and then every minute (until Home Assistant stops)."""
        self._unsubs.append(
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._on_stop)
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass,
                self._tick,
                timedelta(seconds=ALIVE_PERIOD_SECONDS),
                name="WatchFor online heartbeat",
                cancel_on_shutdown=True,
            )
        )
        self._task = self.hass.async_create_background_task(
            self._ping(), "watchfor online heartbeat"
        )

    @callback
    def stop(self) -> None:
        """Stop pinging."""
        while self._unsubs:
            self._unsubs.pop()()
        if self._task is not None and not self._task.done():
            self._task.cancel()

    @callback
    def _on_stop(self, _: Event[Any]) -> None:
        self.stop()

    async def _tick(self, _: datetime) -> None:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or entry.disabled_by is not None:
            async_stop_alive_pinger(self.hass, self.entry_id)
            return
        await self._ping()

    async def _ping(self) -> None:
        if self.missing:
            return
        try:
            await send_ping(
                self.session,
                self.ping_url,
                "success",
                None,
                server=self.server,
                user_agent=USER_AGENT,
            )
        except WatchForError as err:
            self.last_error = err.code or str(err.status)
            if err.code == PING_URL_REFUSED:
                async_ping_refused(self.hass, self.entry_id, "alive", refused=True)
            if err.status == 404:
                self.missing = True
                entry = self.hass.config_entries.async_get_entry(self.entry_id)
                if entry is not None and (entry.data.get(CONF_HOME) or {}).get("id"):
                    # The home's claim made this monitor the home: expected.
                    return
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    f"heartbeat_missing_{self.entry_id}_{PRESET_ALIVE}",
                    is_fixable=True,
                    severity=ir.IssueSeverity.ERROR,
                    translation_key="heartbeat_missing",
                    translation_placeholders={
                        "watch": preset_label(self.hass, PRESET_ALIVE)
                    },
                    data={
                        "entry_id": self.entry_id,
                        "key": PRESET_ALIVE,
                        "watch": preset_label(self.hass, PRESET_ALIVE),
                    },
                )
            LOGGER.debug("Online heartbeat not delivered: %s", self.last_error)
            return
        self.pings_sent += 1
        self.last_ping = dt_util.utcnow()
        self.last_error = None
        async_ping_refused(self.hass, self.entry_id, "alive", refused=False)


@callback
def async_ensure_alive_pinger(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Start (or keep) the online heartbeat of an entry from its stored URL."""
    # The home's own alive ping: in home mode, and next to the legacy one
    # while a claim waits (its answer says when the home is active).
    async_ensure_home_pinger(hass, entry)
    pingers: dict[str, AlivePinger] = hass.data.setdefault(DATA_ALIVE, {})
    presets = entry.options.get(CONF_PRESETS) or {}
    ref = (entry.data.get(CONF_HEARTBEATS) or {}).get(PRESET_ALIVE) or {}
    ping_url = ref.get("ping_url") if presets.get(PRESET_ALIVE) else None
    home = entry.data.get(CONF_HOME) or {}
    if is_home_mode(entry) or (ping_url and ping_url == home.get("ping_url")):
        # The home's own ping covers it (a fresh install keeps the home's
        # monitor as its online heartbeat, for older versions).
        ping_url = None
    current = pingers.get(entry.entry_id)
    if current is not None and current.ping_url == ping_url:
        return
    if (old := pingers.pop(entry.entry_id, None)) is not None:
        old.stop()
    if ping_url:
        pinger = AlivePinger(
            hass,
            entry.entry_id,
            str(ping_url),
            str(entry.data.get(CONF_SERVER) or ""),
        )
        pingers[entry.entry_id] = pinger
        pinger.start()


@callback
def async_stop_alive_pinger(hass: HomeAssistant, entry_id: str) -> None:
    """Stop the online heartbeats of an entry (its own and the home's)."""
    async_stop_home_pinger(hass, entry_id)
    pinger = hass.data.get(DATA_ALIVE, {}).pop(entry_id, None)
    if pinger is not None:
        pinger.stop()


@callback
def async_get_alive_pinger(hass: HomeAssistant, entry_id: str) -> AlivePinger | None:
    """Return the running online heartbeat of an entry, if any."""
    pinger: AlivePinger | None = hass.data.get(DATA_ALIVE, {}).get(entry_id)
    return pinger


async def async_delete_entry_monitors(
    client: WatchForClient, heartbeats: Mapping[str, Any], *, pause_only: bool
) -> None:
    """Delete (or pause) every monitor this entry created."""
    for ref in heartbeats.values():
        monitor_id = ref.get("monitor_id") if isinstance(ref, Mapping) else None
        if not monitor_id:
            continue
        try:
            if pause_only:
                await client.pause_monitor(str(monitor_id))
            else:
                await client.delete_monitor(str(monitor_id))
        except WatchForError as err:
            LOGGER.debug("Could not remove monitor %s: %s", monitor_id, err)
