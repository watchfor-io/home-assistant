"""Watch evaluators: decide inside Home Assistant whether a watch is OK.

Each evaluator subscribes only to what it needs (exact entities through
``async_track_state_change_event`` or the target helper, a few registry
events, or a timer) and keeps only bounded per-entity bookkeeping. The
heartbeat manager calls :meth:`Evaluator.evaluate` and turns the result
into WatchFor pings.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Mapping
import contextlib
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
import math
import re
from typing import Any, Final, TypeGuard, override

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigEntry,
    ConfigEntryState,
)
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    EVENT_HOMEASSISTANT_STARTED,
    EVENT_STATE_CHANGED,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    CoreState,
    Event,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.hassio import is_hassio
from homeassistant.helpers.storage import Store
from homeassistant.helpers.target import (
    TargetStateChangedData,
    async_track_target_selector_state_change_event,
)
from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration
from homeassistant.util import dt as dt_util

from . import describe
from .const import (
    CONF_BACKUP_MAX_AGE_HOURS,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_CRITICAL_SAFETY,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_BATTERY_THRESHOLD,
    CONF_COORDINATORS_EXCLUDED,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    CONF_EXCLUDE_CONFIG_ENTRIES,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_IGNORE_MEDIA,
    CONF_IGNORE_ORPHANED,
    CONF_INCLUDE_UNKNOWN,
    CONF_INTEGRATION_GRACE_MINUTES,
    CONF_MEDIA_COUNTED,
    CONF_RESTART_GRACE_MINUTES,
    CONF_SNOOZED_BATTERIES,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_ENTRIES,
    CONF_UNAVAILABLE_MINUTES,
    CONF_UPDATE_DAYS,
    COORDINATOR_GRACE,
    DEFAULT_BACKUP_MAX_AGE_HOURS,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_CRITICAL_SAFETY,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_IGNORE_MEDIA,
    DEFAULT_INTEGRATION_GRACE_MINUTES,
    DEFAULT_RESTART_GRACE_MINUTES,
    DEFAULT_UNAVAILABLE_MINUTES,
    DEFAULT_UPDATE_DAYS,
    DOMAIN,
    GONE_NOTICE,
    GONE_NOTIFY,
    GONE_WARNING,
    REPAIRS_URL,
    SNOOZE_UNTIL_LOADED,
)
from .home_report import (
    LEVEL_CRITICAL,
    LEVEL_OK,
    BatteryThresholds,
    battery_level,
    battery_pct,
    binary_battery_level,
)
from .matter import (
    GROUP_MIN,
    GROUP_THREAD,
    MATTER_DOMAIN,
    SERVER_APPS,
    MatterGroup,
    count_nodes,
    device_label,
    matter_group,
    matter_networks,
    network_of,
    root_device,
)
from .report import (
    KIND_ATTRIBUTE,
    KIND_BACKUP,
    KIND_BATTERY,
    KIND_COORDINATOR,
    KIND_DEVICE,
    KIND_INTEGRATION,
    KIND_REMOVED,
    KIND_REPAIR,
    KIND_RESTARTS,
    KIND_STALE,
    KIND_STATE,
    KIND_THRESHOLD,
    KIND_UPDATE,
    ReportItem,
    entity_item,
    private_item,
)
from .sensors import (
    DISABLED,
    GONE,
    GONE_GRACE,
    PRESENT,
    UNAVAILABLE as STATUS_UNAVAILABLE,
    UNAVAILABLE_GRACE,
    display_name,
    off_with_integration,
    safety_kind,
    sensor_status,
    why_cant_report,
)
from .zigbee import (
    KIND_Z2M,
    KIND_ZHA,
    NO_ENTITY,
    OFFLINE,
    ONLINE,
    REPAIR,
    STARTING,
    ZHA_DOMAIN,
    ZHA_RAN,
    ZigbeeCoordinator,
    async_find_coordinators,
    coordinator_status,
    note_zha_down,
    zha_ran,
    zha_still_down,
)

# Domains whose entities represent physical devices for "device health".
DEVICE_DOMAINS: Final = frozenset(
    {
        "alarm_control_panel",
        "binary_sensor",
        "camera",
        "climate",
        "cover",
        "fan",
        "humidifier",
        "lawn_mower",
        "light",
        "lock",
        "media_player",
        "sensor",
        "siren",
        "switch",
        "vacuum",
        "valve",
        "water_heater",
    }
)
# Integrations whose entities are not physical devices.
SKIP_PLATFORMS: Final = frozenset(
    {DOMAIN, "backup", "sun", "template", "group", "derivative", "utility_meter"}
)

# What a watch remembers across restarts (Home Assistant's storage).
MEMORY_VERSION: Final = 1
MEMORY_SAVE_DELAY: Final = 60
MEMORY_WATCHES: Final = ("device_health", "system_health", "zigbee")
# A battery's last known level stands in for a sensor that hasn't reported
# since the restart, for this long.
BATTERY_MEMORY_MAX: Final = timedelta(days=7)
BATTERY_MEMORY_REFRESH: Final = timedelta(hours=12)
# 0.7.1 review: a last verdict held while a Zigbee coordinator can't speak for
# its devices lasts this long at most (as a battery's last known level); then
# they are "not checked". 0.7.4: a fine battery's; a low one (as an offline
# device, 0.7.2 review) stays low for as long as it's away.
HELD_MAX: Final = BATTERY_MEMORY_MAX
# An integration that fails to start counts as down (its devices can't
# report) only if it ran within this long: an entry left behind after a
# move (ZHA → Zigbee2MQTT) retries forever and is a leftover, not news.
INTEGRATION_LOADED_MEMORY: Final = timedelta(days=7)
INTEGRATION_LOADED_REFRESH: Final = timedelta(hours=1)
# A stamp this far ahead (a clock set wrong once) is no proof of a recent run.
INTEGRATION_LOADED_AHEAD_MAX: Final = timedelta(days=1)
# 0.7.2 QA final: what Device health keeps of what was down, offline or failing
# (through a restart or a reload), forgotten once it is turned off.
DOWN_RECORDS: Final = ("down_since", "zha_down", "failing", "offline", "held")
# The "last seen running" stamp is kept this long (0.6.5): a leftover says
# since when it has been offline ("Still offline after 12 days").
INTEGRATION_LOADED_KEEP: Final = timedelta(days=90)
# A leftover's devices the card gets ("Open device").
MAX_LONG_OFFLINE_DEVICES: Final = 20


def zha_still_down_in(hass: HomeAssistant, raw: object) -> dict[str, Any]:
    """The ZHA coordinators of a saved "down" record still down now (0.7.2 review, round 7).

    A watch turned off, or on again, forgets what it kept as down but these:
    after a restart nothing else remembers that such a ZHA ran.
    """
    return {
        key: at
        for key, at in (raw.items() if isinstance(raw, dict) else ())
        if isinstance(key, str) and zha_still_down(hass, key)
    }


def _recent_run(at: datetime | None, now: datetime) -> bool:
    """A "last seen running" stamp that counts: within the week, not ahead."""
    return (
        at is not None
        and -INTEGRATION_LOADED_AHEAD_MAX <= now - at <= INTEGRATION_LOADED_MEMORY
    )


def _kept_run(at: datetime | None, now: datetime) -> bool:
    """A "last seen running" stamp worth keeping (90 days, not ahead)."""
    return (
        at is not None
        and -INTEGRATION_LOADED_AHEAD_MAX <= now - at <= INTEGRATION_LOADED_KEEP
    )


def memory_key(entry_id: str, watch: str) -> str:
    """Storage key of a watch's memory."""
    return f"{DOMAIN}.{entry_id}.{watch}"


class Memory:
    """A few facts a watch keeps across restarts."""

    def __init__(self, hass: HomeAssistant, key: str | None) -> None:
        """Without a key it lives in memory only."""
        self._store: Store[dict[str, Any]] | None = (
            Store(hass, MEMORY_VERSION, key) if key else None
        )
        self.data: dict[str, Any] = {}

    async def async_load(self) -> None:
        """Read what was saved (a damaged file reads as nothing)."""
        if self._store is not None:
            data = await self._store.async_load()
            self.data = data if isinstance(data, dict) else {}

    @callback
    def save(self) -> None:
        """Save a little later (changes are batched)."""
        if self._store is not None:
            self._store.async_delay_save(lambda: self.data, MEMORY_SAVE_DELAY)


# 0.7.2 QA final: entry id → the watches its last setup ran, in this Home
# Assistant run: one not among them is turned on just now (``fresh``).
DATA_WATCHES_RAN: Final = f"{DOMAIN}_watches_ran"


@callback
def fresh_watches(hass: HomeAssistant, entry_id: str, keys: Iterable[str]) -> set[str]:
    """The watches turned on since the entry's last setup in this run.

    None at the first setup after Home Assistant started: what each kept is
    from before the restart and goes on (it was on then, as it is now).
    """
    ran: dict[str, set[str]] = hass.data.setdefault(DATA_WATCHES_RAN, {})
    now = set(keys)
    before = ran.get(entry_id)
    ran[entry_id] = now
    return set() if before is None else now - before


async def async_remove_memory(hass: HomeAssistant, entry_id: str) -> None:
    """Delete what an entry's watches remembered (entry removed)."""
    hass.data.get(DATA_WATCHES_RAN, {}).pop(entry_id, None)
    for watch in MEMORY_WATCHES:
        await Store[dict[str, Any]](
            hass, MEMORY_VERSION, memory_key(entry_id, watch)
        ).async_remove()


# "Ignore until it's back online": back for this long clears it.
SNOOZE_BACK_FOR: Final = timedelta(minutes=5)
# "Ignore until the battery is replaced": a level this far above the
# threshold clears it (a battery hovering around it doesn't).
BATTERY_REARM_MARGIN: Final = 10
BINARY_REPLACED_FOR: Final = timedelta(hours=2)

# Devices people switch off (TVs, speakers, consoles): a device whose watched
# entities are a media player or remote plus a few controls, and whose model,
# maker, name or integration says what it is.
MEDIA_CORE_DOMAINS: Final = frozenset({"media_player", "remote"})
MEDIA_EXTRA_DOMAINS: Final = frozenset(
    {"button", "switch", "select", "number", "sensor", "binary_sensor", "update"}
)
MEDIA_KINDS: Final = (
    (
        "console",
        re.compile(r"\b(playstation|xbox|nintendo|switch console|console)\b"),
        frozenset({"ps4", "playstation_network", "xbox"}),
    ),
    (
        "tv",
        re.compile(
            r"\b(tv|television|bravia|webos|tizen|android ?tv|google ?tv|"
            r"apple ?tv|fire ?tv|roku|chromecast|shield)\b"
        ),
        frozenset(
            {
                "samsungtv",
                "webostv",
                "braviatv",
                "androidtv",
                "androidtv_remote",
                "philips_js",
                "panasonic_viera",
                "vizio",
                "roku",
                "apple_tv",
                "firetv",
            }
        ),
    ),
    (
        "speaker",
        re.compile(
            r"\b(speaker|soundbar|sound ?bar|homepod|nest (audio|mini)|"
            r"google home|echo|receiver|avr|amplifier|sonos)\b"
        ),
        frozenset(
            {
                "sonos",
                "heos",
                "bluesound",
                "yamaha_musiccast",
                "denonavr",
                "onkyo",
                "songpal",
                "soundtouch",
                "linkplay",
                "squeezebox",
                # Internet radios (Philips, Roberts, Hama…): switched off too.
                "frontier_silicon",
            }
        ),
    ),
)


# Integrations of TVs, speakers and consoles (a remote of theirs is the device).
MEDIA_PLATFORMS: Final = frozenset(
    {"cast", "dlna_dmr", "kodi", "plex", "jellyfin", "emby"}.union(
        *(platforms for _, _, platforms in MEDIA_KINDS)
    )
)


def _level(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


def media_hint(
    device: dr.AnyDeviceEntry | None, entity_ids: Iterable[str], platform: str
) -> str | None:
    """'tv', 'speaker' or 'console' for a device people switch off, else None."""
    domains = {entity_id.split(".", 1)[0] for entity_id in entity_ids}
    if not domains & MEDIA_CORE_DOMAINS or not domains <= (
        MEDIA_CORE_DOMAINS | MEDIA_EXTRA_DOMAINS
    ):
        return None
    # A remote alone is often an IR blaster ("TV remote" on a Broadlink):
    # only a media integration's remote counts.
    if "media_player" not in domains and platform not in MEDIA_PLATFORMS:
        return None
    parts: list[str | None] = []
    if device is not None:
        parts += [device.name, device.name_by_user]
        if isinstance(device, dr.DeviceEntry):
            parts += [device.model, device.manufacturer]
    words = " ".join(str(part).lower() for part in parts if part)
    for kind, pattern, platforms in MEDIA_KINDS:
        if platform in platforms or pattern.search(words):
            return kind
    return None


CONDITION_BELOW: Final = "below"
CONDITION_ABOVE: Final = "above"
CONDITION_STATE_IS: Final = "state_is"
CONDITION_STATE_NOT: Final = "state_not"
CONDITION_UNAVAILABLE: Final = "unavailable"
CONDITION_STALE: Final = "stale"
CONDITION_ATTRIBUTE_IS: Final = "attribute_is"
CONDITION_HAPPENS_BY: Final = "happens_by"
CONDITIONS: Final = (
    CONDITION_BELOW,
    CONDITION_ABOVE,
    CONDITION_STATE_IS,
    CONDITION_STATE_NOT,
    CONDITION_UNAVAILABLE,
    CONDITION_STALE,
    CONDITION_ATTRIBUTE_IS,
    CONDITION_HAPPENS_BY,
)
TRIGGER_STATE: Final = "state"
TRIGGER_AUTOMATION: Final = "automation"
TRIGGER_EVENT: Final = "event"


@dataclass(frozen=True, slots=True)
class Grace:
    """0.7.1 QA: bad, but not yet alerting by design (the Zigbee bridge's 2 min, a watch's "for N minutes").

    For the card only: it reads "Checking Zigbee2MQTT Bridge — offline,
    waiting 2 min" (grey), never "OK". WatchFor is still told OK.
    """

    # What it waits on ("Zigbee2MQTT Bridge", "Hall door +1 more") and how it
    # reads now ("offline", "open"; "" when private or not the same for all).
    name: str
    what: str
    # When it alerts if it still reads so (the earliest).
    until: datetime
    # 0.7.4: an app that should start at boot and is stopped, inside its 20
    # minutes ("app_not_started": not seen running since Home Assistant
    # started; "app_stopped"), and how many: the card says it in its own
    # words ("… hasn't started yet (it should start at boot)").
    kind: str = ""
    count: int = 0


@dataclass(frozen=True, slots=True)
class WatchResult:
    """Outcome of one evaluation.

    ``items`` feed the structured report; they don't count as a change of
    the result (a battery dropping 1 % is not news for the card).
    """

    ok: bool | None
    reason: str
    problems: int = 0
    items: tuple[ReportItem, ...] = field(default=(), compare=False)
    # Sensors gone from Home Assistant (0.5.0): "all" or "some" of what the
    # watch names; a failure that is only that has the severity asked for.
    gone: str = ""
    gone_only: bool = False
    severity: str | None = None
    # Nothing to tell WatchFor (all gone with "notification only", or all
    # turned off): no report at all, not even the last one again.
    silent: bool = False
    # Waiting for a sensor: quiet, its monitor paused in WatchFor.
    waiting: bool = False
    # 0.7 QA: failing only because every sensor it checks can't report (past
    # the grace): WatchFor's "sensors gone" rule, never the watch's alarm;
    # the card shows "can't check".
    cant_only: bool = False
    # For the card only (never in WatchFor's summary, never a change worth a
    # report): sensors that can't report right now, not for long yet.
    note: str = field(default="", compare=False)
    # Undecided only for a moment (a sensor can't report right now): the
    # watch keeps showing what WatchFor was told last.
    hold: bool = False
    # Why it is undecided (0.6.5: never a bare "Unknown"), one of PENDING_*,
    # and when that ends if known. For the card; the reason says it in words.
    pending: str = field(default="", compare=False)
    until: datetime | None = field(default=None, compare=False)
    # 0.7.1 QA: OK to WatchFor, but counting towards an alert (card only).
    grace: Grace | None = field(default=None, compare=False)


# Why a watch is undecided (0.6.5).
PENDING_STARTING: Final = "starting"
PENDING_FIRST_CHECK: Final = "first_check"
PENDING_WAITING_SENSOR: Final = "waiting_for_sensor"
PENDING_NOT_SEEN: Final = "not_seen_yet"
PENDING_UNAVAILABLE: Final = "sensors_unavailable"
PENDING_NOTHING: Final = "nothing_to_check"
PENDING_SCHEDULE: Final = "schedule"
PENDING_ZIGBEE: Final = "zigbee_waiting"
PENDING_GONE: Final = "sensors_gone"
# 0.7, the card only (never in a report): "Home Assistant online" without a
# home in WatchFor, so nothing watches it from outside.
PENDING_NO_HOME: Final = "no_home"
# 0.7 QA: the same while the home waits for a slot (WatchFor quiet).
PENDING_WAITING_SLOT: Final = "waiting_for_slot"
# 0.7.1 QA, the card only: a sensor seen before is out of Home Assistant now
# (deleted, being re-added), not long enough yet to count as gone: "Not in
# Home Assistant right now", never "not seen yet". The report says
# "sensors_gone" (its sensors left Home Assistant, not yet judged a problem).
PENDING_NOT_IN_HA: Final = "not_in_ha"
# 0.7.1 QA, the card only: OK to WatchFor, but bad and counting towards an
# alert (WatchResult.grace): grey "Checking … — offline, waiting 2 min".
PENDING_GRACE: Final = "grace"
# 0.7.1 QA batch 10, the card only: what Device health judges is all behind a
# Zigbee coordinator away for longer than its grace: grey "Not checked", never
# "Checking" (that is ``zigbee_waiting``: its grace, or the start). WatchFor is
# told "zigbee_waiting" (README §2.7 has no other code for it).
PENDING_ZIGBEE_AWAY: Final = "zigbee_away"
# 0.7.2 QA, the card only: the Zigbee coordinator watch leaves out every
# coordinator there is (the user's choice): nothing watched, "No coordinator
# selected", never "No Zigbee coordinator found" nor a failing incident
# (WatchFor is told OK, as a watch with nothing left to check).
PENDING_NONE_SELECTED: Final = "none_selected"
# 0.7.3, the card only: the Zigbee coordinator watch covers only a ZHA that
# hasn't run since Home Assistant started, past the start's hold: grey "Not
# running", never an endless "Checking". Not an outage (a ZHA entry left over
# after moving the radio to Zigbee2MQTT reads the same): WatchFor is told
# "zigbee_waiting", unknown, as before.
PENDING_ZHA_NOT_RUN: Final = "zha_not_run"
# 0.7.1 QA: a battery online whose level isn't a number ("nan"): the
# Batteries view's own status ("No reading"), never "Offline".
BATTERY_NO_READING: Final = "no_reading"
PENDING_REASONS: Final = (
    PENDING_WAITING_SLOT,
    PENDING_STARTING,
    PENDING_FIRST_CHECK,
    PENDING_WAITING_SENSOR,
    PENDING_NOT_SEEN,
    PENDING_UNAVAILABLE,
    PENDING_NOTHING,
    PENDING_SCHEDULE,
    PENDING_ZIGBEE,
    PENDING_GONE,
)

# 0.7.1: after a restart a watch's hold ends once everything it reads that
# reported before is back, never within this long of the start (a slow first
# poll isn't read as back); the restart grace is its longest.
START_HOLD_MIN: Final = timedelta(minutes=1)
# What a start hold waits for, as the card counts it ("9 of 12 devices back").
BACK_DEVICES: Final = "devices"
BACK_SENSORS: Final = "sensors"


# 0.7.3: battery entities that aren't the device's own battery, by integration
# and Home Assistant's translation key: a Matter car charger's "State of
# charge" is the car's (device class battery in Home Assistant), never a low
# battery at 15 %.
NOT_DEVICE_BATTERIES: Final = frozenset({("matter", "evse_soc")})


def battery_entity(entry: er.RegistryEntry) -> bool:
    """A device's own battery: a sensor or binary sensor of device class battery."""
    return (
        entry.domain in ("sensor", "binary_sensor")
        and (entry.device_class or entry.original_device_class) == "battery"
        and (entry.platform, entry.translation_key) not in NOT_DEVICE_BATTERIES
    )


def real_state(state: State | None) -> bool:
    """A real reading: not missing, unavailable, unknown or restored (0.7.1)."""
    return (
        state is not None
        and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
        and not state.attributes.get("restored")
    )


class Evaluator(ABC):
    """Base class: one watch evaluated inside Home Assistant."""

    kind: str = "preset"
    sends_keepalive: bool = True
    tick_interval: timedelta | None = timedelta(seconds=60)
    # 0.7.1: what its start hold waits for, as the card counts it ("devices",
    # "sensors"; "": not counted on the card).
    back_unit: str = ""
    # 0.7.2: what it counts as hidden behind a Zigbee coordinator.
    zigbee_unit: str = ""

    def __init__(self, hass: HomeAssistant, key: str, name: str) -> None:
        """Store identity; subscriptions start in async_start."""
        self.hass = hass
        self.key = key
        self.name = name
        self._unsubs: list[CALLBACK_TYPE] = []
        self._on_change: Callable[[], None] | None = None
        self._on_occurrence: Callable[[str], None] | None = None
        self.memory = Memory(hass, None)
        # 0.7.1, after a restart: the start's hold ended early (everything it
        # reads that reported before the restart is back; kept through a
        # reload), and while the hold lasts how many of those are back, of
        # how many (None: not known).
        self.released = False
        self.back: tuple[int, int] | None = None
        # When Home Assistant had started (the manager sets it): only a
        # reading reported after it is "back" (None: not started yet).
        self.reported_after: datetime | None = None
        # 0.7.2: what a Zigbee coordinator that can't speak hides, past its
        # grace (the card's "last known state shown" line): (its name, how
        # many), counted in ``zigbee_unit`` ("devices", "sensors").
        self.zigbee_held: tuple[tuple[str, int], ...] = ()
        # 0.7.2 QA: how many it watches in all, held ones too (the card: "Not
        # checked: 6 of 7" on a watch otherwise OK).
        self.zigbee_total = 0
        # 0.7.2 QA final: OK on what it checks with some of it held, its
        # reason without the held part ("1 device online, no low batteries"):
        # the card's status says that part, once. None: not that case.
        self.zigbee_checked: str | None = None
        # 0.7.2 QA final: turned on just now, in a Home Assistant already
        # running (the manager sets it before the start): what its memory
        # says was down is from before it was off, never its first verdict.
        self.fresh = False

    def forget_down(self) -> set[str]:
        """Turned off (0.7.2 QA final): what it kept as down goes.

        But a ZHA still down (0.7.2 review, round 7): after a restart nothing
        else remembers that it ran. Returns the coordinators it had in the
        shared record of those down.
        """
        return set()

    def reported(self, state: State | None) -> bool:
        """A real reading reported since Home Assistant started (0.7.1).

        A value an integration restored at the start (RestoreEntity: a ZHA
        sleepy device, its last state from before) proves nothing until the
        device reports again: that one waits, up to the restart grace.
        """
        started = self.reported_after
        return (
            state is not None
            and started is not None
            and real_state(state)
            and state.last_reported > started
        )

    def inputs_back(self, now: datetime) -> tuple[int, int] | None:
        """After a restart: (back, of) what reported before it (0.7.1).

        None when that isn't known: the start's hold then lasts to its end.
        """
        return None

    def start_hold(self, now: datetime, booted: datetime, until: datetime) -> bool:
        """Within the start's hold (0.7.1): over once every input is back.

        Never within a minute of the start (a slow first poll isn't read as
        back), at the latest at ``until`` (the restart grace: what is still
        missing then counts as it is). Once over early, it stays over.
        """
        if self.released or now >= until:
            self.back = None
            return False
        back = self.inputs_back(now)
        if back is not None and back[0] >= back[1] and now - booted >= START_HOLD_MIN:
            self.released = True
            self.back = None
            return False
        self.back = back
        return True

    @property
    def lang(self) -> str:
        """The system language now (it can change while Home Assistant runs)."""
        return describe.language(self.hass)

    async def async_start(
        self,
        on_change: Callable[[], None],
        on_occurrence: Callable[[str], None] | None = None,
    ) -> None:
        """Subscribe to whatever can change the result."""
        self._on_change = on_change
        self._on_occurrence = on_occurrence
        await self.memory.async_load()
        self.memory.data = self._clean_memory(self.memory.data)
        await self._async_subscribe()

    def _clean_memory(self, data: dict[str, Any]) -> dict[str, Any]:
        """Keep only well-formed facts from the saved memory."""
        return data

    async def _async_subscribe(self) -> None:
        """Override to subscribe; default relies on the periodic tick only."""

    @callback
    def stop(self) -> None:
        """Remove every subscription."""
        while self._unsubs:
            self._unsubs.pop()()

    @callback
    def _changed(self, *_: Any) -> None:
        if self._on_change is not None:
            self._on_change()

    @abstractmethod
    def evaluate(self, now: datetime) -> WatchResult:
        """Return the current result (no I/O)."""


# --------------------------------------------------------------------- presets


class BackupEvaluator(Evaluator):
    """Backups: last automatic backup failed or is too old."""

    tick_interval = timedelta(minutes=15)

    def __init__(
        self, hass: HomeAssistant, key: str, name: str, options: Mapping[str, Any]
    ) -> None:
        """Read thresholds from the options."""
        super().__init__(hass, key, name)
        self.max_age = timedelta(
            hours=float(
                options.get(CONF_BACKUP_MAX_AGE_HOURS, DEFAULT_BACKUP_MAX_AGE_HOURS)
            )
        )
        self._event_entity: str | None = None
        self._last_success_entity: str | None = None
        self._next_entity: str | None = None
        # When the last backup succeeded, as last read (the card's "Recently").
        self.last_success: datetime | None = None

    def _find_entities(self) -> None:
        registry = er.async_get(self.hass)
        self._event_entity = registry.async_get_entity_id(
            "event", "backup", "automatic_backup_event"
        )
        self._last_success_entity = registry.async_get_entity_id(
            "sensor", "backup", "last_successful_automatic_backup"
        )
        self._next_entity = registry.async_get_entity_id(
            "sensor", "backup", "next_scheduled_automatic_backup"
        )

    @override
    async def _async_subscribe(self) -> None:
        self._find_entities()
        ids = [e for e in (self._event_entity, self._last_success_entity) if e]
        if ids:
            self._unsubs.append(
                async_track_state_change_event(self.hass, ids, self._changed)
            )

    @property
    def available(self) -> bool:
        """Return True when Home Assistant's backup entities exist."""
        if self._event_entity is None and self._last_success_entity is None:
            self._find_entities()
        return self._last_success_entity is not None

    @property
    def scheduled(self) -> bool:
        """Return True when automatic backups are scheduled or have run."""
        if not self.available:
            return False
        for entity_id in (self._next_entity, self._last_success_entity):
            state = self.hass.states.get(entity_id) if entity_id else None
            if state is not None and dt_util.parse_datetime(state.state) is not None:
                return True
        return False

    def _item(
        self, ok: bool, state: str, since: datetime | None = None
    ) -> tuple[ReportItem, ...]:
        return (
            ReportItem(
                kind=KIND_BACKUP,
                ok=ok,
                name=self.name,
                id=self._last_success_entity,
                state=state,
                since=since,
                icon="mdi:backup-restore",
                integration="backup",
            ),
        )

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        if not self.available:
            text = describe.text(self.lang, "backup_not_setup")
            return WatchResult(False, text, 1, self._item(False, "not_set_up"))
        last_success: datetime | None = None
        if self._last_success_entity and (
            state := self.hass.states.get(self._last_success_entity)
        ):
            last_success = dt_util.parse_datetime(state.state)
        self.last_success = last_success
        if self._event_entity and (state := self.hass.states.get(self._event_entity)):
            event_type = state.attributes.get("event_type")
            event_at = dt_util.parse_datetime(state.state)
            if (
                event_type == "failed"
                and event_at is not None
                and (last_success is None or event_at > last_success)
            ):
                # 0.7.2 QA: Home Assistant's reason in words ("upload to a
                # backup location failed"), never its code ("upload_failed",
                # which reached WatchFor's incidents); one it doesn't say in
                # words: "failed" alone.
                reason = state.attributes.get("failed_reason")
                if reason in describe.BACKUP_REASONS:
                    msg = describe.text(
                        self.lang,
                        "backup_failed",
                        reason=describe.text(self.lang, f"backup_reason_{reason}"),
                    )
                else:
                    msg = describe.text(self.lang, "backup_failed_noreason")
                # 0.7.2 QA: failed since it failed ("since 02:50"), never since
                # the last good backup.
                return WatchResult(False, msg, 1, self._item(False, "failed", event_at))
        if last_success is None:
            key = "backup_never" if self.scheduled else "backup_not_setup"
            code = "never" if self.scheduled else "not_set_up"
            return WatchResult(
                False, describe.text(self.lang, key), 1, self._item(False, code)
            )
        if now - last_success > self.max_age:
            return WatchResult(
                False,
                describe.text(
                    self.lang,
                    "backup_old",
                    time=describe.format_time(last_success, now),
                ),
                1,
                self._item(False, "too_old", last_success),
            )
        return WatchResult(
            True,
            describe.text(
                self.lang, "backup_ok", time=describe.format_time(last_success, now)
            ),
            0,
            self._item(True, "ok", last_success),
        )


# ------------------------------------------------------ failing integrations
# 0.6.5: who owns a config entry that fails, and the user's decisions.

# Can't reach its device (Device health's "Devices offline", with its delay
# and its Ignore): retrying, or not set up at all.
UNREACHABLE_STATES: Final = (ConfigEntryState.SETUP_RETRY, ConfigEntryState.NOT_LOADED)
# Failing to start, as System health counts it.
FAILING_STATES: Final = (
    ConfigEntryState.SETUP_ERROR,
    ConfigEntryState.SETUP_RETRY,
    ConfigEntryState.MIGRATION_ERROR,
)
ENTRY_UNREACHABLE: Final = "unreachable"
ENTRY_RETRYING: Final = "retrying"
ENTRY_REAUTH: Final = "reauth"
ENTRY_SETUP_ERROR: Final = "setup_error"
ENTRY_MIGRATION_ERROR: Final = "migration_error"


@dataclass(frozen=True, slots=True)
class EntryDecisions:
    """What the user decided that matters for a failing integration.

    Devices ignored for good, TVs, speakers and consoles the switch doesn't
    count (device health's settings), and integrations ignored for good or
    until they load again. ``snoozed_entries`` is the evaluator's own copy
    (it ends a snooze when the entry loads).
    """

    exclude_devices: frozenset[str] = frozenset()
    ignore_media: bool = DEFAULT_IGNORE_MEDIA
    media_counted: frozenset[str] = frozenset()
    excluded_entries: frozenset[str] = frozenset()

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> EntryDecisions:
        """From the entry's options."""
        return cls(
            exclude_devices=frozenset(options.get(CONF_EXCLUDE_DEVICES) or []),
            ignore_media=bool(options.get(CONF_IGNORE_MEDIA, DEFAULT_IGNORE_MEDIA)),
            media_counted=frozenset(options.get(CONF_MEDIA_COUNTED) or []),
            excluded_entries=frozenset(options.get(CONF_EXCLUDE_CONFIG_ENTRIES) or []),
        )


def entry_devices(hass: HomeAssistant, entry_id: str) -> list[dr.DeviceEntry]:
    """The devices a config entry backs (not those disabled)."""
    return [
        device
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry_id)
        if device.disabled_by is None
    ]


