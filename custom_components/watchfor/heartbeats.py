"""Home Assistant → WatchFor: the watches, the home's report and restarts.

Every watch is judged here and its verdict goes in the home's one report
(``home.py``): on change and every 10 minutes. The home's alive ping is the
dead-man switch: WatchFor alerts when it stops. A clean stop (restart,
update) opens a short maintenance window first, so planned restarts never
alert; if Home Assistant does not come back before the window ends, the
alert goes out as usual.

One mode (0.7.0): no monitor per watch any more. WatchFor removes the old
ones of an install that had them when its home is registered.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
import hashlib
import time
from typing import TYPE_CHECKING, Any, Final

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
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    instance_id,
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
from .addons import CONF_SNOOZED_ADDONS, AddonWatch
from .api import (
    HomeAlerting,
    MaintenanceWindow,
    WatchForClient,
    WatchForError,
    WatchForNotFoundError,
)
from .cant_check import cant_check_facts, configure_ignored, sensor_uses
from .catch_up import IncidentCatchUp
from .const import (
    ALL_PRESETS,
    CONF_ABANDON_DISMISSED,
    CONF_COORDINATORS_EXCLUDED,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_EXTRA_TAGS,
    CONF_NAMES_PRIVATE,
    CONF_OUTSIDE_MONITORS,
    CONF_POLL_INTERVAL,
    CONF_PRESETS,
    CONF_RESTART_GRACE_MINUTES,
    CONF_SNOOZED_BATTERIES,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_ENTRIES,
    CONF_WATCHES,
    DEFAULT_RESTART_GRACE_MINUTES,
    DOMAIN,
    EVALUATION_DEBOUNCE_SECONDS,
    LOGGER,
    PRESET_ALIVE,
    PRESET_BACKUPS,
    PRESET_DEVICE_HEALTH,
    PRESET_SYSTEM_HEALTH,
    PRESET_ZIGBEE,
    REPORT_SOON_MAX_SECONDS,
    REPORT_SOON_MIN_GAP_SECONDS,
    REPORT_SOON_SECONDS,
    SIGNAL_STATUS_UPDATED,
    SIGNAL_WATCHES_UPDATED,
    TAG_HOME_ASSISTANT,
)
from .discovery import watch_name
from .errorlog import CONF_SNOOZED_ERROR_LOGS, ErrorLog
from .gone import GoneSensors
from .home import (
    PRIVATE_HOME_NAME,
    SIGNAL_HOME_ALIVE,
    STATE_WAITING_FOR_SLOT,
    HomeChannel,
    async_ensure_home_pinger,
    async_get_home_pinger,
    device_health_failing,
    is_private,
    watchfor_alerts_off,
    watchfor_severity,
)
from .home_report import REFRESH_SECONDS
from .host import HostMonitor
from .quiet import carry_key, is_quiet, take_carry
from .report import KIND_EVENT, ReportItem, card_items
from .restarts import RestartTracker, first_setup
from .safety import SafetySensors
from .watches import (
    PENDING_FIRST_CHECK,
    PENDING_GRACE,
    PENDING_NO_HOME,
    PENDING_NOT_SEEN,
    PENDING_STARTING,
    PENDING_WAITING_SLOT,
    BackupEvaluator,
    CustomEvaluator,
    DeviceHealthEvaluator,
    Evaluator,
    Memory,
    SystemHealthEvaluator,
    WatchResult,
    WatchSpec,
    ZigbeeEvaluator,
    fresh_watches,
    integration_name,
    memory_key,
    watch_icon,
)
from .z2m import Z2mAvailability
from .zigbee import note_zha_down, zha_still_down

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .zigbee import ZigbeeCoordinator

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


STOP_CALL_TIMEOUT: Final = 6.0
RESTART_WINDOW_CLEANUP_DELAY: Final = 90.0
OCCURRENCE_MIN_GAP: Final = 60.0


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


def _spec_of(runner: Runner) -> WatchSpec | None:
    """A watch of your own's spec (None for a built-in one)."""
    evaluator = runner.evaluator
    return evaluator.spec if isinstance(evaluator, CustomEvaluator) else None


def _failing(runner: Runner) -> tuple[str, ...]:
    """Device health's failing checks, once judged (else none: all of them count)."""
    evaluator = runner.evaluator
    if runner.result is None or not isinstance(evaluator, DeviceHealthEvaluator):
        return ()
    return device_health_failing(evaluator.split)