def _cloud(hass: HomeAssistant, domain: str) -> bool:
    """A cloud integration (its devices are fine when the service is down)."""
    try:
        iot_class = async_get_loaded_integration(hass, domain).iot_class
    except IntegrationNotLoaded:
        return False
    return bool(iot_class) and str(iot_class).startswith("cloud")


def device_backed(
    hass: HomeAssistant, entry: ConfigEntry, devices: list[dr.DeviceEntry]
) -> bool:
    """A device on the network behind it (not a service, not a cloud)."""
    return any(d.entry_type is None for d in devices) and not _cloud(hass, entry.domain)


def needs_reauth(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Home Assistant asks to sign in again."""
    return any(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


def media_device(hass: HomeAssistant, device: dr.DeviceEntry, platform: str) -> bool:
    """A TV, speaker or console (people switch those off)."""
    entities = [
        e.entity_id
        for e in er.async_entries_for_device(er.async_get(hass), device.id)
        if e.disabled_by is None
    ]
    return media_hint(device, entities, platform) is not None


def device_left_out(
    hass: HomeAssistant,
    device: dr.DeviceEntry,
    platform: str,
    decisions: EntryDecisions,
) -> bool:
    """Ignored for good, or a TV, speaker or console the switch doesn't count."""
    if device.id in decisions.exclude_devices:
        return True
    return (
        decisions.ignore_media
        and device.id not in decisions.media_counted
        and media_device(hass, device, platform)
    )


def entry_left_out(
    hass: HomeAssistant,
    entry: ConfigEntry,
    devices: list[dr.DeviceEntry],
    decisions: EntryDecisions,
) -> bool:
    """The user's decision: the integration ignored, or every device it backs.

    An entry without devices is the integration itself: only its own Ignore.
    """
    if entry.entry_id in decisions.excluded_entries:
        return True
    return bool(devices) and all(
        device_left_out(hass, device, entry.domain, decisions) for device in devices
    )


def entry_state_key(
    hass: HomeAssistant, entry: ConfigEntry, devices: list[dr.DeviceEntry]
) -> str:
    """Why it fails, in one word the card turns into plain words."""
    if needs_reauth(hass, entry):
        return ENTRY_REAUTH
    if entry.state is ConfigEntryState.MIGRATION_ERROR:
        return ENTRY_MIGRATION_ERROR
    if entry.state in UNREACHABLE_STATES:
        return (
            ENTRY_UNREACHABLE if device_backed(hass, entry, devices) else ENTRY_RETRYING
        )
    return ENTRY_SETUP_ERROR


def entry_display_name(hass: HomeAssistant, entry_id: str) -> str:
    """The card's name for an entry: "Philips TAM6805 (Frontier Silicon)".

    Local only (the title is the user's own name for it).
    """
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None:
        return entry_id
    name = integration_name(hass, entry.domain)
    title = (entry.title or "").strip()
    return f"{title} ({name})" if title and title != name else name


def rearm_entries(
    hass: HomeAssistant, snoozed: dict[str, str], now: datetime
) -> set[str]:
    """End the integrations' snoozes that are over (0.6.5).

    "Until it's back" ends when it loads again; "for 24 h" at its time; any
    snooze of an integration that was removed. Drops them from ``snoozed``
    and returns them: the next failure counts.
    """
    done: set[str] = set()
    for entry_id, until in list(snoozed.items()):
        entry = hass.config_entries.async_get_entry(entry_id)
        if until == SNOOZE_UNTIL_LOADED:
            over = entry is None or entry.state is ConfigEntryState.LOADED
        else:
            ends = dt_util.parse_datetime(until)
            over = entry is None or ends is None or now >= ends
        if over:
            del snoozed[entry_id]
            done.add(entry_id)
    return done


def entry_card_facts(
    entry: ConfigEntry, why: str, devices: list[dr.DeviceEntry]
) -> dict[str, Any]:
    """What the card shows about a failing integration (never in a report)."""
    return {
        "entry_id": entry.entry_id,
        "title": entry.title or None,
        "entry_state": why,
        "detail": entry.reason or None,
        "device_ids": tuple(d.id for d in devices),
    }


def config_entry_usable(hass: HomeAssistant, entry_id: str | None) -> bool:
    """Whether an entity's integration is set up (or the entity has none).

    Devices of an integration that is disabled, not loaded (failing to
    start) or was removed sit in "unavailable" for good; they are leftovers,
    not devices that dropped off.
    """
    if entry_id is None:
        return True
    entry = hass.config_entries.async_get_entry(entry_id)
    return (
        entry is not None
        and entry.disabled_by is None
        and entry.state is ConfigEntryState.LOADED
    )


@dataclass(frozen=True, slots=True)
class IntegrationDevices:
    """How many devices one integration has here, and whether it runs."""

    domain: str
    name: str
    devices: int
    state: str  # loaded or not_loaded


@callback
def integration_device_counts(hass: HomeAssistant) -> list[IntegrationDevices]:
    """Integrations that have devices in this home, most devices first."""
    counts: dict[str, set[str]] = {}
    for device in dr.async_get(hass).devices:
        if device.disabled_by is not None:
            continue
        entry = hass.config_entries.async_get_entry(device.config_entry_id)
        if entry is None or entry.domain in SKIP_PLATFORMS:
            continue
        counts.setdefault(entry.domain, set()).add(device.id)
    result: list[IntegrationDevices] = []
    for domain, devices in counts.items():
        # Devices of a disabled integration are disabled too, so an
        # integration listed here either runs or it doesn't.
        entries = hass.config_entries.async_entries(domain)
        if any(e.state is ConfigEntryState.LOADED for e in entries):
            state = "loaded"
        else:
            state = "not_loaded"
        result.append(
            IntegrationDevices(
                domain, integration_name(hass, domain), len(devices), state
            )
        )
    result.sort(key=lambda item: (-item.devices, item.name.casefold()))
    return result


def _device_and_hubs(devices: dr.DeviceRegistry, device_id: str) -> list[str]:
    """The device, its parent (child devices) and the hub it connects via."""
    ids = [device_id]
    device = devices.async_get(device_id)
    if isinstance(device, dr.ChildDeviceEntry):
        ids.append(device.parent_device_id)
        device = devices.async_get(device.parent_device_id, include_child_devices=False)
    if isinstance(device, dr.DeviceEntry) and device.via_device_id:
        ids.append(device.via_device_id)
    return ids


# A sensor unavailable this much before its Zigbee coordinator went counts as
# offline before it (its own clock goes on once the coordinator is back);
# Zigbee2MQTT marks its entities unavailable within moments of its bridge.
HIDE_TOLERANCE: Final = timedelta(minutes=1)


@dataclass(frozen=True, slots=True)
class ZigbeeView:
    """What the Zigbee coordinators mean for some sensors right now (0.7.2)."""

    # Hidden: sensor → (its coordinator's key, its name, since when it can't
    # speak, if known).
    hidden: dict[str, tuple[str, str, datetime | None]]
    # Behind a coordinator whose integration is starting: not let go yet.
    starting: frozenset[str] = frozenset()
    # Behind a coordinator that runs (back, or never away).
    running: frozenset[str] = frozenset()


@callback
def zigbee_hidden(
    hass: HomeAssistant,
    entity_ids: Iterable[str],
    reported: Callable[[ZigbeeCoordinator], bool] = lambda _: True,
) -> ZigbeeView:
    """Which sensors a Zigbee coordinator that can't speak hides (0.7.2).

    Device health's rule: an offline bridge hides what hangs off it (its
    devices, or a hub they connect via); one without its connection state
    sensor hides nothing. Each sensor: its coordinator and since when if
    known. 0.7.2 review: ZHA that stopped running hides its own sensors the
    same way, once seen running since Home Assistant started (as the Zigbee
    watch counts it: one that never runs is a leftover); one with a repair
    runs, so its sensors report as they are. Only a coordinator whose outage
    something reports (``reported``: the Zigbee watch, Device health) hides
    anything: a watch never holds in silence. Also, per sensor, whether its
    coordinator's integration is starting or its coordinator runs.
    """
    wanted = list(entity_ids)
    coordinators = async_find_coordinators(hass) if wanted else []
    if not coordinators:
        return ZigbeeView({})
    # Each coordinator: hiding (with since), starting, running, or neither.
    state_of: dict[str, tuple[str, datetime | None]] = {}
    bridges: dict[str, ZigbeeCoordinator] = {}
    zha: dict[str, ZigbeeCoordinator] = {}
    for coordinator in coordinators:
        status = coordinator_status(hass, coordinator)
        if status.detail == STARTING:
            state = STARTING
        elif status.online or status.detail == REPAIR:
            state = ONLINE
        elif (
            status.online is False
            and status.detail != NO_ENTITY
            and (coordinator.kind != KIND_ZHA or zha_ran(hass, coordinator))
            and reported(coordinator)
        ):
            state = OFFLINE
        else:
            state = ""
        state_of[coordinator.key] = (state, status.since)
        if coordinator.kind == KIND_ZHA:
            zha[coordinator.config_entry_id or coordinator.key] = coordinator
        elif coordinator.device_id:
            bridges[coordinator.device_id] = coordinator
    only_zha = next(iter(zha.values())) if len(zha) == 1 else None
    hidden: dict[str, tuple[str, str, datetime | None]] = {}
    starting: set[str] = set()
    running: set[str] = set()
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    for entity_id in wanted:
        entry = entities.async_get(entity_id)
        if entry is None:
            continue
        found: ZigbeeCoordinator | None = None
        if entry.device_id is not None and bridges:
            for linked in _device_and_hubs(devices, entry.device_id):
                if linked in bridges:
                    found = bridges[linked]
                    break
        if found is None and entry.platform == ZHA_DOMAIN:
            found = zha.get(entry.config_entry_id or "") or only_zha
        if found is None:
            continue
        state, since = state_of[found.key]
        if state == OFFLINE:
            hidden[entity_id] = (found.key, found.name, since)
        elif state == STARTING:
            starting.add(entity_id)
        elif state == ONLINE:
            running.add(entity_id)
    return ZigbeeView(hidden, frozenset(starting), frozenset(running))


# Many devices of ONE integration going offline together usually means it is no
# longer used (moved from ZHA to Zigbee2MQTT, say): one row instead of N, and a
# suggestion to stop watching it.
ABANDON_MIN_DEVICES: Final = 5
ABANDON_SHARE: Final = 0.8
ABANDON_WINDOW: Final = timedelta(minutes=10)


@dataclass(frozen=True)
class AbandonedIntegration:
    """An integration whose watched devices all (or nearly all) went offline at once."""

    domain: str
    name: str
    count: int
    since: datetime


@dataclass(frozen=True, slots=True)
class StuckIntegration:
    """An integration that ran lately and keeps failing to start.

    Per config entry. Where an integration has one entry per device (Shelly,
    ESPHome, Hue, Sonos), ``label`` names that one ("Garage plug") and
    ``device_ids`` are what "Stop watching" leaves out; a hub with one entry
    (ZHA, MQTT, Z-Wave JS) has no label and is left out as a whole.
    """

    domain: str
    name: str
    count: int
    since: datetime
    entry_id: str = ""
    label: str = ""
    device_ids: tuple[str, ...] = ()

    @property
    def key(self) -> str:
        """Its Repairs issue: the integration, or the integration's entry."""
        return f"{self.domain}_{self.entry_id}" if self.label else self.domain


# After a restart, a watch waiting for devices or integrations to come back
# sends nothing for at most this long (WatchFor expects a report at least
# every 10 minutes plus an hour's grace).
STARTUP_HOLD_MAX: Final = timedelta(minutes=40)


@dataclass(frozen=True, slots=True)
class DeviceSplit:
    """Device health as three report checks (0.6.0).

    Offline devices (with Zigbee coordinators and integrations whose devices
    all went offline), low batteries and critical batteries: the texts of
    their problems and what was counted.
    """

    offline: tuple[str, ...] = ()
    offline_problems: int = 0
    notes: tuple[str, ...] = ()
    devices: int = 0
    low: tuple[str, ...] = ()
    critical: tuple[str, ...] = ()
    batteries: int = 0
    # Just restarted, something not reported yet: no verdict yet.
    hold: bool = True
    # The same, per check: a device, or a battery, not reported since the
    # start (its integration still loading, no state yet): that check is
    # unknown, whatever the others say.
    devices_hold: bool = False
    batteries_hold: bool = False
    # 0.7.1 QA: within the start's hold, and what it counts then (back, of;
    # None: no count): an undecided check says so, never "3 devices online".
    starting: bool = False
    back: tuple[int, int] | None = None
    # 0.7.1 QA batch 10: everything a check would judge is behind a Zigbee
    # coordinator that can't speak for it (a Zigbee2MQTT bridge away): "not
    # checked", held (unknown to WatchFor, which keeps its incident as it is),
    # never a "fine" that closes one, unless a problem it keeps says so (a
    # battery low at its last reading, a device offline before).
    devices_held: bool = False
    batteries_held: bool = False
    # What says so, at once: "While Zigbee2MQTT Bridge is offline, devices
    # not checked: 5" (``notes`` waits out the coordinator's grace).
    not_checked: tuple[str, ...] = ()


class DeviceHealthEvaluator(Evaluator):
    """Device health: devices unavailable for N minutes, low batteries.

    Only integrations the person keeps in scope; devices of integrations
    that aren't running are leftovers and skipped (unless asked not to).
    While a Zigbee coordinator is offline its devices are not listed one by
    one: the Zigbee coordinator watch reports it once, or — when that watch
    is off — device health reports the coordinator as one problem.
    """

    back_unit = BACK_DEVICES
    zigbee_unit = BACK_DEVICES

    def __init__(
        self,
        hass: HomeAssistant,
        key: str,
        name: str,
        options: Mapping[str, Any],
        *,
        coordinator_watched: bool = False,
    ) -> None:
        """Read thresholds, scope and exclusions from the options."""
        super().__init__(hass, key, name)
        self.unavailable_for = timedelta(
            minutes=float(
                options.get(CONF_UNAVAILABLE_MINUTES, DEFAULT_UNAVAILABLE_MINUTES)
            )
        )
        self.include_unknown = bool(options.get(CONF_INCLUDE_UNKNOWN, False))
        self.battery_threshold = float(
            options.get(CONF_BATTERY_THRESHOLD, DEFAULT_BATTERY_THRESHOLD)
        )
        # Two levels (0.6.0): low at or below the threshold, critical at or
        # below the critical limit (a higher one for safety sensors).
        self.battery_limits = BatteryThresholds(
            low=self.battery_threshold,
            critical=float(
                options.get(CONF_BATTERY_CRITICAL, DEFAULT_BATTERY_CRITICAL)
            ),
            critical_safety=float(
                options.get(
                    CONF_BATTERY_CRITICAL_SAFETY, DEFAULT_BATTERY_CRITICAL_SAFETY
                )
            ),
        )
        # Devices a Safety watch watches (a leak, smoke or door sensor): their
        # battery has the safety critical limit. The manager keeps it current.
        self.safety_devices: set[str] = set()
        # The last evaluation split into offline devices, low and critical
        # batteries (one report check each).
        self.split = DeviceSplit()
        self._battery_unsub: CALLBACK_TYPE | None = None
        # 0.7.1: the Batteries view's rows, kept until a registry or a battery's
        # state changes (never a registry scan per status push).
        self._battery_rows: list[dict[str, Any]] | None = None
        self._battery_rows_key: tuple[frozenset[str], ...] | None = None
        self._battery_rows_ids: frozenset[str] = frozenset()
        self._battery_rows_unsub: CALLBACK_TYPE | None = None
        self.exclude_entities = set(options.get(CONF_EXCLUDE_ENTITIES) or [])
        self.exclude_devices = set(options.get(CONF_EXCLUDE_DEVICES) or [])
        self.excluded_integrations = set(
            options.get(CONF_DEVICE_INTEGRATIONS_EXCLUDED) or []
        )
        self.battery_excluded = set(
            options.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []
        )
        self.ignore_orphaned = bool(options.get(CONF_IGNORE_ORPHANED, True))
        self.ignore_media = bool(options.get(CONF_IGNORE_MEDIA, DEFAULT_IGNORE_MEDIA))
        # ... except these ("Count it anyway").
        self.media_counted = set(options.get(CONF_MEDIA_COUNTED) or [])
        # Offline TVs, speakers and consoles left out by that switch just now:
        # (device id, name, "tv" / "speaker" / "console").
        self.media_left_out: list[tuple[str, str, str]] = []
        self.snoozed_devices = set(options.get(CONF_SNOOZED_DEVICES) or {})
        self.snoozed_batteries = set(options.get(CONF_SNOOZED_BATTERIES) or {})
        # Snoozes whose condition is met; the manager drops them from the
        # options (no reload: they are already off here).
        self.rearmed_devices: set[str] = set()
        self.rearmed_batteries: set[str] = set()
        self.coordinator_watched = coordinator_watched
        # 0.7.2 review: coordinators the Zigbee watch leaves out: Device
        # health says their outage itself (never held in silence).
        self._zigbee_excluded = set(options.get(CONF_COORDINATORS_EXCLUDED) or [])
        # entity_id → (device_id, config entry id, integration)
        self._entities: dict[str, tuple[str, str | None, str]] = {}
        self._batteries: dict[str, tuple[str, str | None]] = {}
        self._coordinators: list[ZigbeeCoordinator] = []
        self._scope: dict[str, int] = {}
        self._integration_devices: dict[str, int] = {}
        self.abandoned: dict[str, AbandonedIntegration] = {}
        # Integrations that ran lately and keep failing (a Repairs issue).
        self.stuck: dict[str, StuckIntegration] = {}
        self._down_since: dict[str, datetime] = {}
        self._dirty = True
        # 0.7.2 review (round 2): ``speaks_for`` per coordinator, until the
        # next round (every watch asks it each minute during an outage).
        self._speaks: dict[str, bool] = {}
        self.restart_grace = timedelta(
            minutes=float(
                options.get(CONF_RESTART_GRACE_MINUTES, DEFAULT_RESTART_GRACE_MINUTES)
            )
        )
        # Set up while Home Assistant starts (not a reload): start-up hold.
        self._booted_at = None if hass.state is CoreState.running else dt_util.utcnow()
        # 0.7.1 (kept across restarts): the devices online at the last count
        # before this start (None: never counted, an upgrade), those not seen
        # back since, and since when the offline ones had been offline.
        self._online_before: set[str] | None = None
        self._missing: set[str] = set()
        self._offline_before: dict[str, datetime] = {}
        # 0.7.1 QA batch 10 (this run): the last verdicts, held for what a
        # coordinator that can't speak hides. Offline devices: device id →
        # (offline since, name, row); batteries: entity id → (the problem's
        # words or None, level, row).
        self._held_offline: dict[str, tuple[datetime, str, ReportItem | None]] = {}
        self._battery_verdicts: dict[str, tuple[str | None, str, ReportItem]] = {}
        # 0.7.1 review (kept across reloads and restarts): the devices held
        # offline at the last count; a binary battery's last state is kept in
        # the memory's "binary" (a level in "batteries").
        self._held_before: set[str] = set()
        # Since when each integration has been failing to start (this run).
        self._failing_since: dict[str, datetime] = {}
        # 0.6.5: an integration that can't reach its device is counted here
        # (as its devices), with the user's decisions about it.
        self.decisions = EntryDecisions.from_options(options)
        self.snoozed_entries = dict(options.get(CONF_SNOOZED_ENTRIES) or {})
        self.rearmed_entries: set[str] = set()
        # 0.7.4: whether a server's app (the Matter Server, Z-Wave JS) runs
        # right now, by its slug, as the Supervisor says (the manager's
        # AddonWatch asks it; None: not known, or no Supervisor).
        self.app_running: Callable[[str, datetime], bool | None] = _app_unknown
        # 0.7.4: the network each Matter device is on (kept until a registry
        # changes), and the Matter devices offline together right now.
        self._networks: dict[str, str] = {}
        self.matter: MatterGroup | None = None
        # 0.6.5: integrations that can't reach their device and haven't run
        # for a week (leftovers): never a problem, but never silent either.
        # For the card only ("Still offline after 12 days: remove it or fix
        # it?"); never in a report (the name is the user's own).
        self.long_offline: list[dict[str, Any]] = []

    @property
    def failing_since(self) -> dict[str, datetime]:
        """Since when each integration has been failing (a quiet reload carries it)."""
        return self._failing_since

    def covers_entry(self, entry_id: str) -> bool:
        """Whether this watches devices of a config entry (0.6.5).

        System health leaves an integration that can't reach its device to
        device health only when device health covers it.
        """
        if self._dirty:
            self._rebuild()
        return any(e == entry_id for _, e, _ in self._entities.values())

    def speaks_for(self, coordinator: ZigbeeCoordinator) -> bool:
        """Whether this says a coordinator's outage (0.7.2 review).

        As ``evaluate`` counts devices behind it: one it watches that hangs
        off the coordinator (or, for ZHA, one of ZHA's), its integration
        running, or a placeholder not ignored nor snoozed. Else nothing here
        says it: a watch must not hold the sensors behind it on this watch's
        word (watching another device of the same integration, an MQTT plug,
        says nothing about the bridge).
        """
        if self._dirty:
            self._rebuild()
            self._speaks.clear()
        if (known := self._speaks.get(coordinator.key)) is not None:
            return known
        self._speaks[coordinator.key] = said = self._says(coordinator)
        return said

    def _says(self, coordinator: ZigbeeCoordinator) -> bool:
        devices = dr.async_get(self.hass)
        for entity_id, (device_id, entry_id, platform) in self._entities.items():
            if coordinator.kind == KIND_ZHA:
                if platform != ZHA_DOMAIN or entry_id not in (
                    coordinator.config_entry_id,
                    None,
                ):
                    continue
            elif coordinator.device_id not in _device_and_hubs(devices, device_id):
                continue
            if self._usable(entry_id, self.hass.states.get(entity_id)) or not (
                str(entry_id) in self.snoozed_entries
                or str(entry_id) in self.decisions.excluded_entries
                or device_id in self.snoozed_devices
            ):
                return True
        return False

    @override
    async def _async_subscribe(self) -> None:
        @callback
        def mark_dirty(_: Event[Any]) -> None:
            self._dirty = True
            self._battery_rows = None

        @callback
        def areas_changed(_: Event[Any]) -> None:
            self._battery_rows = None

        self._unsubs.append(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, mark_dirty)
        )
        self._unsubs.append(
            self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, mark_dirty)
        )
        self._unsubs.append(
            self.hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, areas_changed)
        )

    @override
    def forget_down(self) -> set[str]:
        data = self.memory.data
        noted = set(data.get("zha_down") or {})
        if any(data.get(key) for key in DOWN_RECORDS):
            kept = self._zha_still_down(data)
            for key in DOWN_RECORDS:
                data.pop(key, None)
            data.update(kept)
            self.memory.save()
        self._down_since.clear()
        return noted

    def _zha_still_down(self, data: dict[str, Any]) -> dict[str, Any]:
        """A ZHA still down in its records stays (0.7.2 review, round 7).

        Since when it is down and failing: after a restart it is judged as
        before (its line at once, never "Nothing to check" while it retries).
        """
        failing = data.get("failing")
        return {
            record: kept
            for record, kept in (
                ("down_since", zha_still_down_in(self.hass, data.get("down_since"))),
                ("zha_down", zha_still_down_in(self.hass, data.get("zha_down"))),
                (
                    "failing",
                    {
                        entry_id: at
                        for entry_id, at in (
                            failing.items() if isinstance(failing, dict) else ()
                        )
                        if zha_still_down(self.hass, f"{KIND_ZHA}:{entry_id}")
                    },
                ),
            )
            if kept
        }

    @override
    def _clean_memory(self, data: dict[str, Any]) -> dict[str, Any]:
        if self.fresh and any(data.get(key) for key in DOWN_RECORDS):
            # 0.7.2 QA final: turned on just now: what was down, offline or
            # failing is judged from what it reads (and saved without it).
            # 0.7.2 review (round 7): a ZHA still down stays down since then.
            kept = self._zha_still_down(data)
            data = {k: v for k, v in data.items() if k not in DOWN_RECORDS} | kept
            self.memory.save()
        batteries = data.get("batteries")
        binary = data.get("binary")

        def stamps(raw: object) -> dict[str, str]:
            return {
                entry_id: at
                for entry_id, at in (raw.items() if isinstance(raw, dict) else ())
                if isinstance(entry_id, str)
                and isinstance(at, str)
                and dt_util.parse_datetime(at) is not None
            }

        online = data.get("online")
        before = (
            {d for d in online if isinstance(d, str)}
            if isinstance(online, list)
            else None
        )
        self._online_before = before
        self._missing = set(before or ())
        offline = stamps(data.get("offline"))
        self._offline_before = {
            device_id: when
            for device_id, at in offline.items()
            if (when := dt_util.parse_datetime(at)) is not None
        }
        # 0.7.1 review: since when each coordinator has been down (its
        # devices' hold lasts a week from then, also through a restart).
        down = stamps(data.get("down_since"))
        for key, at in down.items():
            if (when := dt_util.parse_datetime(at)) is not None:
                self._down_since.setdefault(key, when)
        # 0.7.2 review (round 4): a ZHA this watch reported down (its devices
        # behind it) is still counted after a restart, as the Zigbee watch's
        # is: with no Zigbee watch, its line stays (never "Nothing to check",
        # then "isn't running … moved them?").
        zha_down = stamps(data.get("zha_down"))
        note_zha_down(
            self.hass,
            {
                key: when
                for key, at in zha_down.items()
                if (when := dt_util.parse_datetime(at)) is not None
            },
        )
        held = data.get("held")
        self._held_before = (
            {d for d in held if isinstance(d, str) and d in offline}
            if isinstance(held, list)
            else set()
        )
        return {
            "loaded": stamps(data.get("loaded")),
            # 0.6.5: since when each integration has been failing (kept
            # across restarts until it loads again or isn't watched).
            "failing": stamps(data.get("failing")),
            # 0.7.1: the devices online at the last count, and since when the
            # offline ones are offline (a restart's hold ends once they're back).
            **(
                {
                    "online": sorted(before),
                    "offline": offline,
                    "held": sorted(self._held_before),
                }
                if before is not None
                else {}
            ),
            "down_since": down,
            "zha_down": zha_down,
            # 0.7.1 review: a binary battery's last state ("on": low), held
            # while its Zigbee coordinator can't speak, also after a reload.
            "binary": {
                entity_id: [entry[0], entry[1]]
                for entity_id, entry in (
                    binary.items() if isinstance(binary, dict) else ()
                )
                if isinstance(entity_id, str)
                and isinstance(entry, list)
                and len(entry) == 2
                and entry[0] in ("on", "off")
                and isinstance(entry[1], str)
                and dt_util.parse_datetime(entry[1]) is not None
            },
            "batteries": {
                entity_id: [float(entry[0]), entry[1]]
                for entity_id, entry in (
                    batteries.items() if isinstance(batteries, dict) else ()
                )
                if isinstance(entity_id, str)
                and isinstance(entry, list)
                and len(entry) == 2
                and isinstance(entry[0], (int, float))
                and not isinstance(entry[0], bool)
                and math.isfinite(entry[0])
                and isinstance(entry[1], str)
                and dt_util.parse_datetime(entry[1]) is not None
            },
        }

    def _skipped(self, entry: er.RegistryEntry) -> bool:
        return (
            entry.device_id is None
            or entry.disabled_by is not None
            or entry.platform in SKIP_PLATFORMS
            or entry.platform in self.excluded_integrations
            or entry.entity_id in self.exclude_entities
            or entry.device_id in self.exclude_devices
        )

    def _rebuild(self) -> None:
        """Map entity_id → device for every watched device entity."""
        registry = er.async_get(self.hass)
        devices = dr.async_get(self.hass)
        result: dict[str, tuple[str, str | None, str]] = {}
        batteries: dict[str, tuple[str, str | None]] = {}
        for entry in registry.entities.values():
            if self._skipped(entry):
                continue
            device_id = str(entry.device_id)
            device = devices.async_get(device_id)
            if device is None or device.disabled_by is not None:
                continue
            if battery_entity(entry) and entry.platform not in self.battery_excluded:
                # Battery entities are often diagnostic; they still count.
                batteries[entry.entity_id] = (device_id, entry.config_entry_id)
            if entry.entity_category is None and entry.domain in DEVICE_DOMAINS:
                result[entry.entity_id] = (
                    device_id,
                    entry.config_entry_id,
                    entry.platform,
                )
        self._entities = result
        self._batteries = batteries
        devices_of: dict[str, set[str]] = {}
        for device_id, _, platform in result.values():
            devices_of.setdefault(platform, set()).add(device_id)
        self._integration_devices = {p: len(d) for p, d in devices_of.items()}
        self._networks = matter_networks(self.hass)
        self._coordinators = async_find_coordinators(self.hass)
        running = [
            item.domain
            for item in integration_device_counts(self.hass)
            if item.state == "loaded"
        ]
        watched = [d for d in running if d not in self.excluded_integrations]
        self._scope = {
            "integrations": len(running),
            "watched": len(watched),
            "batteries": len([d for d in watched if d not in self.battery_excluded]),
        }
        self._dirty = False
        self._track_batteries()

    @callback
    def _track_batteries(self) -> None:
        """A battery crossing into (or out of) low or critical: news at once.

        Everything else device health looks at waits for the minute tick.
        """
        if self._battery_unsub is not None:
            self._battery_unsub()
            self._battery_unsub = None
        if self._on_change is not None and self._batteries:
            self._battery_unsub = async_track_state_change_event(
                self.hass, list(self._batteries), self._battery_changed
            )

    @callback
    def _battery_changed(self, event: Event[Any]) -> None:
        entity_id = str(event.data["entity_id"])
        old = self._battery_grade(entity_id, event.data.get("old_state"))
        if old != self._battery_grade(entity_id, event.data.get("new_state")):
            self._changed()

    def battery_rows(self) -> list[dict[str, Any]]:
        """0.7.1: every battery device Home Assistant knows, for the card's Batteries view.

        Local only (the card's payload, never WatchFor's report). One row per
        device (its level sensor before a "low" binary one), lowest first:
        ``status`` is ``ok``, ``low``, ``critical``, ``offline`` (no reading
        now; the last known level if remembered), ``no_reading`` (0.7.1 QA:
        online, but its level isn't a number; the last known level too),
        ``snoozed`` ("ignored until replaced") or ``not_checked`` (left out of
        device health).

        Kept until a registry changes, a battery's state changes, or what
        device health makes of them does (watched, ignored, Safety).
        """
        key = (
            frozenset(self._batteries),
            frozenset(self.snoozed_batteries),
            frozenset(self.safety_devices),
        )
        if self._battery_rows is None or key != self._battery_rows_key:
            self._battery_rows, ids = self._scan_batteries()
            self._battery_rows_key = key
            self._watch_battery_states(ids)
        return self._battery_rows

    @callback
    def _watch_battery_states(self, ids: frozenset[str]) -> None:
        """Any change of a battery entity's state drops the kept rows."""
        if ids == self._battery_rows_ids and self._battery_rows_unsub is not None:
            return
        if self._battery_rows_unsub is not None:
            self._battery_rows_unsub()
            self._battery_rows_unsub = None
        self._battery_rows_ids = ids

        @callback
        def changed(_: Event[Any]) -> None:
            self._battery_rows = None

        if ids:
            self._battery_rows_unsub = async_track_state_change_event(
                self.hass, list(ids), changed
            )

    def _scan_batteries(self) -> tuple[list[dict[str, Any]], frozenset[str]]:
        """The rows and every battery entity seen (one pass over the registry)."""
        hass = self.hass
        registry = er.async_get(hass)
        devices = dr.async_get(hass)
        areas = ar.async_get(hass)
        levels: Mapping[str, list[Any]] = self.memory.data.get("batteries") or {}
        rows: dict[str, dict[str, Any]] = {}
        seen: set[str] = set()
        for entry in registry.entities.values():
            if (
                entry.device_id is None
                or entry.disabled_by is not None
                or not battery_entity(entry)
            ):
                continue
            seen.add(entry.entity_id)
            # A device turned off turns its entities off too (left out above).
            device = devices.async_get(entry.device_id)
            binary = entry.domain == "binary_sensor"
            if entry.device_id in rows and (
                binary or rows[entry.device_id]["level"] is not None
            ):
                continue
            state = hass.states.get(entry.entity_id)
            offline = state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)
            # 0.7.1 QA: online, but its level isn't a number ("nan", "inf"):
            # "No reading", never "Offline" (the device is there).
            no_reading = False
            level: int | None = None
            low: bool | None = None
            if binary:
                low = None if offline or state is None else state.state == "on"
            else:
                raw = None if offline or state is None else _finite(state.state)
                if raw is None:
                    no_reading = not offline
                    offline = not no_reading
                    known = levels.get(entry.entity_id)
                    raw = _finite(str(known[0])) if known else None
                level = None if raw is None else round(battery_pct(raw))
            safety = entry.device_id in self.safety_devices
            grade = (
                binary_battery_level(low, safety=safety)
                if low is not None
                else battery_level(level, safety, self.battery_limits)
                if level is not None
                else None
            )
            area_id = (device.area_id if device else None) or entry.area_id
            area = areas.async_get_area(area_id) if area_id else None
            status = (
                "not_checked"
                if entry.entity_id not in self._batteries
                else "snoozed"
                if entry.entity_id in self.snoozed_batteries
                else "offline"
                if offline
                else BATTERY_NO_READING
                if no_reading
                else grade or LEVEL_OK
            )
            rows[entry.device_id] = {
                "entity_id": entry.entity_id,
                "device_id": entry.device_id,
                "name": ((device.name_by_user or device.name) if device else None)
                or describe.entity_name(hass, entry.entity_id),
                "area": area.name if area else None,
                "level": level,
                "binary": binary,
                "low": low,
                "status": status,
                "last_changed": state.last_changed.isoformat()
                if state is not None
                else None,
                "safety": safety,
            }

        def order(row: Mapping[str, Any]) -> tuple[float, str]:
            if row["level"] is not None:
                rank = float(row["level"])
            elif row["low"] is True:
                rank = 0.5
            elif row["low"] is False:
                rank = 100.5
            else:
                rank = 101.0
            return rank, str(row["name"]).casefold()

        return sorted(rows.values(), key=order), frozenset(seen)

    def _known_low(self, entity_id: str, known: Any) -> bool:
        """A remembered reading (a level, or a binary one's state) that is low."""
        grade = self._battery_grade(entity_id, State(entity_id, str(known)))
        return grade not in (None, LEVEL_OK)

    def _battery_grade(self, entity_id: str, state: State | None) -> str | None:
        """ok, low or critical by the person's limits (None: no level, "nan" too)."""
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        device_id = self._batteries.get(entity_id, ("", None))[0]
        safety = device_id in self.safety_devices
        if entity_id.startswith("binary_sensor."):
            return binary_battery_level(state.state == "on", safety=safety)
        value = _finite(state.state)
        if value is None:
            return None
        return battery_level(battery_pct(value), safety, self.battery_limits)

    @callback
    @override
    def stop(self) -> None:
        if self._battery_unsub is not None:
            self._battery_unsub()
            self._battery_unsub = None
        if self._battery_rows_unsub is not None:
            self._battery_rows_unsub()
            self._battery_rows_unsub = None
        super().stop()

    def _server_state(self, domain: str, now: datetime) -> tuple[str, str] | None:
        """A server's integration: its line's text and the card's code (0.7.4).

        Matter and Z-Wave JS, whose devices hang off one server: "matter_stuck"
        ("check that the Matter Server app or server is running") and, for the
        card, "matter_down". With its app running again (the Supervisor says
        so) while Home Assistant waits to try again (up to 10 minutes after a
        long outage): "matter_retrying" and "matter_back". None for any other
        integration.
        """
        slug = SERVER_APPS.get(domain)
        if slug is None:
            return None
        name = "matter" if domain == MATTER_DOMAIN else "zwave"
        if self.app_running(slug, now) is True:
            return f"{name}_retrying", f"{name}_back"
        return f"{name}_stuck", f"{name}_down"

    def _matter_group(
        self,
        unavailable: list[tuple[datetime, str, str]],
        platform_of: dict[str, str],
        per_device: dict[str, list[State]],
        offline_now: dict[str, datetime],
    ) -> MatterGroup | None:
        """Matter devices offline together (0.7.4): on Thread only, or all of them.

        Once at least GROUP_MIN of them are offline for the "gone after"
        time, the others offline right now count with them: on a real Home
        Assistant the Matter Server marks its devices offline over almost
        4 minutes (each at its own subscription's timeout, a sleepy sensor
        last), so the group is one line from the start, never two devices
        named alone for a few minutes first.
        """
        devices = dr.async_get(self.hass)
        gone = {
            device_id: since
            for since, _, device_id in unavailable
            if platform_of.get(device_id) == MATTER_DOMAIN
        }
        if count_nodes(devices, gone) < GROUP_MIN:
            return None
        left_out = {device_id for device_id, _, _ in self.media_left_out}
        going = {
            device_id: since
            for device_id, since in offline_now.items()
            if platform_of.get(device_id) == MATTER_DOMAIN and device_id not in left_out
        }
        return matter_group(
            ((since, device_id) for device_id, since in (going | gone).items()),
            (
                device_id
                for device_id, states in per_device.items()
                if states and platform_of.get(device_id) == MATTER_DOMAIN
            ),
            lambda device_id: network_of(devices, self._networks, device_id),
            lambda device_id: root_device(devices, device_id),
        )

    def _matter_group_name(self, group: MatterGroup) -> str:
        """The group's row: "Thread", or Matter's own name."""
        return (
            "Thread"
            if group.kind == GROUP_THREAD
            else integration_name(self.hass, MATTER_DOMAIN)
        )

    def _abandoned(
        self,
        unavailable: list[tuple[datetime, str, str]],
        platform_of: dict[str, str],
        per_device: dict[str, list[State]],
    ) -> list[tuple[AbandonedIntegration, list[str]]]:
        """Integrations whose devices went offline together (and the devices)."""
        watched: dict[str, int] = {}
        for device_id, states in per_device.items():
            if states:
                platform = platform_of[device_id]
                watched[platform] = watched.get(platform, 0) + 1
        gone: dict[str, list[tuple[datetime, str]]] = {}
        for since, _, device_id in unavailable:
            gone.setdefault(platform_of[device_id], []).append((since, device_id))
        result: list[tuple[AbandonedIntegration, list[str]]] = []
        for platform, rows in sorted(gone.items()):
            times = [since for since, _ in rows]
            if (
                # 0.7.4: Matter is a hub (its devices offline together are an
                # outage, said by _matter_group), never "moved elsewhere".
                platform != MATTER_DOMAIN
                and len(rows) >= ABANDON_MIN_DEVICES
                and len(rows) >= ABANDON_SHARE * watched[platform]
                and max(times) - min(times) <= ABANDON_WINDOW
            ):
                info = AbandonedIntegration(
                    platform,
                    integration_name(self.hass, platform),
                    len(rows),
                    min(times),
                )
                result.append((info, [device_id for _, device_id in rows]))
        return result

    @property
    def scope(self) -> dict[str, int]:
        """How many running integrations are watched (offline, batteries)."""
        if self._dirty:
            self._rebuild()
        return self._scope

    @property
    def integration_devices(self) -> dict[str, int]:
        """Watched devices per integration ("stop checking all <its> devices")."""
        if self._dirty:
            self._rebuild()
        return self._integration_devices

    @property
    def watched_count(self) -> int:
        """Number of devices currently watched."""
        if self._dirty:
            self._rebuild()
        return len({device_id for device_id, _, _ in self._entities.values()})

    @property
    def _start_hold(self) -> timedelta:
        """How long after a start devices may still come back unreported."""
        return min(max(self.restart_grace, self.unavailable_for), STARTUP_HOLD_MAX)

    @property
    def booted_at(self) -> datetime | None:
        """When Home Assistant started, set up while it started (the manager sets it)."""
        return self._booted_at

    @booted_at.setter
    def booted_at(self, value: datetime | None) -> None:
        self._booted_at = value

    @override
    def inputs_back(self, now: datetime) -> tuple[int, int] | None:
        """The devices online before the restart that are back (0.7.1).

        Back once one of its entities (its battery too) has reported a real
        state since Home Assistant started: a restored one doesn't count.
        Only devices still watched and not ignored count; None before a
        first count (an upgrade).
        """
        before = self._online_before
        if before is None:
            return None
        if self._dirty:
            self._rebuild()
        watched: set[str] = set()
        for entity_id, (device_id, entry_id, _) in self._entities.items():
            if (
                device_id not in before
                or device_id in self.snoozed_devices
                or str(entry_id) in self.snoozed_entries
                or str(entry_id) in self.decisions.excluded_entries
            ):
                continue
            watched.add(device_id)
            if device_id in self._missing and self.reported(
                self.hass.states.get(entity_id)
            ):
                self._missing.discard(device_id)
        # A sleepy sensor's battery is often what it reports first.
        for entity_id, (device_id, _) in self._batteries.items():
            if device_id in watched and device_id in self._missing:
                if self.reported(self.hass.states.get(entity_id)):
                    self._missing.discard(device_id)
        return len(watched - self._missing), len(watched)

    def _remember_online(
        self, online: set[str], offline: dict[str, datetime], held: Iterable[str]
    ) -> None:
        """Which devices are online, since when the others are offline (0.7.1).

        Never during a start's hold: what was online before it is what the
        hold waits for (also after a reload inside it). 0.7.1 review: and
        which offline ones are held while their coordinator can't speak.
        """
        stored = {
            "online": sorted(online),
            "offline": {d: since.isoformat() for d, since in sorted(offline.items())},
            "held": sorted(held),
        }
        data = self.memory.data
        if any(data.get(k) != v for k, v in stored.items()):
            data.update(stored)
            self.memory.save()

    def _held_row(
        self, device_id: str, name: str, since: datetime
    ) -> ReportItem | None:
        """A device held offline after a reload or a restart: its row (0.7.1 review).

        As when it went offline: its first entity that isn't about people or
        places, offline since its kept stamp.
        """
        hass = self.hass
        shown = next(
            (
                state
                for entity_id, (owner, _, _) in self._entities.items()
                if owner == device_id
                and not is_sensitive(hass, entity_id)
                and (state := hass.states.get(entity_id)) is not None
            ),
            None,
        )
        return (
            None
            if shown is None
            else entity_item(
                hass,
                shown.entity_id,
                kind=KIND_DEVICE,
                ok=False,
                name=name,
                ha_state=shown,
                state=shown.state,
                since=since,
            )
        )

    def _starting(self, entry_id: str | None, now: datetime) -> bool:
        """An integration not loaded YET in the first minutes after a start.

        At start-up most integrations load after WatchFor: their devices
        and batteries are no leftovers then, only not reported yet. Only
        within the start hold: one still retrying after it is failing.

        0.7.2 review (round 4): one failing before this start and retrying
        again since it is still failing: judged as before the restart (its
        devices held behind ZHA, or its line), never "not reported yet". Round
        5: one not tried yet (a slow start) is starting, failing before or
        not (a restart often fixes it); while one that failed before is, the
        watch stays undecided (``_failing_waiting``), never OK.
        """
        booted = self._booted_at
        if entry_id is None or booted is None or now - booted >= self._start_hold:
            return False
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.disabled_by is not None:
            return False
        if entry.state in (
            ConfigEntryState.SETUP_IN_PROGRESS,
            ConfigEntryState.NOT_LOADED,
        ):
            return True
        return (
            entry.state is ConfigEntryState.SETUP_RETRY
            and self._failing_before(entry_id) is None
        )

    def _failing_waiting(self, entry_id: str | None, now: datetime) -> bool:
        """Failing before this start and not tried again yet (0.7.2 review, round 5).

        Its devices aren't judged yet, but the watch says nothing is wrong
        neither: with all else fine it would read OK and WatchFor would
        close the incident, to reopen it once the integration fails again.
        """
        return (
            entry_id is not None
            and self._starting(entry_id, now)
            and self._failing_before(entry_id) is not None
        )

    def _failing_before(self, entry_id: str) -> datetime | None:
        """Since when it failed before this start, if it did (0.7.2 review, round 4)."""
        booted = self._booted_at
        failing = self.memory.data.get("failing")
        if booted is None or not isinstance(failing, dict):
            return None
        at = dt_util.parse_datetime(str(failing.get(entry_id) or ""))
        return at if at is not None and at < booted else None

    def _track_integrations(self, now: datetime) -> None:
        """When each watched integration last ran, and since when it fails.

        The last time it was seen running is kept across restarts (90 days
        at most; it counts as a recent run for a week); the failing clock
        runs like a device's offline clock. Since when it has been failing
        is kept too (0.6.5), for a leftover's "still offline after 12 days".
        """
        loaded: dict[str, str] = self.memory.data.setdefault("loaded", {})
        failing: dict[str, str] = self.memory.data.setdefault("failing", {})
        watched: set[str] = {
            entry_id
            for entry_id in [e for _, e, _ in self._entities.values()]
            + [e for _, e in self._batteries.values()]
            if entry_id is not None
        }
        changed = False
        for entry_id in watched:
            entry = self.hass.config_entries.async_get_entry(entry_id)
            state = entry.state if entry is not None else None
            if state is ConfigEntryState.LOADED:
                self._failing_since.pop(entry_id, None)
                if failing.pop(entry_id, None) is not None:
                    changed = True
                at = dt_util.parse_datetime(loaded.get(entry_id) or "")
                if (
                    at is None
                    or not _recent_run(at, now)
                    or now - at >= INTEGRATION_LOADED_REFRESH
                ):
                    loaded[entry_id] = now.isoformat()
                    changed = True
            elif state in (*UNREACHABLE_STATES, ConfigEntryState.SETUP_ERROR):
                # 0.7.2 review (round 4): after a restart, since it failed
                # before it (nothing ran in between), never since the start:
                # else its wait began again, it read fine once the start's
                # hold ended and WatchFor closed its incident, to reopen it
                # minutes later. A reload starts it afresh, as before.
                self._failing_since.setdefault(
                    entry_id, self._failing_before(entry_id) or now
                )
                # Not while it may still be starting (every entry is "not
                # loaded" for a moment after a start).
                if entry_id not in failing and not self._starting(entry_id, now):
                    failing[entry_id] = now.isoformat()
                    changed = True
            else:
                self._failing_since.pop(entry_id, None)
        for entry_id in list(loaded):
            at = dt_util.parse_datetime(loaded[entry_id])
            if entry_id not in watched or not _kept_run(at, now):
                del loaded[entry_id]
                changed = True
        for entry_id in [e for e in failing if e not in watched]:
            del failing[entry_id]
            changed = True
        for entry_id in set(self._failing_since) - watched:
            del self._failing_since[entry_id]
        if changed:
            self.memory.save()

    def _leftover(self, entry_id: str | None, now: datetime) -> bool:
        """Failing for the "gone after" time, and no run seen within the week.

        Left behind (a move, a device thrown away) or off for long: not
        news, a gentle nudge (0.6.5).
        """
        return (
            entry_id is not None
            and entry_id in self._failing_since
            and not self._lost(entry_id, now)
            and now - self._failing_since[entry_id] >= self.unavailable_for
        )

    def _offline_since(self, entry_id: str) -> datetime | None:
        """A leftover's offline clock: its last run if known, else first failure."""
        memory = self.memory.data
        return dt_util.parse_datetime(
            memory.get("loaded", {}).get(entry_id) or ""
        ) or dt_util.parse_datetime(memory.get("failing", {}).get(entry_id) or "")

    def _long_offline(
        self, leftover: dict[str, tuple[str, set[str]]], now: datetime
    ) -> list[dict[str, Any]]:
        """The card's nudges for leftovers (0.6.5), longest offline first.

        ``leftover``: entry id → (its integration, its watched devices).
        Devices ignored for good or TVs, speakers and consoles the switch
        doesn't count are left out; an entry with none left has no nudge.
        """
        hass = self.hass
        devices = dr.async_get(hass)
        rows: list[dict[str, Any]] = []
        for entry_id, (domain, device_ids) in leftover.items():
            kept = sorted(
                device_id
                for device_id in device_ids
                if (device := devices.async_get(device_id)) is not None
                # A child device has no model to tell a TV by: kept.
                and not (
                    isinstance(device, dr.DeviceEntry)
                    and device_left_out(hass, device, domain, self.decisions)
                )
            )
            if not kept:
                continue
            since = self._offline_since(entry_id)
            rows.append(
                {
                    "entry_id": entry_id,
                    "name": entry_display_name(hass, entry_id),
                    "domain": domain,
                    "device_ids": kept[:MAX_LONG_OFFLINE_DEVICES],
                    "offline_since": since.isoformat() if since else None,
                    "days": max(0, (now - since) // timedelta(days=1))
                    if since
                    else None,
                }
            )
        rows.sort(
            key=lambda r: (
                r["days"] is None,
                -(r["days"] or 0),
                str(r["name"]).casefold(),
            )
        )
        return rows

    def _lost(self, entry_id: str | None, now: datetime) -> bool:
        """An integration that ran lately and now fails to start.

        Not one that hasn't run for a week (a leftover: ignored).
        """
        if entry_id is None or entry_id not in self._failing_since:
            return False
        at = dt_util.parse_datetime(
            self.memory.data.get("loaded", {}).get(entry_id) or ""
        )
        return _recent_run(at, now)

    def _entry_label(self, entry_id: str, domain: str, device_ids: set[str]) -> str:
        """Name one entry of an integration with several ("" for a hub).

        Its device's name; for an entry with several devices its title. Never
        something that looks like an account (an e-mail address): Home
        Assistant names a device without a name after its entry's title.
        """
        entries = self.hass.config_entries.async_entries(domain, include_ignore=False)
        if len(entries) <= 1:
            return ""
        devices = dr.async_get(self.hass)
        names = sorted(
            name
            for device_id in device_ids
            if (device := devices.async_get(device_id)) is not None
            and (name := device.name_by_user or device.name)
            # A device without a name of its own is named after the entry.
            and "@" not in name
        )
        entry = self.hass.config_entries.async_get_entry(entry_id)
        title = entry.title if entry is not None else ""
        if len(device_ids) > 1 and title and "@" not in title:
            return title
        return names[0] if names else ("" if "@" in title else title) or domain

    def _stuck(self, entry_id: str | None, now: datetime) -> bool:
        """Lost, and failing for the "gone after" time (a retry is no news)."""
        return (
            self._lost(entry_id, now)
            and now - self._failing_since[str(entry_id)] >= self.unavailable_for
        )

    def _usable(self, entry_id: str | None, state: State | None) -> bool:
        if not self.ignore_orphaned:
            return True
        if state is not None and state.attributes.get("restored"):
            # Restored by Home Assistant: its integration never set it up.
            return False
        return config_entry_usable(self.hass, entry_id)

    def _down_coordinators(
        self, now: datetime
    ) -> tuple[dict[str, tuple[str, str, datetime]], tuple[str, str, datetime] | None]:
        """Offline Zigbee2MQTT bridges (by device) and a ZHA that isn't up: (key, name, since)."""
        bridges: dict[str, tuple[str, str, datetime]] = {}
        zha: tuple[str, str, datetime] | None = None
        for coordinator in self._coordinators:
            status = coordinator_status(self.hass, coordinator)
            if status.detail == STARTING:
                # Its integration is starting: not down, but not back either
                # (its clock is kept through a restart).
                continue
            # 0.7.1 review: a bridge whose connection state sensor is off
            # (disabled) says nothing about its devices: they report as they
            # are, never held nor left out.
            if status.online is not False or status.detail in (REPAIR, NO_ENTITY):
                self._down_since.pop(coordinator.key, None)
                continue
            # Kept since it went (also through a restart: its state changes
            # at the start, it didn't come back).
            since = self._down_since.setdefault(coordinator.key, status.since or now)
            if coordinator.kind == KIND_Z2M and coordinator.device_id:
                bridges[coordinator.device_id] = (
                    coordinator.key,
                    coordinator.name,
                    since,
                )
            elif coordinator.kind == KIND_ZHA:
                zha = (coordinator.key, coordinator.name, since)
        known = {c.key for c in self._coordinators}
        self._down_since = {k: v for k, v in self._down_since.items() if k in known}
        stored = {k: v.isoformat() for k, v in sorted(self._down_since.items())}
        if self.memory.data.get("down_since") != stored:
            self.memory.data["down_since"] = stored
            self.memory.save()
        # 0.7.2 review (round 4): a counted ZHA that is down while this watch
        # has devices of it, kept for the next start (see _clean_memory); one
        # that never ran (a leftover) never, nor one whose devices it doesn't
        # watch.
        # Round 5: also one it kept before (the Zigbee watch's record may have
        # gone: ZHA left out of it).
        kept_before = self.memory.data.get("zha_down") or {}
        mine = {
            c.key: self._down_since[c.key]
            for c in self._coordinators
            if c.kind == KIND_ZHA
            and c.key in self._down_since
            and (zha_ran(self.hass, c) or c.key in kept_before)
            and self._integration_devices.get(ZHA_DOMAIN)
        }
        note_zha_down(self.hass, mine)
        kept = {k: v.isoformat() for k, v in sorted(mine.items())}
        if self.memory.data.get("zha_down") != kept:
            self.memory.data["zha_down"] = kept
            self.memory.save()
        return bridges, zha

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        if self._dirty:
            self._rebuild()
        # A new round: what it says is looked at again.
        self._speaks.clear()
        hass = self.hass
        devices = dr.async_get(hass)
        # After a start: held until devices come back. 0.7.1: over once every
        # device online before the restart is back, at the latest after the
        # grace (then only the ones still missing count as offline).
        booted = self._booted_at
        starting = booted is not None and self.start_hold(
            now, booted, booted + self._start_hold
        )
        # Online before the restart, not back since: missing since the start.
        missing = self._missing if booted is not None else set()
        bad_states = {STATE_UNAVAILABLE}
        if self.include_unknown:
            bad_states.add(STATE_UNKNOWN)
        bridges, zha = self._down_coordinators(now)
        zha_counted = any(
            c.kind == KIND_ZHA and zha_ran(hass, c) for c in self._coordinators
        )
        # coordinator key → (its name, offline since, its devices); 0.7.2
        # review: by key, as two bridges may share a name.
        skipped: dict[str, tuple[str, datetime, set[str]]] = {}

        def skip(down: tuple[str, str, datetime], device_id: str) -> None:
            skipped.setdefault(down[0], (down[1], down[2], set()))[2].add(device_id)

        def bridge_of(device_id: str) -> tuple[str, str, datetime] | None:
            for linked in _device_and_hubs(devices, device_id):
                if linked in bridges:
                    return bridges[linked]
            return None

        def coordinator_of(
            device_id: str, platform: str
        ) -> tuple[str, str, datetime] | None:
            if (bridge := bridge_of(device_id)) is not None:
                return bridge
            if zha is not None and platform == ZHA_DOMAIN:
                return zha
            return None

        def placeholder_of(
            device_id: str, platform: str
        ) -> tuple[str, str, datetime] | None:
            # A device whose integration isn't set up: held behind its bridge,
            # or (0.7.2 review) behind ZHA that stopped running (its radio
            # away), like an offline bridge, when the Zigbee watch counts it
            # (seen running since Home Assistant started). Else it is said as
            # ever: an integration that can't start, or a leftover's nudge.
            if (bridge := bridge_of(device_id)) is not None:
                return bridge
            if zha is not None and platform == ZHA_DOMAIN and zha_counted:
                return zha
            return None

        def device_name(device_id: str, fallback: str) -> str:
            # 0.7.4: a child device with its device's name ("Power strip Left").
            return device_label(devices, device_id) or fallback

        # A device counts as unavailable when ALL its watched entities are.
        per_device: dict[str, list[State]] = {}
        platform_of: dict[str, str] = {}
        devices_waiting = False
        # 0.7.2 review (round 5): an integration failing before this start
        # not tried again yet: undecided, also once the start's hold is over.
        failing_waiting = False
        # Integrations that ran lately and keep failing to start: their
        # devices can't report, which is a problem, said as such.
        self.rearmed_entries |= rearm_entries(hass, self.snoozed_entries, now)
        self._track_integrations(now)
        # Per failing config entry: its devices and integration.
        stuck: dict[str, set[str]] = {}
        stuck_domain: dict[str, str] = {}
        # 0.6.5: one that hasn't run for a week (a leftover): the card's
        # gentle "still offline" nudge, never counted.
        leftover: dict[str, tuple[str, set[str]]] = {}
        # 0.6.5: only one that can't reach its device is counted here (as its
        # devices); a setup error, a sign-in or a cloud service is System
        # health's.
        unreachable: dict[str, bool] = {}

        def cant_reach(entry_id: str) -> bool:
            if entry_id not in unreachable:
                entry = hass.config_entries.async_get_entry(entry_id)
                unreachable[entry_id] = (
                    entry is not None
                    and entry.state in UNREACHABLE_STATES
                    and entry_state_key(hass, entry, entry_devices(hass, entry_id))
                    == ENTRY_UNREACHABLE
                )
            return unreachable[entry_id]

        for entity_id, (device_id, entry_id, platform) in self._entities.items():
            state = hass.states.get(entity_id)
            if not self._usable(entry_id, state):
                # Its integration still loading after a start: not reported
                # yet (never a leftover, never "fine").
                if self._starting(entry_id, now):
                    devices_waiting = True
                    failing_waiting |= self._failing_waiting(entry_id, now)
                elif (
                    # Ignored (for good or until it's back), or this device
                    # muted until it's back online (0.6.5).
                    str(entry_id) in self.snoozed_entries
                    or str(entry_id) in self.decisions.excluded_entries
                    or device_id in self.snoozed_devices
                ):
                    pass
                elif (down := placeholder_of(device_id, platform)) is not None:
                    # 0.7.1 QA: behind a Zigbee2MQTT bridge that can't speak
                    # for it (off, unavailable, unknown), also as a placeholder
                    # restored at a start (Zigbee2MQTT or its broker away):
                    # not checked, and said so, never left out silently.
                    skip(down, device_id)
                elif self._stuck(entry_id, now) and cant_reach(str(entry_id)):
                    stuck.setdefault(str(entry_id), set()).add(device_id)
                    stuck_domain[str(entry_id)] = platform
                elif self._leftover(entry_id, now) and cant_reach(str(entry_id)):
                    leftover.setdefault(str(entry_id), (platform, set()))[1].add(
                        device_id
                    )
                continue
            if (down := coordinator_of(device_id, platform)) is not None:
                skip(down, device_id)
                continue
            platform_of.setdefault(device_id, platform)
            bucket = per_device.setdefault(device_id, [])
            if state is not None:
                bucket.append(state)
        unavailable: list[tuple[datetime, str, str]] = []
        stuck_parts: list[str] = []
        stuck_count = 0
        items: list[ReportItem] = []
        item_of: dict[str, int] = {}
        self.media_left_out = []
        # Something that may yet turn out to be a problem (offline, but not
        # for long enough; a battery not reported yet).
        waiting = False
        # 0.7.1: what is online now, and since when the others are offline.
        online_now: set[str] = set()
        offline_now: dict[str, datetime] = {}
        for device_id, states in sorted(per_device.items()):
            if not states:
                continue
            # Judged as it is now: never held from the last count again.
            self._held_before.discard(device_id)
            offline = all(s.state in bad_states for s in states)
            if any(real_state(s) for s in states):
                online_now.add(device_id)
                if any(self.reported(s) for s in states):
                    missing.discard(device_id)
            if not offline:
                self._offline_before.pop(device_id, None)
            if device_id in self.snoozed_devices:
                # "Until it's back online": back for a while ends the snooze.
                if any(
                    s.state not in bad_states
                    and now - s.last_changed >= SNOOZE_BACK_FOR
                    for s in states
                ):
                    self.snoozed_devices.discard(device_id)
                    self.rearmed_devices.add(device_id)
                else:
                    continue
            hint = (
                media_hint(
                    devices.async_get(device_id),
                    (s.entity_id for s in states),
                    platform_of[device_id],
                )
                if offline
                else None
            )
            # The device's row in the report: its first entity that isn't
            # about people or places (those never get details).
            shown = next(
                (s for s in states if not is_sensitive(hass, s.entity_id)), None
            )
            name = device_name(device_id, device_id)
            since = max(s.last_changed for s in states)
            if offline:
                # 0.7.1: its offline clock goes on through a restart: offline
                # before it (kept), or online before it and missing since.
                if (kept := self._offline_before.get(device_id)) is not None:
                    since = min(since, kept)
                elif booted is not None and device_id in missing:
                    since = min(since, booted)
                if (away := self._held_offline.get(device_id)) is not None:
                    # 0.7.1 QA batch 10: offline before its coordinator went
                    # away and still offline now it's back: the same problem
                    # at once, never "offline, waiting" (a closed incident).
                    since = min(since, away[0])
                offline_now[device_id] = since
            if hint and self.ignore_media and device_id not in self.media_counted:
                # Probably switched off: not counted, but still listed (quietly).
                self.media_left_out.append((device_id, name, hint))
                if shown is not None:
                    items.append(
                        entity_item(
                            hass,
                            shown.entity_id,
                            kind=KIND_DEVICE,
                            ok=True,
                            name=name,
                            ha_state=shown,
                            state=shown.state,
                            since=since,
                            hint=hint,
                            quiet=True,
                        )
                    )
                continue
            # Online before the restart and not back yet: it may take up to
            # the restart grace (a sleepy sensor), never offline before that.
            gone = (
                offline
                and now - since >= self.unavailable_for
                and not (starting and device_id in missing)
            )
            waiting = waiting or (offline and not gone)
            if gone:
                unavailable.append((since, name, device_id))
            if shown is None:
                continue
            details: dict[str, Any] = {"state": shown.state, "since": since}
            if hint:
                details["hint"] = hint
            item_of[device_id] = len(items)
            items.append(
                entity_item(
                    hass,
                    shown.entity_id,
                    kind=KIND_DEVICE,
                    ok=not gone,
                    name=name,
                    ha_state=shown,
                    **(details if gone else {}),
                )
            )
        unavailable.sort()
        self.long_offline = self._long_offline(leftover, now)
        self.stuck = {}
        # TVs, speakers and consoles the switch doesn't count: listed quietly,
        # as when only they are offline (0.6.5).
        for entry_id, stuck_devices in list(stuck.items()):
            platform = stuck_domain[entry_id]
            for device_id in sorted(stuck_devices):
                device = devices.async_get(device_id)
                if (
                    device is None
                    or not self.ignore_media
                    or device_id in self.media_counted
                ):
                    continue
                entities = [
                    e.entity_id
                    for e in er.async_entries_for_device(er.async_get(hass), device_id)
                    if e.disabled_by is None
                ]
                if hint := media_hint(device, entities, platform):
                    stuck_devices.discard(device_id)
                    name = device_name(device_id, device_id)
                    self.media_left_out.append((device_id, name, hint))
                    items.append(
                        ReportItem(
                            kind=KIND_DEVICE,
                            ok=True,
                            name=name,
                            since=self._failing_since[entry_id],
                            device_id=device_id,
                            hint=hint,
                            quiet=True,
                        )
                    )
            if not stuck_devices:
                del stuck[entry_id]
        found_stuck = [
            StuckIntegration(
                stuck_domain[entry_id],
                integration_name(hass, stuck_domain[entry_id]),
                # 0.7.4: a node's child devices (its endpoints) count once.
                count_nodes(devices, stuck_devices),
                self._failing_since[entry_id],
                entry_id,
                self._entry_label(entry_id, stuck_domain[entry_id], stuck_devices),
                tuple(sorted(stuck_devices)),
            )
            for entry_id, stuck_devices in stuck.items()
        ]
        for failed in sorted(
            found_stuck, key=lambda i: (i.domain, i.label, i.entry_id)
        ):
            self.stuck[failed.key] = failed
            count = describe.plural(self.lang, "device", failed.count)
            # What to do about it, in the line itself: a move leaves the old
            # integration behind, a removed device its entry, and only the
            # owner can retire them.
            server = self._server_state(failed.domain, now)
            stuck_parts.append(
                # 0.7: Z-Wave JS that lost its server or stick reads like the
                # Zigbee coordinator does (an outage, never a move); 0.7.4:
                # Matter too, and either with its app running again says
                # Home Assistant tries again within 10 minutes.
                describe.text(
                    self.lang,
                    server[0],
                    integration=failed.name,
                    since=describe.text(
                        self.lang, "since", time=describe.format_time(failed.since, now)
                    ),
                    count=count,
                )
                if server
                else describe.text(
                    self.lang,
                    "entry_stuck",
                    integration=failed.name,
                    entry=failed.label,
                    since=describe.text(
                        self.lang, "since", time=describe.format_time(failed.since, now)
                    ),
                    count=count,
                )
                if failed.label
                else describe.text(
                    self.lang, "integration_stuck", integration=failed.name, count=count
                )
            )
            stuck_count += failed.count
            entry = hass.config_entries.async_get_entry(failed.entry_id)
            items.append(
                ReportItem(
                    kind=KIND_INTEGRATION,
                    ok=False,
                    name=f"{failed.name} · {failed.label}"
                    if failed.label
                    else failed.name,
                    state="down",
                    # 0.7.4: a hub that can't reach its server: how many
                    # devices can't report (the card counts them offline).
                    value=failed.count if server else None,
                    since=failed.since,
                    integration=failed.domain,
                    **(
                        entry_card_facts(
                            entry,
                            server[1] if server else ENTRY_UNREACHABLE,
                            entry_devices(hass, failed.entry_id),
                        )
                        if entry is not None
                        else {}
                    ),
                )
            )
        # 0.7.4: many Matter devices offline together: one line that says
        # where to look (before the abandoned grouping, which never takes
        # Matter's).
        self.matter = self._matter_group(
            unavailable, platform_of, per_device, offline_now
        )
        if self.matter is not None:
            group_name = self._matter_group_name(self.matter)
            in_group = set(self.matter.device_ids)
            for device_id in in_group:
                if (index := item_of.get(device_id)) is not None:
                    # One offline for less than the "gone after" time is in
                    # the group as offline too (see _matter_group).
                    items[index] = replace(
                        items[index],
                        group=group_name,
                        ok=False,
                        state=items[index].state or STATE_UNAVAILABLE,
                        since=items[index].since or offline_now[device_id],
                    )
            unavailable = [u for u in unavailable if u[2] not in in_group]
        abandoned = self._abandoned(unavailable, platform_of, per_device)
        if abandoned:
            grouped = {d: a for a in abandoned for d in a[1]}
            for device_id, (info, _) in grouped.items():
                if (index := item_of.get(device_id)) is not None:
                    items[index] = replace(items[index], group=info.name)
            unavailable = [u for u in unavailable if u[2] not in grouped]
        self.abandoned = {info.domain: info for info, _ in abandoned}

        # Each device a coordinator that can't speak hides: since when.
        hidden_since = {d: since for _, since, group in skipped.values() for d in group}

        def holds(device_id: str, low: bool) -> bool:
            # 0.7.1 review: a battery's last verdict held for a week at most
            # (as long as its level is remembered). 0.7.4: a low one for as
            # long as it's away, as an offline device (a battery that can't
            # report is still low: never OK after a week, never a new
            # incident when it's back still low).
            since = hidden_since.get(device_id)
            return since is not None and (low or now - since <= HELD_MAX)

        # 0.7.1 QA batch 10: a device offline before its coordinator went
        # away stays offline (its last verdict) until it can say otherwise:
        # the bridge going away never "fixes" it, nor reopens it when back.
        # 0.7.2 review: for as long as it's away (an offline device that
        # can't report is offline; never OK after a week).
        held_offline = {
            device_id: kept
            for device_id, kept in self._held_offline.items()
            if device_id in hidden_since and device_id not in self.snoozed_devices
        }
        # 0.7.1 review: also after a reload or a restart (held when the last
        # count was stored, offline since its kept stamp).
        for device_id in sorted(self._held_before - held_offline.keys()):
            if (
                device_id in hidden_since
                and device_id not in self.snoozed_devices
                and (stamp := self._offline_before.get(device_id)) is not None
            ):
                name = device_name(device_id, device_id)
                held_offline[device_id] = (
                    stamp,
                    name,
                    self._held_row(device_id, name, stamp),
                )
        for device_id, (since, name, row) in held_offline.items():
            unavailable.append((since, name, device_id))
            if row is not None:
                items.append(row)
        unavailable.sort()
        self._held_offline = {
            device_id: held_offline.get(device_id)
            or (
                since,
                name,
                items[item_of[device_id]] if device_id in item_of else None,
            )
            for since, name, device_id in unavailable
        }

        # Every low battery (the 0.5 reason), and the split for the report:
        # low ones (with a level or binary; 0.7.1 review: one list, so a
        # held one can't land in the wrong one), critical ones.
        low: list[str] = []
        low_only: list[str] = []
        critical: list[str] = []
        batteries = 0
        levels: dict[str, list[Any]] = self.memory.data.setdefault("batteries", {})
        remembered = False
        batteries_waiting = False
        batteries_stuck = False
        # 0.7.1 QA batch 10: batteries behind a coordinator that can't speak
        # for them, and how many of those have a verdict (held).
        hidden = 0
        hidden_judged = 0
        verdicts: dict[str, tuple[str | None, str, ReportItem]] = {}
        binary: dict[str, list[Any]] = self.memory.data.setdefault("binary", {})
        for entity_id, (device_id, entry_id) in self._batteries.items():
            hid = device_id in hidden_since
            hidden += hid
            if (
                hid
                and entity_id not in self.snoozed_batteries
                and (last := self._battery_verdicts.get(entity_id)) is not None
                and holds(device_id, last[0] is not None)
            ):
                # Its last verdict stands while nothing can read it: a low
                # battery stays the same problem (never closed by the bridge
                # going away, never a new incident when it's back).
                text, grade, row = verdicts[entity_id] = last
                if text is not None:
                    low.append(text)
                    (critical if grade == LEVEL_CRITICAL else low_only).append(text)
                items.append(row)
                batteries += 1
                hidden_judged += 1
                continue
            state = hass.states.get(entity_id)
            last_known = False
            if state is None or _no_battery_level(entity_id, state.state):
                # A sleepy sensor not reported since the restart: its last
                # known level, for a while. 0.7.1 QA: a level that isn't a
                # number ("nan", "inf") is no reading too, never "fine" (and
                # never remembered: it broke the whole evaluation). 0.7.1
                # review: a binary one behind a coordinator that can't speak:
                # its last state (also after a reload or a restart).
                known = (
                    binary.get(entity_id)
                    if hid and entity_id.startswith("binary_sensor.")
                    else levels.get(entity_id)
                )
                at = dt_util.parse_datetime(known[1]) if known else None
                if (
                    known is None
                    or at is None
                    or (
                        now - at > BATTERY_MEMORY_MAX
                        # 0.7.4: low when last read, behind a coordinator
                        # that can't speak: still low (also after a reload or
                        # a restart a week on).
                        and not (hid and self._known_low(entity_id, known[0]))
                    )
                ):
                    waiting = True
                    batteries_waiting = True
                    continue
                state = State(
                    entity_id, str(known[0]), state.attributes if state else {}
                )
                last_known = True
            # Behind a coordinator that can't speak: a placeholder restored at
            # a start too, read at its last known level as any other.
            if not hid and not self._usable(entry_id, state):
                if self._starting(entry_id, now):
                    # Its integration still loading after a start.
                    batteries_waiting = True
                    failing_waiting |= self._failing_waiting(entry_id, now)
                    continue
                if not self._lost(entry_id, now):
                    continue
                # Its integration ran lately and now fails: the last known
                # level, else unknown (never "fine" for a battery nobody can
                # read). A leftover's batteries are ignored.
                known = levels.get(entity_id)
                at = dt_util.parse_datetime(known[1]) if known else None
                if known is None or at is None or now - at > BATTERY_MEMORY_MAX:
                    batteries_stuck = True
                    continue
                state = State(
                    entity_id, str(known[0]), state.attributes if state else {}
                )
                last_known = True
            name = device_name(device_id, describe.entity_name(hass, entity_id))
            if entity_id in self.snoozed_batteries:
                # "Until the battery is replaced": well above the threshold
                # again (a binary one: no longer low).
                level = _level(state.state)
                replaced = (
                    # A binary one: no longer low for 2 hours (no flapping).
                    state.state == "off"
                    and now - state.last_changed >= BINARY_REPLACED_FOR
                    if entity_id.startswith("binary_sensor.")
                    else level is not None
                    and level > self.battery_threshold + BATTERY_REARM_MARGIN
                )
                if not replaced:
                    continue
                self.snoozed_batteries.discard(entity_id)
                self.rearmed_batteries.add(entity_id)
            safety = device_id in self.safety_devices
            batteries += 1
            if entity_id.startswith("binary_sensor."):
                # "Low or not", no percentage: low, or critical on a device a
                # Safety check watches (the contract's binary table).
                is_low = state.state == "on"
                grade = binary_battery_level(is_low, safety=safety)
                if is_low:
                    low.append(describe.text(self.lang, "battery_item_low", name=name))
                    (critical if grade == LEVEL_CRITICAL else low_only).append(low[-1])
                items.append(
                    entity_item(
                        hass,
                        entity_id,
                        kind=KIND_BATTERY,
                        ok=not is_low,
                        name=name,
                        ha_state=state,
                        state="low" if is_low else "ok",
                        level=grade,
                        safety=safety,
                    )
                )
                verdicts[entity_id] = (low[-1] if is_low else None, grade, items[-1])
                hidden_judged += hid
                # 0.7.1 review: its last state, kept as a level is (for when
                # its coordinator can't speak, also after a reload).
                seen = "on" if is_low else "off"
                known = binary.get(entity_id)
                at = dt_util.parse_datetime(known[1]) if known else None
                if (
                    not last_known
                    and not hid
                    and (
                        known is None
                        or at is None
                        or known[0] != seen
                        or now - at > BATTERY_MEMORY_REFRESH
                    )
                ):
                    binary[entity_id] = [seen, now.isoformat()]
                    remembered = True
                continue
            # A finite level by now: one that isn't a number ("nan", "error")
            # took the no-reading path above (its last known level, or none).
            value = float(state.state)
            known = levels.get(entity_id)
            at = dt_util.parse_datetime(known[1]) if known else None
            # A live level is confirmed now (refreshed twice a day, so a
            # steady battery stays remembered).
            # Never from behind a coordinator that can't speak (a stale value).
            if (
                not last_known
                and not hid
                and (
                    known is None
                    or at is None
                    or round(known[0]) != round(value)
                    or now - at > BATTERY_MEMORY_REFRESH
                )
            ):
                levels[entity_id] = [value, now.isoformat()]
                remembered = True
            pct = battery_pct(value)
            grade = battery_level(pct, safety, self.battery_limits)
            is_low = grade != LEVEL_OK
            if is_low:
                text = describe.text(
                    self.lang,
                    "battery_item",
                    name=name,
                    value=describe.format_number(round(value)),
                )
                low.append(text)
                (critical if grade == LEVEL_CRITICAL else low_only).append(text)
            items.append(
                entity_item(
                    hass,
                    entity_id,
                    kind=KIND_BATTERY,
                    ok=not is_low,
                    name=name,
                    ha_state=state,
                    value=round(value),
                    unit="%",
                    threshold=self.battery_threshold,
                    pct=pct,
                    level=grade,
                    safety=safety,
                )
            )
            verdicts[entity_id] = (low[-1] if is_low else None, grade, items[-1])
            hidden_judged += hid
        self._battery_verdicts = verdicts

        # Forget batteries no longer watched, and levels too old to use. 0.7.4:
        # not a low one's behind a coordinator that can't speak (it stays low
        # for as long as it's away, through a reload or a restart too).
        still_low = {
            entity_id
            for entity_id, (text, _, _) in verdicts.items()
            if text is not None and self._batteries[entity_id][0] in hidden_since
        }
        stores: tuple[dict[str, list[Any]], ...] = (levels, binary)
        for store in stores:
            for entity_id in list(store):
                at = dt_util.parse_datetime(store[entity_id][1])
                if entity_id not in still_low and (
                    entity_id not in self._batteries
                    or at is None
                    or now - at > BATTERY_MEMORY_MAX
                ):
                    del store[entity_id]
                    remembered = True
        if remembered:
            self.memory.save()
        parts: list[str] = []
        notes: list[str] = []
        not_checked: list[str] = []
        problems = len(unavailable) + len(low) + stuck_count
        parts.extend(stuck_parts)
        # 0.7.2: past its grace, the card says what it hides ("last known
        # state shown").
        coordinators = sorted(skipped.items(), key=lambda kv: (kv[1][0], kv[0]))
        self.zigbee_held = tuple(
            (coordinator_name, len(group))
            for _, (coordinator_name, since, group) in coordinators
            if now - since >= COORDINATOR_GRACE
        )
        # 0.7.2 QA: of how many in all ("Not checked: 6 of 7", never a green OK).
        self.zigbee_total = len(per_device) + sum(
            len(group) for _, (_, _, group) in coordinators
        )
        self.zigbee_checked = None
        # 0.7.2 QA final: coordinators no Zigbee watch speaks for, counting
        # towards this watch's own line ("… offline (since …), devices
        # unreachable"): (name, when it alerts).
        counting: list[tuple[str, datetime]] = []
        for key, (coordinator_name, since, group) in coordinators:
            note = describe.text(
                self.lang, "devices_skipped", name=coordinator_name, count=len(group)
            )
            not_checked.append(note)
            # 0.7.2 review: the Zigbee watch speaks for it unless it leaves
            # this coordinator out; then this line does, after its time.
            watched = self.coordinator_watched and key not in self._zigbee_excluded
            if watched or now - since < self.unavailable_for:
                waiting = True
                # Its devices are skipped at once; the note waits like the
                # Zigbee watch does (MQTT reconnecting at startup is no news).
                if now - since < COORDINATOR_GRACE:
                    continue
                notes.append(note)
                if not watched:
                    counting.append((coordinator_name, since + self.unavailable_for))
            else:
                problems += 1
                parts.append(
                    describe.text(
                        self.lang,
                        "coordinator_down_devices",
                        name=coordinator_name,
                        count=len(group),
                        since=describe.text(
                            self.lang, "since", time=describe.format_time(since, now)
                        ),
                    )
                )
                items.append(
                    ReportItem(
                        kind=KIND_COORDINATOR,
                        ok=False,
                        name=coordinator_name,
                        state="offline",
                        value=len(group),
                        since=since,
                        icon="mdi:zigbee",
                    )
                )
        if self.matter is not None:
            problems += 1
            matter = self.matter
            parts.append(
                describe.text(
                    self.lang,
                    "thread_devices_offline"
                    if matter.kind == GROUP_THREAD
                    else "matter_network_down",
                    since=describe.text(
                        self.lang, "since", time=describe.format_time(matter.since, now)
                    ),
                    count=describe.plural(self.lang, "device", matter.count),
                )
            )
            items.append(
                ReportItem(
                    kind=KIND_INTEGRATION,
                    ok=False,
                    name=self._matter_group_name(matter),
                    state="offline",
                    value=matter.count,
                    since=matter.since,
                    integration=MATTER_DOMAIN,
                    icon="mdi:devices",
                    # The card says where to look under the group's row.
                    hint=matter.kind,
                )
            )
        if unavailable:
            # "Hallway motion: offline · Shelly plug: offline · +2 more".
            parts.append(
                describe.join_problems(
                    self.lang,
                    [
                        describe.text(self.lang, "item_offline", name=name)
                        for _, name, _ in unavailable
                    ],
                )
            )
        for info, _ in abandoned:
            problems += 1
            parts.append(
                describe.text(
                    self.lang,
                    "integration_devices_offline",
                    name=info.name,
                    count=info.count,
                    since=describe.text(
                        self.lang, "since", time=describe.format_time(info.since, now)
                    ),
                )
            )
            items.append(
                ReportItem(
                    kind=KIND_INTEGRATION,
                    ok=False,
                    name=info.name,
                    state="offline",
                    value=info.count,
                    since=info.since,
                    integration=info.domain,
                    icon="mdi:devices",
                )
            )
        offline_parts = list(parts)
        if low:
            # "Hallway motion: 15 % · Front door: 12 %".
            parts.append(describe.join_problems(self.lang, sorted(low)))
        if not starting:
            # 0.7.1 review: what a coordinator that can't speak hides keeps its
            # offline stamp (a reload or a restart meanwhile still knows it),
            # and the held ones are marked so.
            stamps = self.memory.data.get("offline")
            for device_id in hidden_since:
                if (hold := self._held_offline.get(device_id)) is not None:
                    offline_now.setdefault(device_id, hold[0])
                elif isinstance(stamps, dict) and isinstance(
                    at := stamps.get(device_id), str
                ):
                    if (when := dt_util.parse_datetime(at)) is not None:
                        offline_now.setdefault(device_id, when)
                        # 0.7.1 review: and when its coordinator is back, its
                        # clock goes on from there (never 15 more minutes).
                        self._offline_before.setdefault(device_id, when)
            self._remember_online(online_now, offline_now, self._held_offline)
        waiting = waiting or devices_waiting or batteries_waiting
        # 0.7.1: also while a device online before the restart isn't back
        # (``back`` is known only then, and in the first minute).
        holding = (starting and (waiting or self.back is not None)) or failing_waiting
        self.split = DeviceSplit(
            offline=tuple(offline_parts),
            offline_problems=problems - len(low),
            notes=tuple(notes),
            devices=len(per_device),
            low=tuple(sorted(low_only)),
            critical=tuple(sorted(critical)),
            batteries=batteries,
            hold=holding,
            devices_hold=starting and (devices_waiting or self.back is not None),
            batteries_hold=(batteries_waiting and starting) or batteries_stuck,
            starting=starting,
            back=self.back if starting else None,
            # 0.7.1 QA batch 10: nothing checkable left, only what a
            # coordinator that can't speak hides: not checked, held.
            devices_held=bool(skipped) and not per_device,
            batteries_held=bool(hidden) and batteries == hidden_judged,
            not_checked=tuple(not_checked),
        )
        if parts:
            return WatchResult(False, ". ".join(parts + notes), problems, tuple(items))
        if holding:
            # Just restarted and devices are still coming back: no OK yet,
            # which would close an open incident only to reopen it.
            ends = (booted + self._start_hold) if booted is not None else None
            time = describe.format_time(ends, now)
            if self.back is None:
                reason = describe.text(
                    self.lang, "checking_devices_after_start", time=time
                )
            elif self.back[1]:
                reason = describe.text(
                    self.lang,
                    "checking_devices_back",
                    back=self.back[0],
                    total=self.back[1],
                    time=time,
                )
            else:
                # 0.7.1 QA: nothing to wait for (no device was online before):
                # "Checking after restart", never "Devices back: 0 of 0".
                reason = describe.checking_back(self.lang, self.back, BACK_DEVICES)
            return WatchResult(
                None,
                reason,
                0,
                tuple(items),
                pending=PENDING_STARTING,
                until=ends,
            )
        # 0.7.2 QA final: the only one to report a coordinator away (no Zigbee
        # watch for it): a grace until its line comes, so the card says
        # "Checking Zigbee2MQTT Bridge — offline, waiting 13 min" (grey, the
        # hero never "All good"), never a quiet "Not checked" that looks
        # covered elsewhere. WatchFor is told as before until then. 0.7.2
        # review (round 4): also when all it checks is behind it.
        grace = (
            Grace(
                describe.join_items(self.lang, [name for name, _ in counting]),
                describe.text(self.lang, "grace_offline"),
                min(until for _, until in counting),
            )
            if counting
            else None
        )
        held = self.split.devices_held or self.split.batteries_held
        # Never "0 devices online": nothing counted (yet) says no number (nor
        # "no low batteries" while they aren't checked).
        counted = (
            [
                describe.text(
                    self.lang,
                    "devices_online" if held else "devices_ok",
                    devices=describe.plural(self.lang, "device", len(per_device)),
                )
            ]
            if per_device
            else []
        )
        if held:
            # 0.7.1 QA batch 10: what is left to judge is all behind a Zigbee
            # coordinator that can't speak for it (its bridge away): not
            # checked, said at once and held, never "OK · Nothing to check"
            # (WatchFor would close an open incident, and open a new one when
            # the bridge is back). Past the grace (its note is said): "Not
            # checked" on the card, "Checking" within it.
            return WatchResult(
                None,
                ". ".join([*counted, *not_checked]),
                0,
                tuple(items),
                pending=PENDING_ZIGBEE_AWAY if notes else PENDING_ZIGBEE,
                grace=grace,
            )
        reason = ". ".join([*counted, *notes]) or describe.text(
            self.lang, "nothing_to_check"
        )
        if notes:
            self.zigbee_checked = ". ".join(counted)
        return WatchResult(True, reason, 0, tuple(items), grace=grace)


# A repair counts once it has been open this long (reloads raise and clear
# some within seconds).
REPAIR_GRACE: Final = timedelta(minutes=10)
# System health after a start (0.6.5): judged 5 minutes after Home Assistant
# reports it has started. Its retries (5, 10, 20, 40, 80 s) have tried several
# times by then; a big install that starts slowly gets more time by itself.
START_GRACE: Final = timedelta(minutes=5)


def _app_unknown(_slug: str, _now: datetime) -> bool | None:
    """No Supervisor to ask (or not wired): whether an app runs isn't known."""
    return None


def _covers_nothing(_: str) -> bool:
    """Device health off (or not told yet): it covers no integration."""
    return False


# "Restart required" (the Marketplace after an update, HACS, others) asks for
# a restart; nothing is broken.
RESTART_REQUIRED: Final = "restart_required"
# 0.7: the Supervisor's "reboot required" (settings that need a reboot): told
# as a line that doesn't count, as Home Assistant's own restart notice.
REBOOT_REQUIRED: Final = "issue_system_reboot_required"
# 0.7: the recorder stopped saving history: a problem once it lasts this long.
NOT_RECORDING_AFTER: Final = timedelta(minutes=10)
# 0.7: unexpected restarts this many within 24 hours are a warning.
RESTARTS_WARN_AT: Final = 2


def on_sd_card(hass: HomeAssistant) -> bool:
    """Home Assistant OS on a Raspberry Pi: its storage is an SD card (mostly).

    Container, Core, or a board that isn't a Pi: "storage".
    """
    if not is_hassio(hass):
        return False
    try:
        from homeassistant.components.hassio import (  # noqa: PLC0415
            get_os_info,
        )

        board = str((get_os_info(hass) or {}).get("board") or "")
    except Exception:  # noqa: BLE001 - the Supervisor not ready, or no such field
        return False
    return board.startswith("rpi")


def _no_restarts(_: datetime) -> list[datetime]:
    """Nobody keeps count (a preview, a test): no unexpected restarts."""
    return []


@dataclass(frozen=True, slots=True)
class HealthNews:
    """What one more System health source found (0.7.2): rows, lines, held back.

    ``held``: something is held back by the start grace (System health says
    it is checking until then, unless something else is a problem).
    """

    items: tuple[ReportItem, ...] = ()
    lines: tuple[str, ...] = ()
    held: bool = False
    # 0.7.4: bad but not reported yet by design (an app stopped for less
    # than its 20 minutes): System health is "checking" on the card, never OK.
    # For the card only, as WatchResult.grace: no news in itself.
    grace: Grace | None = field(default=None, compare=False)


# A source: (now, starting, language) → what it found.
type HealthSource = Callable[[datetime, bool, str], HealthNews]


def _restart_notice(issue: ir.IssueEntry) -> bool:
    return issue.translation_key == RESTART_REQUIRED or issue.issue_id.startswith(
        RESTART_REQUIRED
    )


class SystemHealthEvaluator(Evaluator):
    """System health: old pending updates, open repairs, failing integrations.

    After a start nothing counts until 5 minutes after Home Assistant says it
    has started (0.6.5); until then the watch says it is checking and when it
    judges (neither OK, which would close an open incident, nor a problem).
    Set up while Home Assistant already runs (a reload): no hold.
    """

    def __init__(
        self, hass: HomeAssistant, key: str, name: str, options: Mapping[str, Any]
    ) -> None:
        """Read thresholds from the options."""
        super().__init__(hass, key, name)
        self.update_age = timedelta(
            days=float(options.get(CONF_UPDATE_DAYS, DEFAULT_UPDATE_DAYS))
        )
        self.integration_grace = timedelta(
            minutes=float(
                options.get(
                    CONF_INTEGRATION_GRACE_MINUTES, DEFAULT_INTEGRATION_GRACE_MINUTES
                )
            )
        )
        self._failing_since: dict[str, datetime] = {}
        self.restart_grace = timedelta(
            minutes=float(
                options.get(CONF_RESTART_GRACE_MINUTES, DEFAULT_RESTART_GRACE_MINUTES)
            )
        )
        # Set up while Home Assistant starts (not a reload): judged START_GRACE
        # after it has started (when that is, the started event tells).
        self._starting_up = hass.state is not CoreState.running
        self._started_at: datetime | None = None
        # The user's decisions (0.6.5): integrations ignored for good or until
        # they load again, and devices ignored or not counted.
        self.decisions = EntryDecisions.from_options(options)
        self.snoozed_entries = dict(options.get(CONF_SNOOZED_ENTRIES) or {})
        # Snoozes that ended (loaded again, 24 h over); the manager drops them.
        self.rearmed_entries: set[str] = set()
        # Whether device health watches a config entry's devices (the
        # manager sets it). An integration that can't reach its device is
        # device health's only then; otherwise it counts here, as it did
        # before 0.6.5 (never nowhere).
        self.covers_entry: Callable[[str], bool] = _covers_nothing
        # 0.7.4: whether the Zigbee coordinator watch reports a ZHA entry down
        # right now (the manager sets it): then ZHA isn't named here too.
        self.zha_reported: Callable[[str], bool] = _covers_nothing
        # 0.7: the unexpected restarts of the last 24 hours (the manager's
        # RestartTracker) and since when the recorder hasn't been recording.
        self.recent_restarts: Callable[[datetime], list[datetime]] = _no_restarts
        self._not_recording_since: datetime | None = None
        # 0.7.2: error-log spikes and stopped add-ons (the manager's).
        self.sources: list[HealthSource] = []

    @property
    def failing_since(self) -> dict[str, datetime]:
        """Since when each integration has been failing (a quiet reload carries it)."""
        return self._failing_since

    @override
    def _clean_memory(self, data: dict[str, Any]) -> dict[str, Any]:
        updates = data.get("updates")
        return {
            "updates": {
                entity_id: {"version": entry["version"], "since": entry["since"]}
                for entity_id, entry in (
                    updates.items() if isinstance(updates, dict) else ()
                )
                if isinstance(entity_id, str)
                and isinstance(entry, dict)
                and isinstance(entry.get("version"), str)
                and isinstance(entry.get("since"), str)
                and dt_util.parse_datetime(entry["since"]) is not None
            }
        }

    @override
    async def _async_subscribe(self) -> None:
        self._unsubs.append(
            self.hass.bus.async_listen(
                ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, self._changed
            )
        )
        if self._starting_up:
            self._unsubs.append(
                # Not "once": a listener that fired can't be removed at stop.
                self.hass.bus.async_listen(
                    EVENT_HOMEASSISTANT_STARTED, self._ha_started
                )
            )

    @callback
    def _ha_started(self, _: Event[Any]) -> None:
        self.ha_started(dt_util.utcnow())
        self._changed()

    @callback
    def ha_started(self, at: datetime) -> None:
        """Home Assistant has started: judged START_GRACE later."""
        if self._starting_up and self._started_at is None:
            self._started_at = at

    def judged_from(self) -> datetime | None:
        """When the start grace ends (None: not known yet, or no grace)."""
        return self._started_at + START_GRACE if self._started_at else None

    def _start_hold(self, now: datetime) -> bool:
        """Still starting: Home Assistant not started yet, or within the grace."""
        if not self._starting_up:
            return False
        ends = self.judged_from()
        return ends is None or now < ends

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        parts: list[str] = []
        problems = 0
        items: list[ReportItem] = []

        # Just started: nothing counts until the start grace is over. Repairs
        # come back from storage before their integrations load and look
        # again, integrations retry, update entities restore (a planned
        # restart once opened a System health incident for a minute).
        starting = self._start_hold(now)
        # Something held back by the start grace (nothing at all: OK).
        held = False

        updates: list[str] = []
        # When each update first showed up: a restart resets last_changed,
        # so it is remembered (per version).
        first_seen: dict[str, dict[str, str]] = self.memory.data.setdefault(
            "updates", {}
        )
        live: set[str] = set()
        dirty = False
        for state in self.hass.states.async_all("update"):
            if state.state != "on":
                continue
            version = str(state.attributes.get("latest_version") or "")
            live.add(state.entity_id)
            first = state.last_changed
            known = first_seen.get(state.entity_id)
            if known and known.get("version") == version:
                since = dt_util.parse_datetime(known.get("since") or "")
                if since is not None and since < first:
                    first = since
            record = {"version": version, "since": first.isoformat()}
            if known != record:
                first_seen[state.entity_id] = record
                dirty = True
            if now - first < self.update_age:
                continue
            if starting:
                held = True
                continue
            title = str(
                state.attributes.get("title")
                or state.attributes.get("friendly_name")
                or state.entity_id
            )
            updates.append(
                describe.text(
                    self.lang, "update_item", name=title, version=version
                ).strip()
            )
            items.append(
                entity_item(
                    self.hass,
                    state.entity_id,
                    kind=KIND_UPDATE,
                    ok=False,
                    name=title,
                    ha_state=state,
                    state=version or None,
                    since=first,
                )
            )
        for gone in set(first_seen) - live:
            del first_seen[gone]
            dirty = True
        if dirty:
            self.memory.save()
        if updates:
            problems += len(updates)
            parts.append(
                describe.text(
                    self.lang,
                    "updates_pending",
                    days=describe.plural(self.lang, "day", self.update_age.days),
                    items=describe.join_items(self.lang, sorted(updates)),
                )
            )

        repairs: list[str] = []
        for issue in ir.async_get(self.hass).issues.values():
            if not issue.active or issue.dismissed_version is not None:
                continue
            if issue.domain == DOMAIN or _restart_notice(issue):
                continue
            if issue.domain == "hassio" and issue.translation_key == REBOOT_REQUIRED:
                # Listed, never counted (like Home Assistant's own notice).
                items.append(
                    ReportItem(
                        kind=KIND_REPAIR,
                        ok=True,
                        name=integration_name(self.hass, "hassio"),
                        id=issue.issue_id,
                        state=describe.text(self.lang, "reboot_required"),
                        icon="mdi:restart",
                        integration="hassio",
                        quiet=True,
                    )
                )
                continue
            if starting:
                # Also one from before the restart (its "created" is old).
                held = True
                continue
            counts_from = issue.created + REPAIR_GRACE
            if now < counts_from:
                continue
            domain = issue.issue_domain or issue.domain
            repairs.append(domain)
            items.append(
                ReportItem(
                    kind=KIND_REPAIR,
                    ok=False,
                    name=integration_name(self.hass, domain),
                    id=issue.issue_id,
                    state=str(issue.severity) if issue.severity else None,
                    icon="mdi:tools",
                    integration=domain,
                )
            )
        if repairs:
            problems += len(repairs)
            counted = sorted({f"{d} ×{repairs.count(d)}" for d in set(repairs)})
            parts.append(
                describe.text(
                    self.lang,
                    "repairs_open",
                    count=len(repairs),
                    items=describe.join_items(self.lang, counted),
                )
            )

        failing: list[str] = []
        seen: set[str] = set()
        self.rearmed_entries |= rearm_entries(self.hass, self.snoozed_entries, now)
        for entry in self.hass.config_entries.async_entries():
            if entry.disabled_by is not None or entry.domain == DOMAIN:
                continue
            if entry.state not in FAILING_STATES:
                continue
            devices = entry_devices(self.hass, entry.entry_id)
            why = entry_state_key(self.hass, entry, devices)
            if (
                # A device it can't reach: Device health's "Devices offline"
                # (its delay, its Ignore, its "still offline" nudge), never an
                # integration problem here - when device health watches it.
                (why == ENTRY_UNREACHABLE and self.covers_entry(entry.entry_id))
                or entry.entry_id in self.snoozed_entries
                or entry_left_out(self.hass, entry, devices, self.decisions)
            ):
                continue
            seen.add(entry.entry_id)
            since = self._failing_since.setdefault(entry.entry_id, now)
            if entry.domain == ZHA_DOMAIN and self.zha_reported(entry.entry_id):
                # 0.7.4: a ZHA the Zigbee coordinator watch reports down is
                # its incident, never a second one here (one lost radio). Its
                # clock goes on: with that watch off it counts from then.
                continue
            if now - since < self.integration_grace or starting:
                held = held or starting
                continue
            state_key = (
                "state_reauth" if why == ENTRY_REAUTH else f"state_{entry.state.value}"
            )
            name = integration_name(self.hass, entry.domain)
            state_text = describe.text(self.lang, state_key)
            failing.append(
                describe.text(
                    self.lang, "integration_item", name=name, state=state_text
                )
            )
            items.append(
                ReportItem(
                    kind=KIND_INTEGRATION,
                    ok=False,
                    name=name,
                    state=state_text,
                    since=since,
                    icon="mdi:puzzle-remove",
                    integration=entry.domain,
                    **entry_card_facts(entry, why, devices),
                )
            )
        for entry_id in set(self._failing_since) - seen:
            del self._failing_since[entry_id]
        if failing:
            problems += len(failing)
            parts.append(
                describe.text(
                    self.lang,
                    "integrations_failing",
                    items=describe.join_items(self.lang, sorted(failing)),
                )
            )
        if (recorder := self._recorder(now, starting)) is not None:
            problems += 1
            parts.append(describe.text(self.lang, "recorder_stopped"))
            items.append(recorder)
        restarts = self.recent_restarts(now)
        if len(restarts) >= RESTARTS_WARN_AT:
            if starting:
                held = True
            else:
                problems += 1
                # "SD card" only where it is one (HA OS on a Raspberry Pi).
                sd = "_sd" if on_sd_card(self.hass) else ""
                parts.append(
                    describe.plural(
                        self.lang, f"restarts_unexpected{sd}", len(restarts)
                    )
                )
                items.append(
                    ReportItem(
                        kind=KIND_RESTARTS,
                        ok=False,
                        name="Home Assistant",
                        state=describe.plural(
                            self.lang, "restarts_item", len(restarts)
                        ),
                        since=min(restarts),
                        # The card counts them ("2 unexpected restarts today").
                        value=len(restarts),
                        icon="mdi:restart-alert",
                        detail=describe.text(self.lang, f"restarts_hint{sd}"),
                    )
                )
        grace: Grace | None = None
        for source in self.sources:
            news = source(now, starting, self.lang)
            held = held or news.held
            problems += len(news.items)
            parts.extend(news.lines)
            items.extend(news.items)
            grace = grace or news.grace
        if parts:
            return WatchResult(False, ". ".join(parts), problems, tuple(items))
        if held:
            # Never a bare "unknown": what it does, and until when.
            ends = self.judged_from()
            return WatchResult(
                None,
                describe.text(
                    self.lang,
                    "checking_after_start",
                    time=describe.format_time(ends, now),
                )
                if ends
                else describe.text(self.lang, "checking_ha_starting"),
                pending=PENDING_STARTING,
                until=ends,
            )
        # 0.7.4: OK to WatchFor, but an app counting towards its report: the
        # card says "checking" and what it waits for (it said "OK" while an
        # app that should start at boot was stopped for 20 minutes).
        return WatchResult(
            True, describe.text(self.lang, "system_ok"), items=tuple(items), grace=grace
        )

    def _recorder(self, now: datetime, starting: bool) -> ReportItem | None:
        """The recorder stopped saving history for 10 minutes (0.7).

        Not while Home Assistant starts or the database is migrated (it
        doesn't record then on purpose), nor without a recorder at all.
        """
        recording = True
        if "recorder" in self.hass.config.components and not starting:
            try:
                from homeassistant.components.recorder import (  # noqa: PLC0415
                    get_instance,
                )
                from homeassistant.components.recorder.util import (  # noqa: PLC0415
                    async_migration_in_progress,
                )

                recording = async_migration_in_progress(self.hass) or bool(
                    get_instance(self.hass).recording
                )
            except Exception:  # noqa: BLE001 - recorder not set up (yet)
                recording = True
        if recording:
            self._not_recording_since = None
            return None
        since = self._not_recording_since = self._not_recording_since or now
        if now - since < NOT_RECORDING_AFTER:
            return None
        return ReportItem(
            kind=KIND_INTEGRATION,
            ok=False,
            name=integration_name(self.hass, "recorder"),
            state=describe.text(self.lang, "recorder_not_recording"),
            since=since,
            icon="mdi:database-off",
            integration="recorder",
        )


class ZigbeeEvaluator(Evaluator):
    """Zigbee coordinator: a Zigbee2MQTT bridge or ZHA stopped working.

    One alert for the whole Zigbee network instead of "N devices offline".
    A ZHA entry counts only after it ran at least once since Home Assistant
    started: an entry that never loads is usually a leftover (the radio
    moved to Zigbee2MQTT); System health still reports it. 0.7.2 review: or
    when this watch saw it go and it hasn't run since: kept across restarts
    until it runs again, or until it is left out of this watch (or gone), so
    a real leftover this watch once saw go stays reported until then.
    0.7.3 review: or one this watch saw running on this install before (kept
    across restarts, ``zha_ran``) that doesn't come back after a start: a
    radio lost in an update is down, never a leftover's grey "Not running".
    """

    def __init__(
        self, hass: HomeAssistant, key: str, name: str, options: Mapping[str, Any]
    ) -> None:
        """Read which coordinators are left out."""
        super().__init__(hass, key, name)
        self.excluded = set(options.get(CONF_COORDINATORS_EXCLUDED) or [])
        self._coordinators: list[ZigbeeCoordinator] = []
        self._none_selected = False
        self._dirty = True
        self._down_since: dict[str, datetime] = {}
        # 0.7.3 review: the ZHA coordinators seen running on this install.
        self._ran_ever: set[str] = set()
        # Those of them not back at this start (on the shared ZHA-down record).
        self._start_down: set[str] = set()
        self._state_unsub: CALLBACK_TYPE | None = None
        # Since when the home has told WatchFor of this problem (QA final).
        self.problem_since: Callable[[], datetime | None] = lambda: None
        # 0.7.1: set up while Home Assistant starts (the manager sets both):
        # the start's hold ends once every coordinator that ran before is up.
        self.booted_at: datetime | None = None
        self.hold_until: datetime | None = None
        self._down_before: set[str] = set()
        # 0.7.4: the ZHA entries its last verdict says are down (a problem,
        # past the grace or a repair): System health doesn't name them too.
        self.zha_down: frozenset[str] = frozenset()

    @override
    def _clean_memory(self, data: dict[str, Any]) -> dict[str, Any]:
        """Since when each coordinator has been down (0.7 QA: kept across restarts).

        0.7.2 QA final: turned on just now, none: its first verdict is what
        each coordinator says now (one online now is fine at once, one down
        gets its grace from when its state says it went). 0.7.2 review (round
        7): but a ZHA still down keeps its time.
        """
        down = data.get("down_since")
        if self.fresh and down:
            # 0.7.2 review (round 7): but a ZHA still down (nothing else
            # remembers it ran after a restart): down since then.
            down = zha_still_down_in(self.hass, down)
            self.memory.save()
        self._down_since = {
            str(key): when
            for key, raw in (down.items() if isinstance(down, dict) else ())
            if (when := dt_util.parse_datetime(str(raw))) is not None
        }
        self._down_before = set(self._down_since)
        # 0.7.2 review (round 2): a ZHA down before the restart still counts.
        note_zha_down(self.hass, self._down_since)
        # 0.7.3 review: the ZHA coordinators it saw running on this install
        # (none saved, as from an earlier version: none, so no alert). Turned
        # on just now in a running Home Assistant: none either (from before it
        # was off, maybe long ago: never an alert at once).
        ran = data.get("zha_ran")
        self._ran_ever = (
            {key for key in ran if isinstance(key, str) and key not in self.excluded}
            if isinstance(ran, list) and not self.fresh
            else set()
        )
        # Review round 2: one that hasn't run since Home Assistant started is
        # down from the start, in the shared record, before anything is
        # judged: Device health holds its devices behind it (never "ZHA isn't
        # running … disable or delete it" at the end of the start's hold), and
        # this watch says it's down once the hold is over (0.7.2's ZHA down;
        # within the hold it waits, see evaluate).
        ran_now = self.hass.data.get(ZHA_RAN, {})
        since = self.booted_at or dt_util.utcnow()
        self._start_down = {
            key
            for key in self._ran_ever
            if key not in ran_now and zha_still_down(self.hass, key)
        }
        note_zha_down(self.hass, dict.fromkeys(self._start_down, since))
        return {
            "down_since": {k: v.isoformat() for k, v in self._down_since.items()},
            **({"zha_ran": sorted(self._ran_ever)} if self._ran_ever else {}),
        }

    def _note_ran(self, key: str) -> None:
        """A ZHA coordinator seen running: kept for the next start (0.7.3 review)."""
        if key not in self._ran_ever:
            self._ran_ever.add(key)
            self.memory.data["zha_ran"] = sorted(self._ran_ever)
            self.memory.save()

    @override
    def forget_down(self) -> set[str]:
        # 0.7.3 review: turned off, it forgets which ZHA it saw running.
        self._ran_ever.clear()
        if self.memory.data.pop("zha_ran", None) is not None:
            self.memory.save()
        before = self.memory.data.get("down_since") or {}
        down = before | {k: v.isoformat() for k, v in self._down_since.items()}
        self._down_since.clear()
        # 0.7.2 review (round 7): a ZHA still down stays, for when it's on again.
        kept = zha_still_down_in(self.hass, down)
        if before != kept:
            self.memory.data["down_since"] = kept
            self.memory.save()
        return set(down)

    @override
    def inputs_back(self, now: datetime) -> tuple[int, int] | None:
        """The coordinators up before the restart, and how many are up again (0.7.1)."""
        inputs = [c for c in self.coordinators if c.key not in self._down_before]
        back = sum(1 for c in inputs if coordinator_status(self.hass, c).online is True)
        return back, len(inputs)

    def _remember_down(self, keep: set[str] | frozenset[str] = frozenset()) -> None:
        """Keep the coordinators down for the next start; those back go (``keep``: from this watch only)."""
        stored = {k: v.isoformat() for k, v in self._down_since.items()}
        before = self.memory.data.get("down_since") or {}
        note_zha_down(self.hass, self._down_since, set(before) - set(stored) - keep)
        if before != stored:
            self.memory.data["down_since"] = stored
            self.memory.save()

    @override
    async def _async_subscribe(self) -> None:
        @callback
        def mark_dirty(_: Event[Any]) -> None:
            self._dirty = True

        self._unsubs.append(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, mark_dirty)
        )
        self._unsubs.append(
            self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, mark_dirty)
        )
        self._rebuild()

    @override
    @callback
    def stop(self) -> None:
        if self._state_unsub is not None:
            self._state_unsub()
            self._state_unsub = None
        super().stop()

    def _rebuild(self) -> None:
        found = async_find_coordinators(self.hass)
        self._coordinators = [c for c in found if c.key not in self.excluded]
        # Every one there is left out (0.7.2 QA): nothing is watched.
        self._none_selected = bool(found) and not self._coordinators
        # 0.7.2 review (round 3): a coordinator left out of this watch, or no
        # longer there, is no longer kept as down: its record would make ZHA
        # count again after every restart (Device health saying "ZHA offline
        # since <weeks ago>" at once on a boot-time retry).
        # Round 5: one left out (still in Home Assistant) stays in the shared
        # record: Device health may report it now, and it did run; only one
        # no longer there goes from it too.
        covered = {c.key for c in self._coordinators}
        # 0.7.3 review: one left out, or no longer there, is no longer known
        # to have run (taken back in later, it starts as never run).
        if self._ran_ever - covered:
            self._ran_ever &= covered
            self.memory.data["zha_ran"] = sorted(self._ran_ever)
            self.memory.save()
        if stale := [k for k in self._down_since if k not in covered]:
            for key in stale:
                del self._down_since[key]
            self._remember_down(keep={c.key for c in found})
        if self._state_unsub is not None:
            self._state_unsub()
            self._state_unsub = None
        if ids := [c.entity_id for c in self._coordinators if c.entity_id]:
            self._state_unsub = async_track_state_change_event(
                self.hass, ids, self._changed
            )
        self._dirty = False

    @property
    def coordinators(self) -> list[ZigbeeCoordinator]:
        """Coordinators this watch covers right now."""
        if self._dirty:
            self._rebuild()
        return self._coordinators

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        self.zha_down = frozenset()
        holding = (
            self.booted_at is not None
            and self.hold_until is not None
            and self.start_hold(now, self.booted_at, self.hold_until)
        )
        coordinators = self.coordinators
        if not coordinators and self._none_selected:
            return WatchResult(
                None,
                describe.text(self.lang, "zigbee_none_selected"),
                silent=True,
                pending=PENDING_NONE_SELECTED,
            )
        if not coordinators:
            return WatchResult(False, describe.text(self.lang, "zigbee_none"), 1)
        problems: list[str] = []
        running: list[str] = []
        # 0.7.1 QA: down, inside the grace: not yet a problem, never "Online".
        grace: list[str] = []
        grace_names: list[str] = []
        grace_until: datetime | None = None
        items: list[ReportItem] = []
        zha_down: set[str] = set()

        def item(ok: bool, state: str, since: datetime | None = None) -> None:
            if not ok and coordinator.kind == KIND_ZHA and coordinator.config_entry_id:
                zha_down.add(coordinator.config_entry_id)
            items.append(
                ReportItem(
                    kind=KIND_COORDINATOR,
                    ok=ok,
                    name=coordinator.name,
                    id=coordinator.entity_id,
                    state=state,
                    since=since,
                    icon="mdi:zigbee",
                    integration="mqtt" if coordinator.kind == KIND_Z2M else ZHA_DOMAIN,
                )
            )

        for coordinator in coordinators:
            status = coordinator_status(self.hass, coordinator)
            if coordinator.kind == KIND_ZHA and zha_ran(self.hass, coordinator):
                # 0.7.3 review: kept for the next start (counted from it).
                self._note_ran(coordinator.key)
            elif coordinator.kind == KIND_ZHA:
                # 0.7.2 review: seen running since Home Assistant started, as
                # Device health and the watches count it (kept through a
                # reload of this home).
                continue
            if (
                holding
                and status.online is False
                and status.detail != REPAIR
                and coordinator.key in self._start_down
                and coordinator.key not in self.hass.data.get(ZHA_RAN, {})
            ):
                # 0.7.3 stage QA: one that ran before the restart and isn't
                # back yet may still be starting (a big mesh, a slow radio):
                # within the start's hold it waits, as before; down since the
                # start once the hold is over (never 2 min after the start).
                continue
            if status.online is None:
                continue
            if status.online:
                if self._down_since.pop(coordinator.key, None) is not None:
                    self._remember_down()
                running.append(coordinator.name)
                item(True, status.detail)
                continue
            if status.detail == REPAIR:
                # ZHA itself says something is wrong: no grace time.
                problems.append(
                    describe.text(self.lang, "zigbee_repair", name=coordinator.name)
                )
                item(False, status.detail)
                continue
            # Since when it has been down, also across a restart (its state
            # changed at the start, it didn't come back).
            if coordinator.key not in self._down_since:
                # The home's own record of the problem (kept through a restart
                # and the start's hold) when older: never "since <restart>".
                first = status.since or now
                if (kept := self.problem_since()) is not None and kept < first:
                    first = kept
                self._down_since[coordinator.key] = first
                self._remember_down()
            since = self._down_since[coordinator.key]
            if now - since < COORDINATOR_GRACE:
                # Not alerted yet (a blip, a restart of Zigbee2MQTT), but said:
                # "Zigbee2MQTT Bridge offline — waiting 2 min before alerting".
                grace.append(
                    describe.text(
                        self.lang,
                        "zigbee_grace",
                        name=coordinator.name,
                        minutes=int(COORDINATOR_GRACE.total_seconds() // 60),
                    )
                )
                grace_names.append(coordinator.name)
                ends = since + COORDINATOR_GRACE
                grace_until = ends if grace_until is None else min(grace_until, ends)
                item(True, status.detail, since)
                continue
            item(False, status.detail, since)
            problems.append(
                describe.text(
                    self.lang,
                    f"zigbee_{status.detail}",
                    name=coordinator.name,
                    since=describe.text(
                        self.lang, "since", time=describe.format_time(since, now)
                    ),
                )
            )
        self.zha_down = frozenset(zha_down)
        if problems:
            return WatchResult(False, ". ".join(problems), len(problems), tuple(items))
        if not running and not grace:
            # 0.7.3: a ZHA that hasn't run since the start, once the start's
            # hold is over (or at once when Home Assistant was already
            # running): said as that, never "Waiting…" for ever.
            # 0.7.3 review: one name once ("ZHA", never "ZHA and ZHA").
            unseen = list(
                dict.fromkeys(
                    c.name
                    for c in coordinators
                    if c.kind == KIND_ZHA and not zha_ran(self.hass, c)
                )
            )
            if unseen and (self.hold_until is None or now >= self.hold_until):
                return WatchResult(
                    None,
                    describe.text(
                        self.lang,
                        "zigbee_not_run",
                        names=describe.join_items(self.lang, unseen),
                    ),
                    pending=PENDING_ZHA_NOT_RUN,
                )
            return WatchResult(
                None,
                describe.text(self.lang, "zigbee_waiting"),
                pending=PENDING_ZIGBEE,
            )
        online = (
            [
                describe.text(
                    self.lang,
                    "zigbee_ok",
                    names=describe.join_items(self.lang, running),
                )
            ]
            if running
            else []
        )
        return WatchResult(
            True,
            ". ".join([*grace, *online]),
            0,
            tuple(items),
            grace=Grace(
                describe.join_items(self.lang, grace_names),
                describe.text(self.lang, "grace_offline"),
                grace_until,
            )
            if grace_until is not None
            else None,
        )


def integration_name(hass: HomeAssistant, domain: str) -> str:
    """Return the integration's product name.

    Never the entry title: it often holds an e-mail address or a username.
    """
    try:
        return async_get_loaded_integration(hass, domain).name
    except IntegrationNotLoaded:
        return domain


# ---------------------------------------------------------------------- custom


@dataclass(frozen=True, slots=True)
class WatchSpec:
    """A custom watch as stored in the config entry options."""

    id: str
    name: str
    target: Mapping[str, Any]
    condition: str
    value: str = ""
    attribute: str = ""
    for_minutes: float = 0
    stale_hours: float = 24
    stale_basis: str = "last_reported"
    deadline: str = "07:00"
    trigger: str = TRIGGER_STATE
    event_type: str = ""
    integration: str = ""
    severity: str = "warning"
    # 0.5.0: when every sensor is gone: "" (the integration's setting),
    # critical, warning or notify.
    gone_action: str = ""
    # Waiting for a sensor: nothing to check, the monitor paused (history
    # kept); ``waiting_for`` remembers the sensors it waits to replace
    # ({"entity_id", "name", "domain", "device_class", "hardware", ...}).
    waiting: bool = False
    waiting_for: tuple[Mapping[str, Any], ...] = ()
    # When it started waiting (ISO), for "Ignored & paused".
    waiting_since: str = ""
    # Home Assistant made it wait (every sensor gone, "notification only",
    # or its incident resolved in WatchFor), not the person: Repairs asks.
    waiting_auto: bool = False
    # 0.6.0: the alerting row it belongs to in WatchFor ("safety" for leak,
    # smoke and door suggestions); "" = derived from what it watches.
    group: str = ""
    # 0.6.0: its check's key in a WatchFor home, given once: a Safety preset
    # key (leak, smoke_gas_co, door_window) for the first watch of a kind,
    # else ``watch_<id>``; "" = not given yet.
    check_key: str = ""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> WatchSpec:
        """Build from stored options (tolerant to missing keys)."""
        return cls(
            id=str(data["id"]),
            name=str(data.get("name") or "Watch"),
            target=dict(data.get("target") or {}),
            condition=str(data.get("condition") or CONDITION_UNAVAILABLE),
            value=str(data.get("value") or ""),
            attribute=str(data.get("attribute") or ""),
            for_minutes=float(data.get("for_minutes") or 0),
            stale_hours=float(data.get("stale_hours") or 24),
            stale_basis=str(data.get("stale_basis") or "last_reported"),
            deadline=str(data.get("deadline") or "07:00")[:5],
            trigger=str(data.get("trigger") or TRIGGER_STATE),
            event_type=str(data.get("event_type") or ""),
            integration=str(data.get("integration") or ""),
            severity=str(data.get("severity") or "warning"),
            gone_action=str(data.get("gone_action") or ""),
            waiting=bool(data.get("waiting")),
            waiting_since=str(data.get("waiting_since") or ""),
            waiting_auto=bool(data.get("waiting_auto")),
            group=str(data.get("group") or ""),
            check_key=str(data.get("check_key") or ""),
            waiting_for=tuple(
                dict(item)
                for item in data.get("waiting_for") or []
                if isinstance(item, Mapping) and item.get("entity_id")
            ),
        )

    @property
    def key(self) -> str:
        """Heartbeat key in the entry data."""
        return f"watch_{self.id}"

    @property
    def is_schedule(self) -> bool:
        """Return True for 'must happen by T' watches (cron heartbeat)."""
        return self.condition == CONDITION_HAPPENS_BY

    def cron_expression(self) -> str:
        """Daily cron expression for the deadline (minute hour * * *)."""
        hour, _, minute = self.deadline.partition(":")
        return f"{int(minute or 0)} {int(hour)} * * *"


def has_target(target: Mapping[str, Any]) -> bool:
    """Return True when the target selects anything."""
    return any(
        target.get(key)
        for key in ("entity_id", "device_id", "area_id", "floor_id", "label_id")
    )


GROUP_KEYS: Final = ("area_id", "floor_id", "device_id", "label_id")


def _as_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value or []]


def covers_more(target: Mapping[str, Any], integration: str = "") -> bool:
    """The watch covers areas, floors, devices, labels or an integration."""
    return bool(integration) or any(target.get(key) for key in GROUP_KEYS)


def target_places(
    hass: HomeAssistant, target: Mapping[str, Any], integration: str = ""
) -> list[str]:
    """The names of the areas, floors, devices, labels and integration a watch covers."""
    from homeassistant.helpers import (  # noqa: PLC0415
        area_registry as ar,
        floor_registry as fr,
        label_registry as lr,
    )

    names: list[str] = []
    areas, floors = ar.async_get(hass), fr.async_get(hass)
    devices, labels = dr.async_get(hass), lr.async_get(hass)
    for area_id in _as_list(target.get("area_id")):
        area = areas.async_get_area(area_id)
        names.append(area.name if area else area_id)
    for floor_id in _as_list(target.get("floor_id")):
        floor = floors.async_get_floor(floor_id)
        names.append(floor.name if floor else floor_id)
    for device_id in _as_list(target.get("device_id")):
        device = devices.async_get(device_id)
        names.append(
            (device.name_by_user or device.name or device_id) if device else device_id
        )
    for label_id in _as_list(target.get("label_id")):
        label = labels.async_get_label(label_id)
        names.append(label.name if label else label_id)
    if integration:
        names.append(integration_name(hass, integration))
    return names