@dataclass(slots=True)
class Runner:
    """One watch: its evaluator, its last verdict and its timers."""

    key: str
    name: str
    kind: str
    evaluator: Evaluator | None = None
    result: WatchResult | None = None
    # The last decided outcome: a moment's doubt (a sensor away briefly)
    # keeps showing it.
    held_ok: bool | None = None
    timer: CALLBACK_TYPE | None = None
    # "Report soon" after a registry / integration change (device health).
    soon_timer: CALLBACK_TYPE | None = None
    last_soon: float | None = None
    soon_first: float = 0.0
    last_occurrence: datetime | None = None
    icon: str = "custom"

    @property
    def state(self) -> str:
        """ok, failing or unknown (for the card and diagnostics)."""
        ok = self.shown_ok
        if ok is None:
            return "unknown"
        return "ok" if ok else "failing"

    @property
    def shown_ok(self) -> bool | None:
        """The outcome to show: a moment's doubt keeps the last decided one."""
        result = self.result
        if result is None:
            return None
        if result.ok is None and result.hold:
            return self.held_ok
        return result.ok


@dataclass(frozen=True, slots=True)
class HealthCarry:
    """System and device health's clocks over a quiet reload (0.7.2).

    An Ignore or any settings change reloads the entry: what was reported
    stays, since the same time (WatchFor never resolves and reopens it), and
    a failing integration's wait goes on, in both watches.
    """

    stopped_since: dict[str, datetime]
    reported: frozenset[str]
    failing_since: dict[str, datetime]
    device_failing_since: dict[str, datetime]


# Options whose change doesn't reload the entry (nothing that runs uses them).
# Snoozes are cleared by device health itself, which has dropped them already.
NO_RELOAD_OPTIONS: Final = frozenset(
    {
        # Applied in place by the options flow (QA final: never a reload).
        CONF_POLL_INTERVAL,
        CONF_ABANDON_DISMISSED,
        CONF_SNOOZED_DEVICES,
        CONF_SNOOZED_BATTERIES,
    }
)
# The watches' last verdicts per entry, carried over a reload (0.7.1).
DATA_RESULTS_CARRY: Final = carry_key("results_carry")
# System and device health's clocks per entry, over a quiet reload (0.7.2).
DATA_HEALTH_CARRY: Final = carry_key("health_carry")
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
        home_only: bool = False,
    ) -> None:
        """Prepare runners from the entry's options; nothing starts yet.

        ``can_write``: the home may be registered and changed. ``home_only``:
        nothing else in WatchFor may (``homes:own``, 0.7).
        """
        self.hass = hass
        self.entry = entry
        self.client = client
        self.can_write = can_write
        self.home_only = home_only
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
        # The planned-restart window's cleanup ran (once per start, 0.7.1).
        self._restart_cleanup_done = False
        # Set up while Home Assistant starts (not a reload): when it booted.
        self.booted_at = None if hass.state is CoreState.running else dt_util.utcnow()
        # 0.7.1: the watches whose start hold ended early (what they read is
        # back); a reload inside the hold keeps it (the home carries it).
        self.released: set[str] = set()
        # When Home Assistant had started: only a reading reported after it
        # is "back" (a restored value isn't). The home carries it too.
        self.ha_started_at: datetime | None = None
        # Sensors that left Home Assistant (0.5.0).
        self.gone = GoneSensors(self)
        # 0.7: a watch turned OK: read WatchFor again soon (its incident closes).
        self.catch_up = IncidentCatchUp(hass, self._refresh_watchfor)
        # A planned outage (a Zigbee2MQTT restart started from here): until
        # then a new problem isn't reported (the last report stands).
        self.quiet_until: datetime | None = None
        # The Zigbee2MQTT Availability tip (0.5.0).
        self.z2m = Z2mAvailability(hass, entry.entry_id)
        # One home, one channel: every watch's verdict goes in one report to
        # the home's token.
        self.home = HomeChannel(self)
        # Newly paired leak, smoke and door sensors join their watch (0.6.0).
        self.safety = SafetySensors(hass, entry)
        # Host resources (0.7): CPU, memory, disk and database of this machine.
        self.host = HostMonitor(hass, entry, self.home.host_changed)
        # Unexpected restarts (0.7): System health counts them.
        self.restarts = RestartTracker(hass, entry.entry_id)
        # 0.7.2, System health: error-log spikes and apps that should run.
        self.errors = ErrorLog(hass, entry.entry_id, entry.options)
        self.errors.on_released = partial(self._release, CONF_SNOOZED_ERROR_LOGS)
        self.addons = AddonWatch(hass, entry.options)
        self.addons.on_released = partial(self._release, CONF_SNOOZED_ADDONS)
        self.addons.background = self._background
        self.addons.outage_reported = self._outage_reported
        # A quiet reload's System and device health clocks (taken at the start).
        self._health_carry: HealthCarry | None = None
        # 0.7.2 QA final: the watches turned on since the last setup in this
        # Home Assistant run (they start from what they read).
        self.fresh_keys: set[str] = set()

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
        released = key in self.released
        if spec is not None:
            custom = CustomEvaluator(self.hass, spec)
            if self.booted_at is not None and not released:
                # Starting: integrations bring their entities late (0.7.1:
                # until every sensor that reported before is back).
                custom.missing_after += self.restart_grace
                custom.booted_at = self.booted_at
            self.gone.configure(custom)
            # 0.7: sensors ignored while they can't report.
            configure_ignored(custom, options, self)
            # 0.7.2 review: held behind a coordinator only while it is reported.
            custom.coordinator_reported = self._coordinator_reported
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
            # The start's hold (0.7.1: also through a reload inside it).
            health.booted_at = None if released else self.booted_at
            # 0.7.4: a server's app running again (the Supervisor's word).
            health.app_running = self.addons.server_running
            health.released = released
            if self._health_carry is not None:
                health.failing_since.update(self._health_carry.device_failing_since)
            return health
        if key == PRESET_SYSTEM_HEALTH:
            system = SystemHealthEvaluator(self.hass, key, name, options)
            # When each pending update first showed up, across restarts.
            system.memory = Memory(self.hass, memory_key(self.entry.entry_id, key))
            # An integration that can't reach its device is device health's
            # only while device health watches it (0.6.5).
            system.covers_entry = self._device_health_covers
            # 0.7.4: and a ZHA the Zigbee coordinator watch reports down.
            system.zha_reported = self._zha_reported
            system.recent_restarts = self.restarts.recent
            system.sources = [self.errors.news, self.addons.news]
            if self._health_carry is not None:
                system.failing_since.update(self._health_carry.failing_since)
            return system
        if key == PRESET_ZIGBEE:
            zigbee = ZigbeeEvaluator(self.hass, key, name, options)
            # Since when a coordinator has been down, across restarts.
            zigbee.memory = Memory(self.hass, memory_key(self.entry.entry_id, key))
            # …and never later than the problem WatchFor already has (QA final).
            zigbee.problem_since = lambda: self.home.problem_since(key)
            # 0.7.1: the start's hold ends once its coordinators are up.
            if not released:
                zigbee.booted_at = self.booted_at
                zigbee.hold_until = self.home.hold_end()
            return zigbee
        return None

    def _outage_reported(self, domain: str) -> bool:
        """Device health reports an integration's outage right now (0.7.4).

        Matter or Z-Wave JS that can't reach its server: System health
        doesn't report its app as stopped too.
        """
        health = self._device_health()
        return health is not None and any(
            stuck.domain == domain for stuck in health.stuck.values()
        )

    def _zha_reported(self, entry_id: str) -> bool:
        """The Zigbee coordinator watch reports this ZHA entry down right now (0.7.4).

        Only while that watch is on: System health then doesn't name ZHA in
        "Integrations not loading" too (one lost radio, one incident).
        """
        runner = self.runners.get(PRESET_ZIGBEE)
        zigbee = runner.evaluator if runner is not None else None
        return isinstance(zigbee, ZigbeeEvaluator) and entry_id in zigbee.zha_down

    def _in_order(self) -> list[Runner]:
        """The watches in the order a round judges them: System health last (0.7.4).

        It leaves out what another watch reports right now (Device health's
        server outages, the Zigbee coordinator watch's ZHA), so it reads
        their verdicts of the same round (after a reload or a restart too).
        """
        runners = list(self.runners.values())
        return [r for r in runners if r.key != PRESET_SYSTEM_HEALTH] + [
            r for r in runners if r.key == PRESET_SYSTEM_HEALTH
        ]

    def _device_health(self) -> DeviceHealthEvaluator | None:
        """Device health's evaluator, when that watch is on."""
        runner = self.runners.get(PRESET_DEVICE_HEALTH)
        evaluator = runner.evaluator if runner is not None else None
        return evaluator if isinstance(evaluator, DeviceHealthEvaluator) else None

    def _coordinator_reported(self, coordinator: ZigbeeCoordinator) -> bool:
        """Whether an enabled watch reports this coordinator being away (0.7.2 review).

        The Zigbee watch, unless it leaves the coordinator out; else Device
        health's line ("Zigbee2MQTT Bridge offline (since …), devices
        unreachable"), when it watches a device behind that coordinator (not
        snoozed, its integration not ignored): watching another device of
        the same integration (an MQTT plug) says nothing. A watch holds
        sensors behind it only then: never in silence.
        """
        options = self.entry.options
        presets = options.get(CONF_PRESETS) or {}
        if presets.get(PRESET_ZIGBEE) and coordinator.key not in (
            options.get(CONF_COORDINATORS_EXCLUDED) or []
        ):
            return True
        health = self._device_health()
        return health is not None and health.speaks_for(coordinator)

    def _device_health_covers(self, entry_id: str) -> bool:
        """Whether device health watches a config entry's devices."""
        health = self._device_health()
        return health is not None and health.covers_entry(entry_id)

    def long_offline(self) -> list[dict[str, Any]]:
        """Leftover integrations for the card's "still offline" nudge (0.6.5)."""
        health = self._device_health()
        return list(health.long_offline) if health is not None else []

    async def async_start(self) -> None:
        """Start evaluators, timers and listeners, then the home."""
        self._options_at_start = dict(self.entry.options)
        self._unsubs.append(
            async_dispatcher_connect(
                self.hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._entry_updated
            )
        )
        await self.gone.async_load()
        self.gone.drop_stale_issues()
        # The first setup since Home Assistant started (never a reload, also
        # after a setup retry): a stop that wasn't clean before it counts.
        await self.restarts.async_start(
            starting=first_setup(self.hass, self.entry.entry_id)
        )
        # 0.7.1: a reload (options saved) starts from the last verdicts, so
        # the watches' entities never read "unknown" meanwhile.
        carried = take_carry(self.hass, DATA_RESULTS_CARRY, self.entry.entry_id) or {}
        # 0.7.2: and from System and device health's clocks (a quiet reload
        # only).
        self._health_carry = take_carry(
            self.hass, DATA_HEALTH_CARRY, self.entry.entry_id
        )
        if self._health_carry is not None:
            self.addons.stopped_since = dict(self._health_carry.stopped_since)
            self.addons.reported = set(self._health_carry.reported)
        if (self.entry.options.get(CONF_PRESETS) or {}).get(PRESET_SYSTEM_HEALTH):
            # 0.7.2: counted and learned only while System health is on.
            await self.errors.async_start()
            self.addons.start()
        enabled = self._enabled_keys()
        # 0.7.2 QA final: one turned on just now starts from what it reads.
        fresh = fresh_watches(self.hass, self.entry.entry_id, enabled)
        self.fresh_keys = fresh
        for key, spec in enabled.items():
            evaluator = self._evaluator(key, spec)
            if evaluator is not None:
                evaluator.reported_after = self.ha_started_at
                evaluator.fresh = key in fresh
            runner = Runner(
                key=key,
                name=watch_name(self.hass, spec.name)
                if spec
                else preset_label(self.hass, key),
                kind="custom" if spec else "preset",
                evaluator=evaluator,
                icon=watch_icon(self.hass, key, spec),
                result=carried.get(key),
            )
            self.runners[key] = runner
            if evaluator is not None:
                await evaluator.async_start(
                    self._make_on_change(runner), self._make_on_occurrence(runner)
                )
            if isinstance(evaluator, DeviceHealthEvaluator):
                self._watch_for_changes(runner)
        self._sync_alive()
        async_ensure_home_pinger(self.hass, self.entry)
        # A planned-restart window is removed once Home Assistant is back:
        # 90 s after the start, or (0.7.1) at the home's first alive ping
        # that got through, if that is sooner.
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
        self._unsubs.append(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_HOME_ALIVE.format(self.entry.entry_id),
                self._schedule_restart_cleanup,
            )
        )
        pinger = async_get_home_pinger(self.hass, self.entry.entry_id)
        if pinger is not None and pinger.pings_sent:
            self._schedule_restart_cleanup()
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
        try:
            await self.z2m.async_start()
        except HomeAssistantError as err:
            # MQTT loaded but not set up (yet): the tip waits; WatchFor runs.
            LOGGER.debug("Zigbee2MQTT tip not started: %s", err)
        # The host's source first: the home's check list is complete from the
        # start (never "host resources removed" at a reload).
        await self.host.async_find_source()
        await self.home.async_start()
        self.safety.start()
        self._notify()
        self._unsubs.append(async_at_started(self.hass, self._on_started))
        self._background(self._async_sync_private_names(), "watchfor private names")
        # Host resources (0.7): read in the background (the first CPU reading
        # takes half a second); the home picks the check up when it comes.
        self._background(self.host.async_start(), "watchfor host resources")

    async def _async_sync_private_names(self) -> None:
        """Private mode switched: the from-outside checks renamed to match.

        "Home · Website" in private mode, the location's name otherwise (the
        home itself is named by WatchFor). Best effort: a monitor that
        refuses is logged and tried again at the next start.
        """
        want = is_private(self.entry.options)
        done = self.entry.data.get(CONF_NAMES_PRIVATE)
        if done is None and not want:
            # Named as always (standard mode): nothing to change.
            self._set_names_private(want)
            return
        if done == want or not self.can_write or self.home_only:
            return
        if await self._async_rename_outside(want) and not self._stopping:
            self._set_names_private(want)

    async def _async_rename(self, monitor_id: str, body: dict[str, Any]) -> bool:
        """Rename one monitor (True: renamed, or gone from WatchFor)."""
        try:
            await self.client.update_monitor(monitor_id, body)
        except WatchForNotFoundError:
            return True
        except WatchForError as err:
            LOGGER.warning(
                "Could not rename a WatchFor monitor for private mode (%s)",
                err.status,
            )
            return False
        return True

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
            ok &= await self._async_rename(monitor_id, {"name": renamed})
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
        if self.ha_started_at is None:
            # 0.7.1: what reports from now on is back after a restart; a
            # value restored while Home Assistant started is not.
            self.ha_started_at = dt_util.utcnow()
        for runner in self.runners.values():
            if runner.evaluator is not None:
                runner.evaluator.reported_after = self.ha_started_at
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

    async def _first_round(self) -> None:
        """Every watch once, then the whole home in one report."""
        self.gone.batching = True
        try:
            for runner in self._in_order():
                if runner.evaluator is not None:
                    await self._evaluate(runner)
        finally:
            self.gone.batching = False
        if not self._stopping:
            self.gone.sync_round()
            self.home.request_refresh()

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
    def _forget_turned_off(self) -> None:
        """A watch turned off forgets what it kept as down (0.7.2 QA final).

        Turned on again later, an old time never comes back with it (a
        coordinator back meanwhile "offline since 08:08" at once). The
        shared record of a ZHA that is still down stays (0.7.2 review, round
        6): it is what makes that ZHA count for Device health and the
        Zigbee watch after a restart; it goes once ZHA runs or is removed.
        """
        on = set(self._enabled_keys())
        off = [
            runner.evaluator
            for key, runner in self.runners.items()
            if key not in on and runner.evaluator is not None
        ]
        if not off:
            return
        dropped = set().union(*(evaluator.forget_down() for evaluator in off))
        note_zha_down(
            self.hass,
            {},
            {key for key in dropped if not zha_still_down(self.hass, key)},
        )

    @callback
    def async_stop(self) -> None:
        """Stop evaluators and timers (entry unload).

        A quiet reload (options saved) goes on from the watches' verdicts;
        an unload that isn't one (disabled, removed, stopping) keeps none.
        """
        self._stopping = True
        self._forget_turned_off()
        if is_quiet(self.hass, self.entry.entry_id):
            self.hass.data.setdefault(DATA_RESULTS_CARRY, {})[self.entry.entry_id] = {
                key: runner.result
                for key, runner in self.runners.items()
                if runner.result is not None
            }
            system = self.runners.get(PRESET_SYSTEM_HEALTH)
            device = self._device_health()
            self.hass.data.setdefault(DATA_HEALTH_CARRY, {})[self.entry.entry_id] = (
                HealthCarry(
                    stopped_since=dict(self.addons.stopped_since),
                    reported=frozenset(self.addons.reported),
                    failing_since=dict(system.evaluator.failing_since)
                    if system is not None
                    and isinstance(system.evaluator, SystemHealthEvaluator)
                    else {},
                    device_failing_since=dict(device.failing_since)
                    if device is not None
                    else {},
                )
            )
        while self._unsubs:
            self._unsubs.pop()()
        self.home.stop()
        self.host.stop()
        self.errors.stop()
        self.addons.stop()
        self.safety.stop()
        self.gone.async_stop()
        self.z2m.async_stop()
        self.catch_up.stop()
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
            if runner.evaluator is not None:
                runner.evaluator.stop()

    @callback
    def _notify(self) -> None:
        """Tell entities and the card that a watch changed."""
        async_dispatcher_send(
            self.hass, SIGNAL_WATCHES_UPDATED.format(self.entry.entry_id)
        )
        async_dispatcher_send(self.hass, SIGNAL_STATUS_UPDATED)

    @callback
    def notify(self) -> None:
        """The home changed (registered, removed, refused, a new state)."""
        self._sync_alive()
        self._notify()

    @callback
    def _sync_alive(self) -> None:
        """Home Assistant online: OK with a home, else not watched at all.

        With a home its alive ping says it (it runs even while the WatchFor
        API is unreachable). Without one nothing pings WatchFor, so it is
        never shown as OK.
        """
        if (runner := self.runners.get(PRESET_ALIVE)) is None:
            return
        if not self.home.active:
            runner.result = WatchResult(None, "", pending=PENDING_NO_HOME)
        elif self.home.data.get("state") == STATE_WAITING_FOR_SLOT:
            # 0.7 QA: pinged, but WatchFor stays quiet until it has a slot.
            runner.result = WatchResult(None, "", pending=PENDING_WAITING_SLOT)
        else:
            runner.result = WatchResult(True, "")

    # ------------------------------------------------------------- evaluating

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
            self._background(self._evaluate(runner), f"watchfor report {runner.key}")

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
                    self._evaluate(runner), f"watchfor evaluate {runner.key}"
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
            # 0.7.3 review: the home first (it forgets a missed deadline), so
            # the card's push never carries the miss beside "happened".
            self.home.occurrence(runner)
            self._notify()

        return on_occurrence

    async def _tick(self, now: datetime) -> None:
        # Every watch first, then Repairs (a move is one issue, never a flash
        # of per-watch ones).
        self.gone.batching = True
        try:
            for runner in self._in_order():
                evaluator = runner.evaluator
                if evaluator is None or not evaluator.sends_keepalive:
                    continue
                await self._evaluate(runner)
        finally:
            self.gone.batching = False
        if not self._stopping:
            self.gone.sync_round()
            self.home.tick()

    async def _evaluate(self, runner: Runner) -> None:
        """Judge one watch; the home's report carries its verdict."""
        evaluator = runner.evaluator
        if evaluator is None or self._stopping or self._held:
            return
        now = dt_util.utcnow()
        if isinstance(evaluator, DeviceHealthEvaluator):
            # Batteries of leak, smoke and door sensors: their own limit.
            evaluator.safety_devices = self.home.safety_devices()
        result = evaluator.evaluate(now)
        if evaluator.released:
            # 0.7.1: what it reads is back: the start holds it no more.
            self.released.add(runner.key)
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
            runner.result is not None
            and (runner.result.note, runner.result.grace) != (result.note, result.grace)
        )
        was_ok = runner.shown_ok
        runner.result = result
        if result.ok is not None:
            runner.held_ok = result.ok
        if was_ok is False and runner.shown_ok is True:
            # 0.7: WatchFor closes its incident on the report: catch up soon.
            self.catch_up.watch_ok()
        elif was_ok is True and runner.shown_ok is False:
            # 0.7.2 QA: and opens one (Open incidents said "None" for up to a
            # poll while the watch's dialog already listed it). Not from
            # "unknown" (a start): what was open is read on the first poll.
            self.catch_up.watch_failing()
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
        if not self.home.covers(runner.key):
            # Beyond the home's 64 checks: never sent (the card says so).
            return
        if isinstance(evaluator, CustomEvaluator):
            self.gone.home_result(runner, evaluator, result)
        # One report for the whole home: the channel sends it.
        self.home.observe(runner)

    async def _refresh_watchfor(self) -> None:
        """Read WatchFor again (its incidents), if the entry still runs."""
        runtime = getattr(self.entry, "runtime_data", None)
        coordinator = getattr(runtime, "coordinator", None)
        if coordinator is not None and not self._stopping:
            await coordinator.async_request_refresh()

    def enabled_specs(self) -> dict[str, WatchSpec | None]:
        """Enabled watches by key (None for built-in ones)."""
        return self._enabled_keys()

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

    @callback
    def _release(self, field: str, ended: list[str]) -> None:
        """Snoozes that ended by themselves (0.7.2: calmed down, runs again)."""
        options = dict(self.entry.options)
        left = [x for x in options.get(field) or [] if x not in ended]
        if left:
            options[field] = left
        else:
            options.pop(field, None)
        if options != dict(self.entry.options):
            self.update_options_quietly(options)

    # ---------------------------------------------------------------- restarts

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
        """What a planned restart's window covers: the home, the outside checks.

        A connection that may change only its home (``homes:own``) covers
        the home's own monitor alone: WatchFor refuses any other.
        """
        monitor_ids = (
            [self.home.monitor_id] if self.home.active and self.home.monitor_id else []
        )
        if self.home_only:
            return monitor_ids
        return monitor_ids + list(self.entry.data.get(CONF_OUTSIDE_MONITORS) or [])

    async def _on_stop(self, _: Event[Any]) -> None:
        """Open a short maintenance window so a restart does not alert."""
        self._stopping = True
        monitor_ids = self._own_monitors()
        if not self.can_write or not monitor_ids:
            return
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
    def _schedule_restart_cleanup(self, _: datetime | None = None) -> None:
        """Once per start: the first of the 90 s timer and an alive ping."""
        if self._restart_cleanup_done:
            return
        self._restart_cleanup_done = True
        self._background(
            self._cleanup_restart_windows(), "watchfor restart window cleanup"
        )

    async def _cleanup_restart_windows(self) -> None:
        """Remove our restart window once pings flow again.

        Only a window of our name over this install's monitors alone (a
        window that also covers someone's router is theirs too): the home's
        monitor and its from-outside checks. Never while stopping: the
        window opened just now is the one that must stay.
        """
        ours = set(self._own_monitors())
        if not self.can_write or self._stopping or not ours:
            return
        names = self._restart_window_names()
        try:
            # Active, and upcoming: WatchFor shows a window that has just
            # begun as upcoming for up to a minute.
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
                # 0.7.1: every battery device, for the Batteries view (local:
                # the card only, never WatchFor's report).
                "batteries": runner.evaluator.battery_rows(),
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
        """When Home Assistant last told WatchFor and how WatchFor waits.

        The home's alive ping for "Home Assistant online"; the home's report
        (every 10 minutes and on change) for the other watches. Nothing
        while there is no home to report to.
        """
        if not self.home.active:
            return {"last_ping_at": None, "ping_every_s": None, "alert_after_s": None}
        if runner.key == PRESET_ALIVE:
            home_pinger = async_get_home_pinger(self.hass, self.entry.entry_id)
            silence = int(self.home.data.get("silence_seconds") or 0)
            return {
                "last_ping_at": home_pinger.last_ping.isoformat()
                if home_pinger and home_pinger.last_ping
                else None,
                "ping_every_s": home_pinger.period if home_pinger else None,
                "alert_after_s": silence or None,
            }
        last = self.home.last_report_at
        keepalive = runner.evaluator is None or runner.evaluator.sends_keepalive
        return {
            "last_ping_at": last.isoformat() if last else None,
            "ping_every_s": REFRESH_SECONDS if keepalive else None,
            "alert_after_s": None,
        }

    def _severity(self, runner: Runner) -> str:
        """How WatchFor alerts on the watch (QA 0.7.1: never the stored "How urgent").

        As set in WatchFor, last read by the coordinator (its group's
        default until then, or when WatchFor can't be read).
        """
        return watchfor_severity(
            self.hass,
            runner.key,
            _spec_of(runner),
            self._home_alerting(),
            _failing(runner),
        )

    def _home_alerting(self) -> HomeAlerting | None:
        """What WatchFor alerts with, as the coordinator last read it."""
        coordinator = getattr(
            getattr(self.entry, "runtime_data", None), "coordinator", None
        )
        return getattr(coordinator, "home_alerting", None)

    def watches_payload(self) -> list[dict[str, Any]]:
        """The ``watches`` list of the card payload."""
        result: list[dict[str, Any]] = []
        # The names its checks have in WatchFor (and so its rules), to pick a
        # watch's incidents from the home monitor's (0.6.5).
        names = self.home.check_names() if self.home.active else {}
        keys = self.home.check_keys() if self.home.active else {}
        # 0.7: how many watches check each sensor (Ignore is for all of them).
        uses = sensor_uses(self.runners.values())
        now = dt_util.utcnow()
        for runner in self.runners.values():
            reason = runner.result.reason if runner.result else None
            if runner.result is not None and runner.result.note:
                # Can't report right now: told on the card only.
                reason = ". ".join(filter(None, (reason, runner.result.note)))
            held = (
                self.home.held_until(runner.key, now)
                if runner.result is not None and runner.result.ok is True
                else None
            )
            result.append(
                {
                    "id": runner.key,
                    "name": runner.name,
                    "kind": runner.kind,
                    "state": self._card_state(runner),
                    "reason": reason or None,
                    **({"check_names": names.get(runner.key)} if names else {}),
                    # 0.7 QA: its checks' keys (an incident's rule names its
                    # check by key: matched in any language).
                    **({"check_keys": keys.get(runner.key)} if names else {}),
                    # How WatchFor alerts on it: the card colours a failing
                    # watch red (critical) or amber (warning) from this.
                    "severity": self._severity(runner),
                    # 0.7.1: every check of it turned off in WatchFor (the card
                    # says so where it shows a problem).
                    **(
                        {"alerts_off": True}
                        if watchfor_alerts_off(
                            self.hass,
                            runner.key,
                            _spec_of(runner),
                            self._home_alerting(),
                            _failing(runner),
                        )
                        else {}
                    ),
                    # Named in the watch, gone from Home Assistant (0.4.3+).
                    "missing": list(runner.evaluator.missing)
                    if isinstance(runner.evaluator, CustomEvaluator)
                    else [],
                    "icon": ICON_HINTS_MDI.get(runner.icon, ICON_HINTS_MDI["custom"]),
                    "icon_hint": runner.icon,
                    "problems": runner.result.problems if runner.result else 0,
                    "items": card_items(runner.result.items) if runner.result else [],
                    # Undecided (0.6.5): why, and until when if known, so the
                    # card never shows a bare "Unknown".
                    **self._pending_facts(runner),
                    # 0.7 QA: held by the start (WatchFor hears "starting"):
                    # the card says the same, never "OK".
                    **(
                        {
                            "state": "unknown",
                            "pending": PENDING_STARTING,
                            "pending_until": held.isoformat(),
                        }
                        if held is not None
                        else {}
                    ),
                    # 0.7.1: held after a restart: how many of what it reads
                    # are back ("9 of 12 devices back"), the time the latest.
                    **self._back_facts(runner, held=held is not None),
                    # 0.7.2: what a Zigbee coordinator that can't speak hides
                    # (the card: "…: 5 devices not checked").
                    **self._zigbee_facts(runner),
                    **self._ping_facts(runner),
                    **self._scope_facts(runner),
                    **self._backup_facts(runner),
                    **self.gone.facts(runner),
                    # 0.7: every sensor it checks can't report (and since
                    # when); whether it is a Safety watch.
                    **cant_check_facts(self.hass, runner, uses=uses),
                }
            )
            if missed := self._missed_facts(runner):
                # 0.7.3 review: a "must happen by" watch WatchFor was told
                # missed its time fails on the card too (never "Checked by
                # WatchFor" beside its open incident), with its missed row.
                payload = result[-1]
                for key in ("pending", "pending_until", "pending_sensors"):
                    payload.pop(key, None)
                payload.update(missed)
        return result

    def _missed_facts(self, runner: Runner) -> dict[str, Any]:
        """A schedule watch's missed time as the home reported it, else nothing."""
        spec = _spec_of(runner)
        if spec is None or not spec.is_schedule or not self.home.active:
            return {}
        if (missed := self.home.missed_at(runner.key)) is None:
            return {}
        local = dt_util.as_local(missed)
        return {
            "state": "failing",
            "reason": describe.text(
                describe.language(self.hass),
                "schedule_missed",
                time=f"{local.hour:02d}:{local.minute:02d}",
            ),
            "problems": 1,
            "items": card_items(
                [ReportItem(ok=False, name=spec.name, kind=KIND_EVENT, since=missed)]
            ),
        }

    @staticmethod
    def _card_state(runner: Runner) -> str:
        """The watch's state for the card: "can't check" is never "failing".

        0.7.1 QA: bad but counting towards an alert (a grace) is never "OK"
        on the card either: grey, "Checking … — offline, waiting 2 min".
        """
        result = runner.result
        if result is not None and (
            result.cant_only or (result.ok is True and result.grace is not None)
        ):
            return "unknown"
        return runner.state

    @classmethod
    def _pending_facts(cls, runner: Runner) -> dict[str, Any]:
        """Why a watch shows no verdict, and until when (if known)."""
        if cls._card_state(runner) != "unknown":
            return {}
        result = runner.result
        if result is None:
            return {"pending": PENDING_FIRST_CHECK}
        if (grace := result.grace) is not None and result.ok is not False:
            # 0.7.1 QA: what it waits on, how it reads, when it alerts. 0.7.2
            # review (round 4): also undecided (Device health with all it
            # checks behind a coordinator only it reports).
            until = grace.until.isoformat()
            return {
                "pending": PENDING_GRACE,
                "pending_until": until,
                "grace_until": until,
                "grace_name": grace.name,
                "grace_what": grace.what or None,
                # 0.7.4: an app stopped (its own words on the card).
                **(
                    {"grace_kind": grace.kind, "grace_count": grace.count}
                    if grace.kind
                    else {}
                ),
            }
        evaluator = runner.evaluator
        return {
            "pending": result.pending or PENDING_FIRST_CHECK,
            "pending_until": result.until.isoformat() if result.until else None,
            # 0.7.1 QA: which sensors aren't in Home Assistant yet, so the card
            # says it in the user's language (the reason is Home Assistant's).
            **(
                {"pending_sensors": [evaluator.name_of(e) for e in evaluator.pending]}
                if result.pending == PENDING_NOT_SEEN
                and isinstance(evaluator, CustomEvaluator)
                and evaluator.pending
                else {}
            ),
        }

    @staticmethod
    def _zigbee_facts(runner: Runner) -> dict[str, Any]:
        """What a Zigbee coordinator away past its grace hides from a watch (0.7.2).

        Per coordinator: its name and how many devices or sensors, and how
        many it watches in all, so the card says it in its own language.
        """
        evaluator = runner.evaluator
        if evaluator is None or not evaluator.zigbee_held:
            return {}
        return {
            "zigbee_held": [
                {"name": name, "count": count, "unit": evaluator.zigbee_unit}
                for name, count in evaluator.zigbee_held
            ],
            # 0.7.2 QA: of how many in all (held ones too).
            "zigbee_total": evaluator.zigbee_total,
            # 0.7.2 QA final: OK on the rest, what it checked without the
            # held part (the card's status says that, once).
            **(
                {"reason_checked": evaluator.zigbee_checked}
                if evaluator.zigbee_checked is not None
                and runner.result is not None
                and runner.result.ok is True
                and runner.result.grace is None
                else {}
            ),
        }

    @staticmethod
    def _back_facts(runner: Runner, *, held: bool) -> dict[str, Any]:
        """A watch held after a restart: what it waits for, and how much is back."""
        evaluator = runner.evaluator
        result = runner.result
        if evaluator is None or evaluator.back is None or not evaluator.back_unit:
            return {}
        if not held and (
            result is None
            or result.ok is not None
            or result.pending != PENDING_STARTING
        ):
            return {}
        back, total = evaluator.back
        return {"back": back, "total": total, "back_unit": evaluator.back_unit}

    def _backup_facts(self, runner: Runner) -> dict[str, Any]:
        """Backups: when the last successful backup was ("Recently" on the card)."""
        evaluator = runner.evaluator
        if runner.key != PRESET_BACKUPS or not isinstance(evaluator, BackupEvaluator):
            return {}
        since = evaluator.last_success
        return {"last_success_at": since.isoformat() if since else None}


async def async_delete_monitors(
    client: WatchForClient, monitor_ids: Iterable[str], *, pause_only: bool
) -> None:
    """Delete (or pause) monitors this entry created (its outside checks)."""
    for monitor_id in monitor_ids:
        try:
            if pause_only:
                await client.pause_monitor(str(monitor_id))
            else:
                await client.delete_monitor(str(monitor_id))
        except WatchForError as err:
            LOGGER.debug("Could not remove monitor %s: %s", monitor_id, err)