# People, phones and places: never pulled in through an area, label, device or
# integration, and their location never leaves the house.
SENSITIVE_DOMAINS: Final = frozenset({"person", "device_tracker", "zone"})
LOCATION_ATTRIBUTES: Final = frozenset(
    {
        "latitude",
        "longitude",
        "gps_accuracy",
        "altitude",
        "location",
        "address",
        "street",
        "street_number",
        "postal_code",
        "city",
        "country",
        "locality",
        "sub_locality",
        "administrative_area",
        "location_name",
        "geocoded_location",
    }
)


def is_sensitive(hass: HomeAssistant, entity_id: str) -> bool:
    """Return True for people, trackers, zones and location sensors."""
    domain = entity_id.partition(".")[0]
    if domain in SENSITIVE_DOMAINS:
        return True
    if domain != "sensor":
        return False
    if "geocoded_location" in entity_id or entity_id.endswith("_location"):
        return True
    entry = er.async_get(hass).async_get(entity_id)
    if (
        entry is not None
        and isinstance(entry.unique_id, str)
        and entry.unique_id.endswith("geocoded_location")
    ):
        return True
    state = hass.states.get(entity_id)
    return state is not None and bool({"latitude", "longitude"} & set(state.attributes))


def explicit_entities(target: Mapping[str, Any]) -> set[str]:
    """Entities picked one by one in a target."""
    value = target.get("entity_id")
    if isinstance(value, str):
        return {value}
    return {str(item) for item in value or []}


def drop_sensitive(
    hass: HomeAssistant, ids: set[str], target: Mapping[str, Any]
) -> set[str]:
    """Keep sensitive entities only when they were picked individually."""
    explicit = explicit_entities(target)
    return {i for i in ids if i in explicit or not is_sensitive(hass, i)}


def watch_has_sensitive(hass: HomeAssistant, spec: WatchSpec) -> bool:
    """Return True when a watch includes a person, phone or location."""
    return spec.attribute.casefold() in LOCATION_ATTRIBUTES or any(
        is_sensitive(hass, entity_id) for entity_id in explicit_entities(spec.target)
    )


def resolve_entities(
    hass: HomeAssistant, target: Mapping[str, Any], integration: str = ""
) -> set[str]:
    """Expand a target (and optional integration filter) to entity ids now."""
    from homeassistant.helpers.target import (  # noqa: PLC0415
        TargetSelection,
        async_extract_referenced_entity_ids,
    )

    ids: set[str] = set()
    if has_target(target):
        selected = async_extract_referenced_entity_ids(
            hass,
            TargetSelection(dict(target)),
            expand_group=False,
            primary_entities_only=False,
        )
        ids = selected.referenced | selected.indirectly_referenced
    if integration:
        registry = er.async_get(hass)
        platform_ids = {
            entry.entity_id
            for entry in registry.entities.values()
            if entry.platform == integration and entry.disabled_by is None
        }
        ids = (ids & platform_ids) if has_target(target) else platform_ids
    return drop_sensitive(hass, ids, target)


_PRESET_ICONS: Final = {
    "alive": "ha",
    "backups": "backup",
    "device_health": "devices",
    "system_health": "system",
    "zigbee": "zigbee",
}
_CLASS_ICONS: Final = {
    "moisture": "leak",
    "smoke": "smoke",
    "gas": "smoke",
    "carbon_monoxide": "smoke",
    "safety": "smoke",
    "door": "door",
    "window": "door",
    "opening": "door",
    "garage_door": "door",
    "garage": "door",
    "temperature": "temperature",
    "battery": "battery",
}


def watch_icon(hass: HomeAssistant, key: str, spec: WatchSpec | None) -> str:
    """Icon hint for the card: ha, backup, devices, system, zigbee, leak, …"""
    if spec is None:
        return _PRESET_ICONS.get(key, "custom")
    if spec.is_schedule:
        return "schedule"
    registry = er.async_get(hass)
    for entity_id in sorted(resolve_entities(hass, spec.target, spec.integration)):
        entry = registry.async_get(entity_id)
        state = hass.states.get(entity_id)
        device_class = (
            (entry.device_class or entry.original_device_class) if entry else None
        ) or (state.attributes.get(ATTR_DEVICE_CLASS) if state else None)
        if icon := _CLASS_ICONS.get(str(device_class)):
            return icon
    return "custom"


# 0.4.3's name of the grace before a gone sensor counts (sensors.GONE_GRACE).
MISSING_GRACE: Final = GONE_GRACE


class CustomEvaluator(Evaluator):
    """A user-defined watch over any entities, devices, areas or labels."""

    kind = "custom"
    back_unit = BACK_SENSORS
    zigbee_unit = BACK_SENSORS

    def __init__(self, hass: HomeAssistant, spec: WatchSpec) -> None:
        """Store the spec."""
        super().__init__(hass, spec.key, spec.name)
        self.spec = spec
        self.entity_ids: set[str] = set()
        self._since: dict[str, datetime] = {}
        # Nothing counts as gone or "can't report" before this (the restart
        # grace while Home Assistant starts; the manager adds it). A reload
        # adds nothing: the gone clock below survives it.
        self.missing_after = dt_util.utcnow()
        # 0.7: when this evaluator began (setup, a reload): a sensor already
        # unavailable before then (its clock kept across restarts) counts at
        # once, the start's grace never hides it.
        self.started = self.missing_after
        # 0.7.1: set up while Home Assistant starts (the manager sets it):
        # when it started. The start's grace ends once every sensor that
        # reported before is back; those that didn't are no reason to wait.
        self.booted_at: datetime | None = None
        self._down_before: set[str] | None = None
        self._seen_back: set[str] = set()
        # When each named entity was first seen gone (the manager keeps it
        # across reloads and restarts in the entry's sensor memory).
        self.gone_since: dict[str, datetime] = {}
        # As last counted (for Repairs, the card and the report):
        self.missing: list[str] = []  # gone long enough on end
        self.pending: list[str] = []  # gone, not long enough yet
        self.disabled: list[str] = []  # turned off by the person
        self.cant_report: list[str] = []  # unavailable long enough on end
        # What a gone sensor does (the manager sets them from the options).
        self.gone_all_mode = GONE_WARNING
        self.gone_some_mode = GONE_NOTICE
        # What Home Assistant knew about each entity (names after they're gone).
        self.snapshots: Mapping[str, Mapping[str, Any]] = {}
        # A planned outage (a Zigbee2MQTT restart started from here): until
        # then "can't report" doesn't count.
        self.quiet_until: datetime | None = None
        # Sensors without any state (their integration turned off): since when.
        # The manager keeps it across reloads.
        self.unavailable_since: dict[str, datetime] = {}
        # 0.7: sensors whose last real reading was the alarm (since when, and
        # what it said). While such a sensor can't report, the alarm stands: a
        # leak sensor that reported wet, then went silent, is still a leak,
        # never "sensors gone". The manager keeps it across restarts.
        # (since, what it said, its reading in a word: "wet", "12 °C").
        # 0.7.1: and the reading itself (its state and what translates it), worded
        # when shown, in Home Assistant's language then.
        self.alarm: dict[str, tuple[datetime, str, str, dict[str, str]]] = {}
        # Unavailable, not for long enough yet to count (for the card).
        self.quiet: list[str] = []
        # 0.7: can't report, its last reading the alarm (the alarm stands).
        self.held: list[str] = []
        # 0.7.1 QA: of those, the ones online without a number ("nan", "inf"):
        # "no reading since …", never "offline".
        self.no_reading: list[str] = []
        # 0.7: sensors ignored while they can't report: for good, and until
        # they report again (None) or until a time; the manager is told when
        # a snooze ends (cant_check.py).
        self.ignored_sensors: set[str] = set()
        self.snoozed_sensors: dict[str, datetime | None] = {}
        self.on_released: Callable[[list[str]], None] | None = None
        # What the area, floor, device, label or integration covered (the
        # manager keeps it). Sensors turned off with their integration stay
        # (they can't report); once it covers nothing else, the deleted ones
        # count as gone. Never "nothing to check" about either.
        self.covered: set[str] = set()
        self.covered_gone: set[str] = set()
        self.covered_off: set[str] = set()
        # 0.7.2 (QA P2-B): sensors a Zigbee coordinator that can't speak hides
        # (its bridge away), since when: not checked, their last verdict held
        # (a held alarm stands, for a week at most), never "can't report" nor
        # "sensors gone". The manager keeps it across reloads and restarts.
        self.hidden_since: dict[str, datetime] = {}
        # As last counted: the sensors not checked for that.
        self.hidden: list[str] = []
        # Back from behind it, still unavailable, having gone with it: its
        # "can't report" clock starts here (a grace of its own), never from
        # when the bridge went. 0.7.2 QA: the manager keeps it across reloads
        # and restarts too (a reload never starts that grace again).
        self.fresh_after: dict[str, datetime] = {}
        # 0.7.2 review: whether an enabled watch reports a coordinator being
        # away (the Zigbee watch, or Device health's line); the manager sets
        # it. Only then are its sensors held: a watch never holds in silence,
        # else after its grace it can't check, the coordinator named.
        self.coordinator_reported: Callable[[ZigbeeCoordinator], bool] = lambda _: False
        if spec.is_schedule:
            self.sends_keepalive = False
            self.tick_interval = None

    @override
    async def _async_subscribe(self) -> None:
        spec = self.spec
        if spec.is_schedule and spec.trigger == TRIGGER_EVENT and spec.event_type:
            self._unsubs.append(
                self.hass.bus.async_listen(spec.event_type, self._event_happened)
            )
            return
        if spec.is_schedule and spec.trigger == TRIGGER_AUTOMATION:
            self.entity_ids = resolve_entities(self.hass, spec.target, spec.integration)
            self._unsubs.append(
                self.hass.bus.async_listen("automation_triggered", self._automation_ran)
            )
            return
        if has_target(spec.target):
            integration = spec.integration

            def entity_filter(ids: set[str]) -> set[str]:
                ids = drop_sensitive(self.hass, ids, spec.target)
                if not integration:
                    return ids
                registry = er.async_get(self.hass)
                return {
                    i
                    for i in ids
                    if (e := registry.async_get(i)) is not None
                    and e.platform == integration
                }

            def on_entities(
                added: set[str], removed: set[str], states: Mapping[str, State | None]
            ) -> None:
                self.entity_ids = set(states)
                for entity_id in removed:
                    self._since.pop(entity_id, None)
                self._changed()

            self._unsubs.append(
                await async_track_target_selector_state_change_event(
                    self.hass,
                    dict(spec.target),
                    self._state_changed,
                    entity_filter,
                    on_entities,
                    primary_entities_only=False,
                )
            )
            if not self.entity_ids:
                self.entity_ids = resolve_entities(
                    self.hass, spec.target, spec.integration
                )
        elif spec.integration:
            self._track_integration()

    def _track_integration(self) -> None:
        """Integration-only target: re-resolve on entity registry changes."""
        state_unsub: list[CALLBACK_TYPE] = []

        @callback
        def resubscribe(_: Event[Any] | None = None) -> None:
            ids = resolve_entities(self.hass, {}, self.spec.integration)
            if ids == self.entity_ids and state_unsub:
                return
            self.entity_ids = ids
            if state_unsub:
                state_unsub.pop()()
            state_unsub.append(
                async_track_state_change_event(
                    self.hass, ids, self._plain_state_changed
                )
            )
            self._changed()

        resubscribe()
        self._unsubs.append(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, resubscribe)
        )
        self._unsubs.append(lambda: state_unsub.pop()() if state_unsub else None)

    @callback
    def _plain_state_changed(self, event: Event[Any]) -> None:
        if self.spec.is_schedule:
            self._maybe_occurrence(
                event.data.get("new_state"), event.data.get("old_state")
            )
            return
        self._changed()

    @callback
    def _state_changed(self, data: TargetStateChangedData) -> None:
        event = data.state_change_event
        if self.spec.is_schedule:
            self._maybe_occurrence(event.data["new_state"], event.data["old_state"])
            return
        self._changed()

    @callback
    def _maybe_occurrence(self, new: State | None, old: State | None) -> None:
        if new is None or new.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        if old is not None and old.state == new.state:
            return
        if self.spec.value and not _state_matches(
            new.state, self.spec.value, new.domain
        ):
            return
        if self._on_occurrence:
            self._on_occurrence(describe.entity_name(self.hass, new.entity_id))

    @callback
    def _automation_ran(self, event: Event[Any]) -> None:
        if event.data.get("entity_id") in self.entity_ids and self._on_occurrence:
            self._on_occurrence(str(event.data.get("name") or event.data["entity_id"]))

    @callback
    def _event_happened(self, event: Event[Any]) -> None:
        if self._on_occurrence:
            self._on_occurrence(str(event.event_type))

    def preview(self) -> str:
        """Plain-language description of the rule."""
        return describe_rule(self.hass, self.spec, self.entity_ids or None)

    def name_of(self, entity_id: str) -> str:
        """The name a person knows, also once the entity is gone."""
        return display_name(self.hass, entity_id, self.snapshots.get(entity_id))

    def watched(self) -> set[str]:
        """Every entity the watch names or covers now (gone ones included)."""
        return (
            set(self.entity_ids)
            | explicit_entities(self.spec.target)
            | self.covered_gone
            | self.covered_off
        )

    def _update_covered(self) -> None:
        """What the target covers, with the sensors it can't see any more.

        A sensor moved to another area (still in Home Assistant) simply
        leaves. One turned off with its integration (ZHA switched off) drops
        out of Home Assistant's area, device and integration lookups, yet it
        can't report: it stays, so the watch keeps telling "ZHA is turned
        off". One deleted from Home Assistant while nothing else is left
        stays too, so the watch tells "removed from Home Assistant" instead
        of "nothing to check".
        """
        spec = self.spec
        if not covers_more(spec.target, spec.integration):
            self.covered, self.covered_gone, self.covered_off = set(), set(), set()
            return
        resolved = set(self.entity_ids) - explicit_entities(spec.target)
        self.covered_off = {
            e for e in self.covered - resolved if off_with_integration(self.hass, e)
        }
        self.covered_gone = (
            set()
            if resolved
            else {e for e in self.covered if sensor_status(self.hass, e) == GONE}
        )
        self.covered = resolved | self.covered_off | self.covered_gone

    def places_left_empty(self) -> list[str]:
        """The areas, devices, … whose sensors were all deleted (else empty)."""
        if not (self.covered_gone & set(self.missing)):
            return []
        return target_places(self.hass, self.spec.target, self.spec.integration)

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        spec = self.spec
        if spec.is_schedule:
            # WatchFor judges it (on time or not); here only what it waits for.
            return WatchResult(
                None, describe_rule(self.hass, spec), pending=PENDING_SCHEDULE
            )
        lang = self.lang
        if spec.waiting:
            self.missing, self.pending, self.disabled, self.cant_report = (
                [],
                [],
                [],
                [],
            )
            self.quiet = []
            self.held = []
            self.no_reading = []
            self.hidden = []
            self.zigbee_held = ()
            self.covered_gone, self.covered_off = set(), set()
            return WatchResult(
                None,
                describe.text(lang, "waiting_for_sensor"),
                waiting=True,
                pending=PENDING_WAITING_SENSOR,
            )
        self._update_covered()
        if (
            self.booted_at is not None
            and not self.start_hold(now, self.booted_at, self.missing_after)
            and self.released
        ):
            # 0.7.1: every sensor that reported before the restart is back:
            # what is still missing counts now (its clock went on).
            self.missing_after = min(self.missing_after, now)
        status = {e: sensor_status(self.hass, e) for e in self.watched()}
        absent = {e for e, s in status.items() if s == GONE}
        self.missing = self._count_missing(absent, now)
        self.pending = sorted(absent - set(self.missing))
        self.disabled = sorted(e for e, s in status.items() if s == DISABLED)
        ignored = self._ignored_now(status, now)
        checked = {
            e
            for e, s in status.items()
            if s == PRESENT or (s == STATUS_UNAVAILABLE and e not in ignored)
        }
        # 0.7.2: behind a Zigbee coordinator that can't speak: sensor → its name.
        hiders = self._zigbee_hold(
            {e for e in checked if status[e] == STATUS_UNAVAILABLE}
            if spec.condition != CONDITION_UNAVAILABLE
            else set(),
            now,
        )
        hidden: list[str] = []
        # Behind a coordinator away past the week: no longer held.
        capped: list[str] = []
        # "Bathroom leak sensor: wet": the sensor by its device's name.
        names = sensor_names(self.hass, checked, self.name_of)
        items: list[str] = []
        report: list[ReportItem] = []
        current: set[str] = set()
        cant: list[str] = []
        # 0.7: what those say, apart from the watch's own problems: a sensor
        # that can't report never reads as the alarm it watches for.
        cant_items: list[str] = []
        # Unavailable, not long enough yet to count as "can't report".
        quiet: list[str] = []
        # 0.7: can't report, its last reading the alarm: the alarm stands.
        held: list[str] = []
        no_reading: list[str] = []
        # 0.7.1 QA: in alarm, counting its "for N minutes" (card: grey).
        counting: list[tuple[str, str, datetime]] = []
        # Ignored, turned off or no longer named: its held alarm goes with it.
        # One not seen yet (a restart, its integration still loading) keeps it.
        for entity_id in set(self.alarm) - set(status):
            del self.alarm[entity_id]
        for entity_id in set(self.alarm) & (set(ignored) | set(self.disabled)):
            del self.alarm[entity_id]
        for entity_id in sorted(checked):
            state = self.hass.states.get(entity_id)
            item = self._check(entity_id, state, now, names[entity_id])
            if (
                item is None
                and status[entity_id] == STATUS_UNAVAILABLE
                and spec.condition != CONDITION_UNAVAILABLE
            ):
                # In Home Assistant but can't report: a real problem once it
                # lasts (a leak sensor that can't report protects nothing).
                # Since it went unavailable; kept when its state vanishes too
                # (its integration turned off), so that never starts it over.
                if state is not None:
                    since = self.unavailable_since.setdefault(
                        entity_id, state.last_changed
                    )
                    since = min(since, state.last_changed)
                    if (fresh := self.fresh_after.get(entity_id)) is not None:
                        since = max(since, fresh)
                    self.unavailable_since[entity_id] = since
                else:
                    since = self.unavailable_since.setdefault(entity_id, now)
                if entity_id in hiders:
                    if now - self.hidden_since[entity_id] > HELD_MAX:
                        # 0.7.2 review: a week on, the hold ends: the rules of
                        # any sensor that can't report, its coordinator named
                        # (a held alarm stands, never OK; else "can't report"
                        # at once, since it went).
                        capped.append(entity_id)
                    elif entity_id not in self.alarm:
                        # 0.7.2: its Zigbee coordinator can't speak for it: not
                        # checked (its last verdict stands in WatchFor), never
                        # "can't report".
                        hidden.append(entity_id)
                        continue
                if entity_id in self.alarm:
                    # Its last reading was the alarm: that stands, at once and
                    # for as long as it can't report ("…: wet — offline since
                    # 14:02"); WatchFor keeps the alarm open, never "sensors gone".
                    held.append(entity_id)
                    items.append(
                        self._held_text(entity_id, names[entity_id], since, now)
                    )
                    report.append(self._offline_item(entity_id, state, since))
                    continue
                if not self._cant_report_counts(since, now):
                    # Can't report yet, not long enough to count: not "OK".
                    quiet.append(entity_id)
                    continue
                cant.append(entity_id)
                cant_items.append(
                    describe.text(
                        lang,
                        "item_cant_report",
                        name=names[entity_id],
                        since=describe.text(
                            lang, "since", time=describe.format_time(since, now)
                        ),
                    )
                )
                report.append(self._offline_item(entity_id, state, since))
                continue
            if item is None and entity_id in self.alarm and self._no_reading(state):
                # "unknown" is no reading (a Zigbee2MQTT or MQTT sensor after a
                # restart, until it reports again): the alarm stands, as while
                # it can't report. Only a real reading lets it go.
                since = self.unavailable_since.setdefault(
                    entity_id, state.last_changed if state is not None else now
                )
                held.append(entity_id)
                if self._no_number(state):
                    # 0.7.1 QA: online, but "nan" or "inf": no reading, not
                    # offline ("…: -2 °C when last seen · no reading since").
                    no_reading.append(entity_id)
                    items.append(
                        self._held_text(
                            entity_id, names[entity_id], since, now, no_reading=True
                        )
                    )
                    report.append(self._no_reading_item(entity_id, state, since))
                    continue
                items.append(self._held_text(entity_id, names[entity_id], since, now))
                report.append(self._offline_item(entity_id, state, since))
                continue
            if item is None:
                self._since.pop(entity_id, None)
                self.unavailable_since.pop(entity_id, None)
                # A real reading that is fine: no alarm to hold any more.
                self.alarm.pop(entity_id, None)
                report.append(
                    self._report_item(entity_id, state, ok=True, name=names[entity_id])
                )
                continue
            current.add(entity_id)
            # Back from offline still in alarm: the same alarm, from when it
            # began (never OK again for "for N minutes", then a new alarm).
            held_since = self.alarm[entity_id][0] if entity_id in self.alarm else None
            since = self._since.setdefault(
                entity_id, held_since or _since_default(spec, state, now)
            )
            if now - since < timedelta(minutes=spec.for_minutes):
                self.alarm.pop(entity_id, None)
                counting.append(
                    (
                        names[entity_id],
                        self._last_reading(entity_id, state)[0],
                        since + timedelta(minutes=spec.for_minutes),
                    )
                )
                report.append(
                    self._report_item(entity_id, state, ok=True, name=names[entity_id])
                )
                continue
            items.append(item)
            self.alarm[entity_id] = (since, item, *self._last_reading(entity_id, state))
            report.append(
                self._report_item(
                    entity_id, state, ok=False, since=since, name=names[entity_id]
                )
            )
        for entity_id in sorted(absent & set(self.alarm)):
            # Gone from Home Assistant with its alarm on (deleted, or its
            # integration dropping and re-adding it): the alarm stands until a
            # real reading, or until the sensor is taken out of the watch.
            since = self.unavailable_since.setdefault(entity_id, now)
            held.append(entity_id)
            items.append(
                self._held_text(entity_id, self.name_of(entity_id), since, now)
            )
        for entity_id in set(self._since) - current:
            del self._since[entity_id]
        for entity_id in (
            set(self.unavailable_since)
            - set(cant)
            - set(quiet)
            - set(held)
            - set(hidden)
        ):
            del self.unavailable_since[entity_id]
        for entity_id in set(self.fresh_after) - set(cant) - set(quiet) - set(held):
            del self.fresh_after[entity_id]
        self.cant_report = cant + held
        self.quiet = quiet
        self.held = held
        self.no_reading = no_reading
        self.hidden = sorted(hidden)
        self.zigbee_total = len(checked)
        checked -= set(quiet) | set(hidden)
        removed = tuple(self._removed_item(entity_id) for entity_id in self.missing)
        # A held alarm past the week can't report either: its coordinator named.
        others = self._notes(lang, cant + [e for e in held if e in capped])
        # 0.7.2: the coordinator named as the cause ("Zigbee2MQTT Bridge
        # offline: sensor not checked"), past its grace (a blip says nothing).
        zigbee, settled = self._zigbee_notes(
            lang, {e: h for e, h in hiders.items() if e not in capped}, now
        )
        notes = [*(zigbee if settled else ()), *others]
        # Can't report right now: on the card only. A sensor that drops out
        # for a minute now and then never changes what WatchFor is told.
        note = (
            describe.text(
                lang,
                "cant_report_now",
                count=len(quiet),
                items=describe.join_items(lang, [self.name_of(e) for e in quiet]),
            )
            if quiet
            else ""
        )
        if (
            self.missing
            and not checked
            and not self.pending
            and not self.disabled
            and not quiet
            and not held
            and not hidden
        ):
            # Every sensor it names is gone: nothing is protected here.
            reason = self.gone_reason(lang, every=True)
            if self.gone_all_mode == GONE_NOTIFY:
                return WatchResult(
                    None,
                    reason,
                    len(self.missing),
                    removed,
                    gone="all",
                    silent=True,
                    pending=PENDING_GONE,
                )
            return WatchResult(
                False,
                reason,
                len(self.missing),
                removed,
                gone="all",
                gone_only=True,
                severity=self.gone_all_mode,
            )
        if not checked and not held:
            if hidden and not self.pending:
                # 0.7.2 (QA P2-B): all it checks is behind a Zigbee coordinator
                # that can't speak: not checked, said at once, never "OK" nor
                # "sensors gone" (WatchFor keeps its last verdict; when the
                # bridge is back it is judged as it reads). "Checking" within
                # the coordinator's grace, "Not checked" after it.
                return WatchResult(
                    None,
                    ". ".join([*zigbee, *others]),
                    0,
                    removed,
                    gone="some" if self.missing else "",
                    note=note,
                    pending=PENDING_ZIGBEE_AWAY if settled else PENDING_ZIGBEE,
                )
            if quiet and not self.pending:
                # Only sensors that can't report, not for long yet: undecided
                # (what WatchFor was told last stands, also on the card).
                return WatchResult(None, note, hold=True, pending=PENDING_UNAVAILABLE)
            if self.pending:
                # Not seen yet (just started, being re-added): undecided,
                # never "all OK" about sensors that aren't there. 0.7.1 QA:
                # one seen before (deleted, being re-added) is out of Home
                # Assistant right now, never "not seen yet".
                seen = any(self.snapshots.get(e) for e in self.pending)
                return WatchResult(
                    None,
                    describe.text(
                        lang,
                        "not_seen_yet",
                        count=len(self.pending),
                        items=describe.join_items(
                            lang, [self.name_of(e) for e in self.pending]
                        ),
                    ),
                    note=note,
                    pending=PENDING_NOT_IN_HA if seen else PENDING_NOT_SEEN,
                )
            # Everything left is turned off (or nothing is picked): quiet.
            return WatchResult(
                None,
                ". ".join(filter(None, notes))
                or describe.text(lang, "nothing_to_check"),
                0,
                removed,
                gone="some" if self.missing else "",
                silent=True,
                note=note,
                pending=PENDING_NOTHING,
            )
        gone = "some" if self.missing else ""
        offline = (
            describe.text(
                lang,
                "sensors_offline",
                items=describe.join_items(lang, [self.name_of(e) for e in cant]),
            )
            if cant
            else ""
        )
        if not items and cant and not checked - set(cant):
            # 0.7: every sensor left can't report: it protects nothing. WatchFor
            # hears it as "sensors gone" (its gone rule and severity, never the
            # alarm's), "Bathroom leak sensor offline"; the card: can't check.
            return WatchResult(
                False,
                ". ".join(filter(None, (offline, *notes))),
                len(cant),
                tuple(report) + removed,
                gone=gone,
                note=note,
                pending=PENDING_UNAVAILABLE,
                cant_only=True,
            )
        if items:
            # "Bathroom leak sensor: wet · Kitchen leak sensor: wet · +2 more".
            reason = describe.join_problems(lang, items + cant_items)
            return WatchResult(
                False,
                ". ".join(filter(None, (reason, *notes))),
                len(items),
                tuple(report) + removed,
                gone=gone,
                note=note,
            )
        if self.missing and self.gone_some_mode == GONE_WARNING:
            return WatchResult(
                False,
                self.gone_reason(lang, every=False),
                len(self.missing),
                tuple(report) + removed,
                gone=gone,
                gone_only=True,
                severity=GONE_WARNING,
                note=note,
            )
        # The others still check (a sensor that can't report is said apart).
        # 0.7.2 review: "1 of 2 watched" when some aren't judged right now.
        judged = len(checked - set(cant))
        total = len(checked) + len(quiet) + len(hidden)
        reason = (
            describe.text(lang, "ok_entities", count=judged)
            if judged == total
            else describe.text(lang, "ok_entities_of", count=judged, total=total)
        )
        return WatchResult(
            True,
            ". ".join(filter(None, (reason, offline, *notes))),
            0,
            tuple(report) + removed,
            gone=gone,
            note=note,
            grace=_grace_of(lang, counting),
        )

    @override
    def inputs_back(self, now: datetime) -> tuple[int, int] | None:
        """The sensors it checks that reported before the restart, and how many are back.

        Back once it has reported a real reading since Home Assistant started
        (a restored value doesn't count). One unavailable or gone since
        before the start (its clock is kept) is no reason to wait; neither
        is one ignored or turned off.
        """
        booted = self.booted_at
        if booted is None:
            return None
        if self._down_before is None:
            # Read once, before this start's own clocks join them.
            self._down_before = {
                entity_id
                for clocks in (self.gone_since, self.unavailable_since)
                for entity_id, since in clocks.items()
                if since < booted
            }
        skip = self._down_before | self.ignored_sensors | set(self.snoozed_sensors)
        inputs = {
            e for e in self.watched() - skip if sensor_status(self.hass, e) != DISABLED
        }
        for entity_id in inputs - self._seen_back:
            if self.reported(self.hass.states.get(entity_id)):
                self._seen_back.add(entity_id)
        return len(inputs & self._seen_back), len(inputs)

    def _ignored_now(self, status: Mapping[str, str], now: datetime) -> set[str]:
        """Sensors ignored while they can't report (0.7).

        A snooze ends when its sensor reports again or its time is up; the
        manager is told, so it leaves the options too.
        """
        released = [
            entity_id
            for entity_id, until in self.snoozed_sensors.items()
            if (now >= until if until is not None else status.get(entity_id) == PRESENT)
        ]
        for entity_id in released:
            del self.snoozed_sensors[entity_id]
        if released and self.on_released is not None:
            self.on_released(released)
        return self.ignored_sensors | set(self.snoozed_sensors)

    def _zigbee_hold(
        self, candidates: set[str], now: datetime
    ) -> dict[str, tuple[str, str]]:
        """The sensors a Zigbee coordinator that can't speak hides now: its key and name (0.7.2).

        Each keeps since when it is hidden (the manager keeps it across
        reloads and restarts): held a week from then at most. One let go and
        still unavailable that went with its coordinator gets its own "can't
        report" grace from now, but only when that coordinator is back (0.7.2
        review): let go for any other reason (the watch that reported it
        turned off, a restart before ZHA runs again), or past the week, its
        clock goes on from when it went. While its coordinator's integration
        starts, it isn't let go.
        """
        if not candidates and not self.hidden_since:
            return {}
        view = zigbee_hidden(self.hass, candidates, self.coordinator_reported)
        for entity_id, (_, _, since) in view.hidden.items():
            self.hidden_since.setdefault(entity_id, since or now)
        for entity_id in set(self.hidden_since) - set(view.hidden):
            if entity_id in view.starting:
                continue
            went = self.hidden_since.pop(entity_id)
            kept = self.unavailable_since.get(entity_id)
            if (
                entity_id in view.running
                and now - went <= HELD_MAX
                and (kept is None or kept >= went - HIDE_TOLERANCE)
            ):
                self.fresh_after[entity_id] = now
        return {
            entity_id: (key, name) for entity_id, (key, name, _) in view.hidden.items()
        }

    def _zigbee_notes(
        self, lang: str, hiders: Mapping[str, tuple[str, str]], now: datetime
    ) -> tuple[list[str], bool]:
        """One line per coordinator: "Zigbee2MQTT Bridge offline: sensor not checked".

        0.7.2: every sensor it hides counts (a held alarm too). Also whether each
        has been away past its grace (a blip, Zigbee2MQTT restarting, is
        "checking"); the card's line comes with it (``zigbee_held``). By the
        coordinator (0.7.2 review: two bridges may share a name).
        """
        groups: dict[str, tuple[str, list[str]]] = {}
        for entity_id, (key, name) in hiders.items():
            groups.setdefault(key, (name, []))[1].append(entity_id)
        lines: list[str] = []
        held: list[tuple[str, int]] = []
        settled = bool(groups)
        for name, group in sorted(groups.values()):
            lines.append(
                describe.text(
                    lang,
                    "zigbee_not_checked",
                    name=name,
                    what=describe.plural(lang, "sensors_not_checked", len(group)),
                )
            )
            since = min(self.hidden_since[e] for e in group)
            if now - since >= COORDINATOR_GRACE:
                held.append((name, len(group)))
            else:
                settled = False
        self.zigbee_held = tuple(held)
        return lines, settled

    def counting(self, now: datetime) -> bool:
        """Outside a start or a planned outage: a sensor that can't report counts."""
        if self.hass.state is not CoreState.running or now < self.missing_after:
            return False
        return self.quiet_until is None or now >= self.quiet_until

    def _cant_report_counts(self, since: datetime, now: datetime) -> bool:
        """Unavailable long enough on end, outside a start or planned outage.

        A sensor unavailable since before this start (its clock is kept
        across restarts) counts at once: the start never hides it.
        """
        # Never longer than 15 minutes, whatever the watch's "for": a leak
        # sensor that can't report protects nothing.
        if now - since < UNAVAILABLE_GRACE:
            return False
        if self.counting(now):
            return True
        # Only the start's hold is cut short (never a planned outage, never
        # Home Assistant stopping): unavailable since before this start.
        return (
            self.hass.state is CoreState.running
            and (self.quiet_until is None or now >= self.quiet_until)
            and since < self.started
        )

    def _notes(self, lang: str, cant: list[str]) -> list[str]:
        """The side notes of a result: gone, turned off, can't report, an integration down."""
        notes: list[str] = []
        if self.missing:
            notes.append(
                describe.text(
                    lang,
                    "reason_missing",
                    count=len(self.missing),
                    items=describe.join_items(
                        lang, [self.name_of(e) for e in self.missing]
                    ),
                )
            )
        if self.disabled:
            notes.append(
                describe.text(
                    lang,
                    "note_turned_off",
                    count=len(self.disabled),
                    items=describe.join_items(
                        lang, [self.name_of(e) for e in self.disabled]
                    ),
                )
            )
        down: dict[tuple[str, bool], int] = {}
        for entity_id in cant:
            if (why := why_cant_report(self.hass, entity_id)) is not None:
                down[why] = down.get(why, 0) + 1
        notes.extend(
            describe.text(
                lang,
                "note_integration_off" if off else "note_integration_down",
                integration=name,
                count=count,
            )
            for (name, off), count in sorted(down.items())
        )
        return notes

    def gone_reason(self, lang: str, *, every: bool) -> str:
        """The plain words for WatchFor and the notification (with the fix link)."""
        names = [self.name_of(e) for e in self.missing]
        if len(names) == 1:
            head = describe.text(lang, "gone_one", name=names[0])
        else:
            head = describe.text(
                lang,
                "gone_many",
                count=len(names),
                items=describe.join_items(lang, names),
            )
        parts = [head]
        if every:
            kinds = {
                kind
                for e in self.missing
                if (kind := safety_kind(self.snapshots.get(e), e)) is not None
            }
            parts += [describe.text(lang, f"unprotected_{k}") for k in sorted(kinds)]
            if not kinds:
                parts.append(describe.text(lang, "nothing_checked"))
            if places := self.places_left_empty():
                parts.append(
                    describe.text(
                        lang, "target_empty", places=describe.join_items(lang, places)
                    )
                )
        parts.append(describe.text(lang, "fix_in_repairs", url=REPAIRS_URL))
        return " ".join(parts)

    def _removed_item(self, entity_id: str) -> ReportItem:
        snap = self.snapshots.get(entity_id) or {}
        if entity_id.partition(".")[0] in SENSITIVE_DOMAINS or is_sensitive(
            self.hass, entity_id
        ):
            # People, phones and places: the name and the outcome only.
            return private_item(
                kind=KIND_REMOVED, ok=False, name=self.name_of(entity_id)
            )
        return ReportItem(
            kind=KIND_REMOVED,
            ok=False,
            name=self.name_of(entity_id),
            id=entity_id,
            area=snap.get("area"),
            state="removed",
            since=self.gone_since.get(entity_id),
            device_class=snap.get("device_class"),
            integration=snap.get("platform"),
        )

    def _count_missing(self, absent: set[str], now: datetime) -> list[str]:
        """The absent entities gone long enough on end to count.

        The clock starts when one is first seen gone and survives reloads and
        restarts (the manager keeps it), so a reload never hides a gone
        sensor again. Nothing counts while Home Assistant starts or stops, nor
        before ``missing_after`` (the restart grace after a start).
        """
        for entity_id in set(self.gone_since) - absent:
            del self.gone_since[entity_id]
        for entity_id in absent:
            self.gone_since.setdefault(entity_id, now)
        if self.hass.state is not CoreState.running or now < self.missing_after:
            return []
        wait = max(GONE_GRACE, timedelta(minutes=self.spec.for_minutes))
        return sorted(e for e in absent if now - self.gone_since[e] >= wait)

    def _held_text(
        self,
        entity_id: str,
        name: str,
        since: datetime,
        now: datetime,
        *,
        no_reading: bool = False,
    ) -> str:
        """A held alarm: "Bathroom leak sensor: wet when last seen · offline since 14:02".

        Its last reading in its own words (wet, open, 12 °C), never just
        "offline": a leak that went silent still reads as a leak. 0.7.1 QA:
        online without a number ("nan"): "… · no reading since 14:02".
        """
        last = self.last_word(entity_id)
        key = "item_alarm_last" if last else "item_alarm_held"
        return describe.text(
            self.lang,
            f"{key}_no_reading" if no_reading else key,
            name=name,
            last=last,
            since=describe.text(
                self.lang, "since", time=describe.format_time(since, now)
            ),
        )

    def _no_reading(self, state: State | None) -> bool:
        """No real reading: none, "unknown", or (a threshold watch) no finite number.

        Only a real reading lets a held alarm go: a freezer whose sensor says
        "error", "nan" or "inf" is no warmer or colder than before.
        """
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return True
        if self.spec.condition in (CONDITION_ABOVE, CONDITION_BELOW):
            return _finite(state.state) is None
        return False

    def _no_number(self, state: State | None) -> TypeGuard[State]:
        """Online, but no number: a threshold watch's "nan", "inf" or "error" (0.7.1 QA).

        No reading, as ``_no_reading`` says; worded "no reading", never
        "offline" (the sensor is there and reports, just not a number).
        """
        return (
            state is not None
            and state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)
            and self.spec.condition in (CONDITION_ABOVE, CONDITION_BELOW)
            and _finite(state.state) is None
        )

    def last_word(self, entity_id: str) -> str:
        """A held alarm's reading in a word ("wet"), in Home Assistant's language now.

        "" when private or not held. An alarm kept before 0.7.1 has only the
        word it was given then.
        """
        held = self.alarm.get(entity_id)
        if not held:
            return ""
        return describe.reading_word(self.hass, held[3]) or held[2]

    def last_reading(self, entity_id: str) -> dict[str, str]:
        """A held alarm's reading as kept (0.7.1 QA): the card words it in the user's language.

        Empty when private, not held or kept before 0.7.1 (the card then
        uses ``last_word``).
        """
        held = self.alarm.get(entity_id)
        return dict(held[3]) if held else {}

    def _last_reading(
        self, entity_id: str, state: State | None
    ) -> tuple[str, dict[str, str]]:
        """What a sensor in alarm reads: its word now ("wet", "12 °C") and the reading kept.

        Nothing for a private sensor.
        """
        spec = self.spec
        if (
            state is None
            or is_sensitive(self.hass, entity_id)
            or spec.attribute.casefold() in LOCATION_ATTRIBUTES
        ):
            return "", {}
        reading: dict[str, str] = {}
        if spec.condition in (CONDITION_ABOVE, CONDITION_BELOW):
            unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
            reading = {"kind": "number", "state": state.state, "unit": str(unit or "")}
        elif spec.condition == CONDITION_ATTRIBUTE_IS:
            value = str(state.attributes.get(spec.attribute, ""))
            reading = {"kind": "value", "state": value}
        elif spec.condition in (CONDITION_STATE_IS, CONDITION_STATE_NOT):
            reading = describe.reading_of(self.hass, state)
        return describe.reading_word(self.hass, reading), reading

    def _offline_item(
        self, entity_id: str, state: State | None, since: datetime
    ) -> ReportItem:
        """A sensor that can't report, as WatchFor's report lists it."""
        if is_sensitive(self.hass, entity_id):
            return private_item(
                kind=KIND_DEVICE, ok=False, name=self.name_of(entity_id)
            )
        return entity_item(
            self.hass,
            entity_id,
            kind=KIND_DEVICE,
            ok=False,
            name=self.name_of(entity_id),
            ha_state=state,
            state=STATE_UNAVAILABLE,
            since=since,
        )

    def _no_reading_item(
        self, entity_id: str, state: State, since: datetime
    ) -> ReportItem:
        """A sensor in alarm that reports no number now ("nan"), as WatchFor's report lists it.

        Its threshold row, state "unknown" (no value), never "unavailable".
        """
        if is_sensitive(self.hass, entity_id):
            return private_item(
                kind=KIND_THRESHOLD, ok=False, name=self.name_of(entity_id)
            )
        fields: dict[str, Any] = {}
        with contextlib.suppress(ValueError):
            fields["threshold"] = float(self.spec.value)
        return entity_item(
            self.hass,
            entity_id,
            kind=KIND_THRESHOLD,
            ok=False,
            name=self.name_of(entity_id),
            ha_state=state,
            state=STATE_UNKNOWN,
            unit=state.attributes.get(ATTR_UNIT_OF_MEASUREMENT),
            since=since,
            **fields,
        )

    def _report_item(
        self,
        entity_id: str,
        state: State | None,
        *,
        ok: bool,
        since: datetime | None = None,
        name: str | None = None,
    ) -> ReportItem:
        """The entity's row in the report (no details for people/places)."""
        spec = self.spec
        name = name or describe.entity_name(self.hass, entity_id)
        kind = {
            CONDITION_ABOVE: KIND_THRESHOLD,
            CONDITION_BELOW: KIND_THRESHOLD,
            CONDITION_STALE: KIND_STALE,
            CONDITION_ATTRIBUTE_IS: KIND_ATTRIBUTE,
        }.get(spec.condition, KIND_STATE)
        if is_sensitive(self.hass, entity_id):
            return private_item(kind=kind, ok=ok, name=name)
        fields: dict[str, Any] = {}
        if state is not None and kind == KIND_THRESHOLD:
            try:
                fields["value"] = round(float(state.state), 2)
            except ValueError:
                fields["state"] = describe.state_label(self.hass, state)
            fields["unit"] = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
            with contextlib.suppress(ValueError):
                fields["threshold"] = float(spec.value)
        elif state is not None and kind == KIND_STALE:
            fields["since"] = getattr(state, spec.stale_basis, state.last_reported)
        elif state is not None and kind == KIND_STATE:
            fields["state"] = describe.state_label(self.hass, state)
        if not ok and kind != KIND_STALE:
            fields["since"] = since
        return entity_item(
            self.hass, entity_id, kind=kind, ok=ok, name=name, ha_state=state, **fields
        )

    def _check(
        self, entity_id: str, state: State | None, now: datetime, name: str
    ) -> str | None:
        """Return a problem description for one entity, or None when fine."""
        spec = self.spec
        lang = self.lang
        if spec.condition == CONDITION_UNAVAILABLE:
            if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                since = state.last_changed if state else None
                return describe.text(
                    lang,
                    "item_unavailable",
                    name=name,
                    since=describe.text(
                        lang, "since", time=describe.format_time(since, now)
                    ),
                )
            return None
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        private = is_sensitive(self.hass, entity_id) or (
            spec.attribute.casefold() in LOCATION_ATTRIBUTES
        )
        if spec.condition == CONDITION_STALE:
            basis: datetime = getattr(state, spec.stale_basis, state.last_reported)
            if now - basis > timedelta(hours=spec.stale_hours):
                return describe.text(
                    lang, "item_stale", name=name, time=describe.format_time(basis, now)
                )
            return None
        if spec.condition in (CONDITION_ABOVE, CONDITION_BELOW):
            try:
                value = float(state.state)
                limit = float(spec.value)
            except ValueError:
                return None
            # 0.7.1: "nan", "inf" are no reading (never an alarm, never fine).
            if not math.isfinite(value):
                return None
            bad = value > limit if spec.condition == CONDITION_ABOVE else value < limit
            if not bad:
                return None
            if private:
                return describe.text(lang, "item_matched", name=name)
            unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
            return describe.text(
                lang,
                "item_value",
                name=name,
                value=describe.format_number(round(value, 2)),
                unit=f" {unit}" if unit else "",
            )
        if spec.condition == CONDITION_STATE_IS:
            if _state_matches(state.state, spec.value, state.domain):
                if private:
                    return describe.text(lang, "item_matched", name=name)
                return describe.text(
                    lang,
                    "item_state",
                    name=name,
                    value=describe.lower_state(describe.state_label(self.hass, state)),
                )
            return None
        if spec.condition == CONDITION_STATE_NOT:
            if not _state_matches(state.state, spec.value, state.domain):
                if private:
                    return describe.text(lang, "item_matched", name=name)
                return describe.text(
                    lang,
                    "item_state",
                    name=name,
                    value=describe.lower_state(describe.state_label(self.hass, state)),
                )
            return None
        if spec.condition == CONDITION_ATTRIBUTE_IS:
            attr = state.attributes.get(spec.attribute)
            if attr is not None and str(attr).casefold() == spec.value.casefold():
                if private:
                    return describe.text(lang, "item_matched", name=name)
                return describe.text(
                    lang,
                    "item_attribute",
                    name=name,
                    attribute=spec.attribute,
                    value=str(attr),
                )
            return None
        return None


def sensor_names(
    hass: HomeAssistant,
    entity_ids: Iterable[str],
    full_name: Callable[[str], str] | None = None,
) -> dict[str, str]:
    """The name a person knows each sensor by, as in "Bathroom leak sensor: wet".

    Its device's name ("Bathroom leak sensor", not "… Water leak"); its own
    full name when it has no device, when the user renamed it, when its name
    isn't made from the device's, or when two of them are on one device.
    ``full_name``: the full name (default: the live one); a watch passes the
    one it remembers for sensors that are gone or turned off.
    """
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    ids = list(entity_ids)
    named = full_name or (lambda entity_id: describe.entity_name(hass, entity_id))
    full = {entity_id: named(entity_id) for entity_id in ids}
    on_device: dict[str, tuple[str, str]] = {}
    for entity_id in ids:
        entry = entities.async_get(entity_id)
        if entry is None or entry.device_id is None or entry.name:
            continue
        device = devices.async_get(entry.device_id)
        name = (device.name_by_user or device.name) if device else None
        # Made from the device's name: the device's, then a space (a
        # "Hallway closet leak" on a device called "Hall" is not "Hall …").
        if name and (full[entity_id] == name or full[entity_id].startswith(f"{name} ")):
            on_device[entity_id] = (entry.device_id, name)
    per_device: dict[str, int] = {}
    for device_id, _ in on_device.values():
        per_device[device_id] = per_device.get(device_id, 0) + 1
    return {
        entity_id: on_device[entity_id][1]
        if entity_id in on_device and per_device[on_device[entity_id][0]] == 1
        else full[entity_id]
        for entity_id in ids
    }


def _state_matches(state: str, value: str, domain: str = "") -> bool:
    wanted = {
        describe.normalize_state_value(domain, v).casefold()
        for v in value.split(",")
        if v.strip()
    }
    return state.casefold() in wanted


def _grace_of(lang: str, counting: list[tuple[str, str, datetime]]) -> Grace | None:
    """Sensors in alarm still counting their "for N minutes": one grace, the earliest end.

    How they read ("open") only when the same for all.
    """
    if not counting:
        return None
    words = {what for _, what, _ in counting}
    return Grace(
        describe.join_items(lang, [name for name, _, _ in counting]),
        words.pop() if len(words) == 1 else "",
        min(until for _, _, until in counting),
    )


def _no_battery_level(entity_id: str, raw: str) -> bool:
    """No level to judge: unavailable, unknown, or a level that isn't a number ("nan")."""
    if raw in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return True
    return not entity_id.startswith("binary_sensor.") and _finite(raw) is None


def _finite(raw: str) -> float | None:
    """A reading as a finite number, or None ("error", "nan", "inf")."""
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _since_default(spec: WatchSpec, state: State | None, now: datetime) -> datetime:
    """When did the problem start? Exact for pure state conditions."""
    if state is not None and spec.condition in (
        CONDITION_STATE_IS,
        CONDITION_STATE_NOT,
        CONDITION_UNAVAILABLE,
    ):
        return state.last_changed
    return now


def describe_rule(
    hass: HomeAssistant, spec: WatchSpec, entity_ids: set[str] | None = None
) -> str:
    """Plain-language preview, e.g. 'Alert me if any battery in Garage drops below 20 %'."""
    lang = describe.language(hass)
    ids = (
        entity_ids
        if entity_ids is not None
        else resolve_entities(hass, spec.target, spec.integration)
    )
    who = describe.describe_target(
        hass, lang, spec.target, ids, integration=spec.integration or None
    )
    if spec.is_schedule:
        # Several targets: one of them is enough, so the alert means none did.
        many = spec.trigger != TRIGGER_EVENT and len(ids) > 1
        prefix = "happened_none_" if many else "happened_"
        if spec.trigger == TRIGGER_EVENT:
            who = describe.text(lang, "event_name", event=spec.event_type)
            happened = describe.text(lang, "happened_event")
        elif spec.trigger == TRIGGER_AUTOMATION:
            happened = describe.text(lang, f"{prefix}automation")
        elif spec.value:
            happened = describe.text(
                lang,
                f"{prefix}state_to",
                value=describe.value_label(hass, ids, spec.value),
            )
        else:
            happened = describe.text(lang, f"{prefix}state")
        if many:
            who = describe.describe_none_of(
                hass,
                lang,
                spec.target,
                len(ids),
                integration=spec.integration or None,
            )
        return describe.text(
            lang,
            "preview_none_by" if many else "preview_happens_by",
            who=who,
            happened=happened,
            time=spec.deadline,
        )
    unit = ""
    if ids and spec.condition in (CONDITION_ABOVE, CONDITION_BELOW):
        units = {
            hass.states.get(i).attributes.get(ATTR_UNIT_OF_MEASUREMENT)  # type: ignore[union-attr]
            for i in ids
            if hass.states.get(i) is not None
        }
        if len(units) == 1 and (only := units.pop()):
            unit = f" {only}"
    shown_value = spec.value
    if spec.condition in (CONDITION_STATE_IS, CONDITION_STATE_NOT):
        shown_value = describe.value_label(hass, ids, spec.value)
        if lang == "en":
            shown_value = shown_value.lower()
    what = describe.text(
        lang,
        f"cond_{spec.condition}",
        value=shown_value,
        unit=unit,
        attribute=spec.attribute,
        hours=describe.format_number(spec.stale_hours),
    )
    result = describe.text(lang, "preview_prefix", who=who, what=what)
    if spec.for_minutes and spec.condition not in (CONDITION_STALE,):
        result += describe.text(
            lang, "preview_for", minutes=describe.format_number(spec.for_minutes)
        )
    return result


def device_class_of(state: State) -> str | None:
    """Return the device class attribute of a state."""
    value = state.attributes.get(ATTR_DEVICE_CLASS)
    return str(value) if value else None


__all__ = [
    "CONDITIONS",
    "EVENT_STATE_CHANGED",
    "BackupEvaluator",
    "CustomEvaluator",
    "DeviceHealthEvaluator",
    "Evaluator",
    "SystemHealthEvaluator",
    "WatchResult",
    "WatchSpec",
    "describe_rule",
    "device_class_of",
    "resolve_entities",
]
