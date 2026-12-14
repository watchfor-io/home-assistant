"""One home, one channel (0.6.0): every watch in one report to one token.

WatchFor knows this Home Assistant as one *home* with one token. Home
Assistant sends

* an **alive ping** (an empty POST) every ``X-WatchFor-Alive-Seconds``: the
  home's dead-man switch ("Home Assistant unreachable");
* one **``watchfor.report/v3``** with the verdict of every watch: on change
  (3 s after the first change, at least 5 s apart) and every 10 minutes,
  always to the token itself, never ``/fail``.

WatchFor turns each check's verdict into its own alert rules and incidents
("Home · Water leak"). Home Assistant still decides WHAT is a problem.

Installs from before 0.6.0 have a monitor per watch. On upgrade one
``POST /homes`` *claims* them: the "Home Assistant online" monitor becomes
the home (same token, history and incidents), the others are linked to
their checks and retired. Until WatchFor says the home is active (or a
retired monitor answers 410), the integration keeps feeding the monitors
per watch exactly as 0.5 did ("legacy mode"), so a deferred or refused
claim never leaves a watch looking silent. Organizations without homes
(``/homes`` → 404) simply stay in legacy mode.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
import hashlib
import json
import secrets
import time
from typing import TYPE_CHECKING, Any, Final

import aiohttp
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, __version__ as ha_version
from homeassistant.core import CALLBACK_TYPE, Event, HassJob, HomeAssistant, callback
from homeassistant.helpers import (
    entity_registry as er,
    instance_id,
    issue_registry as ir,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import describe
from .api import (
    Home,
    WatchForConflictError,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    send_home_ping,
)
from .const import (
    ALIVE_PERIOD_SECONDS,
    ALL_PRESETS,
    CONF_HEARTBEATS,
    CONF_HOME,
    CONF_PRESETS,
    CONF_REPORT_OK_ITEMS,
    CONF_WATCHES,
    DOMAIN,
    LOGGER,
    PRESET_ALIVE,
    PRESET_BACKUPS,
    PRESET_DEVICE_HEALTH,
    PRESET_SYSTEM_HEALTH,
    PRESET_ZIGBEE,
    REPAIRS_URL,
    USER_AGENT,
    VERSION,
)
from .home_report import (
    CAUSE_SENSORS_GONE,
    GROUP_BATTERIES_CRITICAL,
    GROUP_BATTERIES_LOW,
    GROUP_DEVICES_OFFLINE,
    GROUP_SAFETY,
    GROUP_SYSTEM,
    GROUP_WATCHES,
    LAST_PROBLEM_SECONDS,
    LEVEL_CRITICAL,
    MAX_CHECKS,
    MODE_CHANGE,
    MODE_REFRESH,
    ORIGIN_PRESET,
    ORIGIN_WATCH,
    REFRESH_SECONDS,
    STATUS_OK,
    STATUS_PAUSED,
    STATUS_PROBLEM,
    STATUS_UNKNOWN,
    Battery,
    Check,
    Item,
    LastProblem,
    Source,
    build_home_report,
    clean_text,
    iso_time,
    order_checks,
)
from .report import (
    KIND_BATTERY,
    KIND_COORDINATOR,
    KIND_DEVICE,
    KIND_EVENT,
    KIND_INTEGRATION,
    ReportItem,
)
from .watches import (
    CONDITION_STATE_IS,
    CustomEvaluator,
    DeviceHealthEvaluator,
    WatchResult,
    WatchSpec,
    explicit_entities,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .heartbeats import HeartbeatManager, Runner

MODE_HOME: Final = "home"
MODE_LEGACY: Final = "legacy"
STATE_ACTIVE: Final = "active"
STATE_WAITING_FOR_SLOT: Final = "waiting_for_slot"
CLAIM_LINKED: Final = "linked"
CLAIM_DEFERRED: Final = "deferred"

# Sending (contract defaults.json "client_budget"). A watch already waits 3 s
# after a change before it evaluates; the report then gathers what else
# changed in the same moment.
CHANGE_DEBOUNCE_SECONDS: Final = 0.25
MIN_GAP_SECONDS: Final = 5.0
# A new boot's first report waits this long after the load (contract
# client_budget.firstReportAfterLoadSeconds), so it rarely shares a receive
# second with the last report of the boot before.
FIRST_REPORT_AFTER_LOAD_SECONDS: Final = 3.0
GENERAL_PER_MINUTE: Final = 20
SAFETY_PER_MINUTE: Final = 4
RETRY_SECONDS: Final = 30.0
RATE_LIMIT_SECONDS: Final = 60.0
REFUSED_BACKOFF_MAX: Final = 600.0
# Asking WatchFor about the home (it may have been removed or unmerged).
VERIFY_SECONDS: Final = 1800.0
# POST /homes again after "no homes here" (404/403) or a refusal.
REGISTER_RETRY: Final = timedelta(hours=6)
REGISTER_RETRY_SOON: Final = timedelta(minutes=30)
STORE_VERSION: Final = 1
STORE_SAVE_DELAY: Final = 10.0

SIGNAL_HOME_STATE: Final = "watchfor_home_state_{}"
DATA_HOME_ALIVE: Final = f"{DOMAIN}_home_pingers"
ISSUE_WAITING_FOR_SLOT: Final = "home_waiting_for_slot"
ISSUE_BLOCKED: Final = "home_claim_blocked"
ISSUE_UNMERGED: Final = "home_unmerged"

# The legacy "Device health" monitor carries over to "devices offline"
# (low and critical batteries start fresh, plan §3.6).
LEGACY_KEYS: Final = {
    PRESET_BACKUPS: "backups",
    PRESET_SYSTEM_HEALTH: "system_health",
    PRESET_ZIGBEE: "zigbee",
    PRESET_DEVICE_HEALTH: "devices_offline",
}
# Sensors whose watch belongs to Safety by what it watches (life safety).
SAFETY_WATCH_CLASSES: Final = frozenset(
    {"moisture", "smoke", "gas", "carbon_monoxide", "safety"}
)
# A battery is a safety battery when its device has one of these, watched
# by a Safety watch (its own critical limit).
SAFETY_DEVICE_CLASSES: Final = frozenset(
    {
        "moisture",
        "smoke",
        "gas",
        "carbon_monoxide",
        "safety",
        "door",
        "window",
        "garage_door",
        "opening",
    }
)


# ------------------------------------------------------------------- checks


@dataclass(frozen=True, slots=True)
class CheckDef:
    """A check as WatchFor registers it (key, group, name, origin)."""

    key: str
    group: str
    name: str
    origin: str
    paused: bool = False
    waiting_since: str = ""

    def registration(self) -> dict[str, Any]:
        """``{key, origin, group, name}`` for ``POST /homes``."""
        return {
            "key": self.key,
            "origin": self.origin,
            "group": self.group,
            # Cleaned as WatchFor cleans it: a name empty once cleaned is a 400.
            "name": clean_text(self.name, 120) or self.key,
        }

    def with_pause(self) -> dict[str, Any]:
        """The same plus ``paused`` (and when it started) for ``PUT /checks``."""
        data = {**self.registration(), "paused": self.paused}
        if self.paused and (since := dt_util.parse_datetime(self.waiting_since)):
            data["waiting_since"] = iso_time(since)
        return data


def registry_class(hass: HomeAssistant, entity_id: str) -> str | None:
    """The device class of an entity as the registry knows it."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    value = entry.device_class or entry.original_device_class
    return str(value) if value else None


def watch_group(hass: HomeAssistant, spec: WatchSpec) -> str:
    """Safety or "My watches" for a custom watch.

    Set when the watch was made (leak, smoke, door suggestions); otherwise a
    watch over leak, smoke, gas or CO sensors that alerts on "on" is Safety.
    """
    if spec.group in (GROUP_SAFETY, GROUP_WATCHES):
        return spec.group
    entities = explicit_entities(spec.target)
    if (
        spec.condition == CONDITION_STATE_IS
        and entities
        and all(
            e.startswith("binary_sensor.")
            and registry_class(hass, e) in SAFETY_WATCH_CLASSES
            for e in entities
        )
    ):
        return GROUP_SAFETY
    return GROUP_WATCHES


def check_defs(hass: HomeAssistant, options: Mapping[str, Any]) -> list[CheckDef]:
    """Every check of the enabled watches (at most 64), in a stable order."""
    lang = describe.language(hass)
    presets = options.get(CONF_PRESETS) or {}
    defs: list[CheckDef] = []
    for key in ALL_PRESETS:
        if key == PRESET_ALIVE or not presets.get(key):
            continue
        if key == PRESET_DEVICE_HEALTH:
            defs += [
                CheckDef(
                    GROUP_DEVICES_OFFLINE,
                    GROUP_DEVICES_OFFLINE,
                    describe.text(lang, "check_devices_offline"),
                    ORIGIN_PRESET,
                ),
                CheckDef(
                    GROUP_BATTERIES_LOW,
                    GROUP_BATTERIES_LOW,
                    describe.text(lang, "check_batteries_low"),
                    ORIGIN_PRESET,
                ),
                CheckDef(
                    GROUP_BATTERIES_CRITICAL,
                    GROUP_BATTERIES_CRITICAL,
                    describe.text(lang, "check_batteries_critical"),
                    ORIGIN_PRESET,
                ),
            ]
            continue
        defs.append(
            CheckDef(
                LEGACY_KEYS[key],
                GROUP_DEVICES_OFFLINE if key == PRESET_ZIGBEE else GROUP_SYSTEM,
                describe.text(lang, f"preset_{key}"),
                ORIGIN_PRESET,
            )
        )
    for raw in options.get(CONF_WATCHES) or []:
        spec = WatchSpec.from_dict(raw)
        defs.append(
            CheckDef(
                spec.key,
                watch_group(hass, spec),
                spec.name,
                ORIGIN_WATCH,
                paused=spec.waiting,
                waiting_since=spec.waiting_since,
            )
        )
    return defs[:MAX_CHECKS]


async def async_instance_hash(hass: HomeAssistant) -> str:
    """The full sha256 of Home Assistant's instance id (64 hex)."""
    uuid = await instance_id.async_get(hass)
    return hashlib.sha256(uuid.encode()).hexdigest()


def home_name(hass: HomeAssistant) -> str:
    """The home's name ("Home" when unnamed), at most 120 characters."""
    return clean_text(hass.config.location_name or "", 120) or "Home"


def registration_body(
    hass: HomeAssistant,
    instance: str,
    options: Mapping[str, Any],
    claim: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The body of ``POST /homes`` (strict on the server: known fields only)."""
    body: dict[str, Any] = {
        "platform": "home_assistant",
        "instance_id": instance,
        "name": home_name(hass),
        "platform_version": ha_version[:40],
        "integration_version": VERSION,
        "time_zone": str(hass.config.time_zone),
        "language": hass.config.language or "en",
        "checks": [d.registration() for d in check_defs(hass, options)],
    }
    if claim:
        body["claim"] = dict(claim)
    return body


def legacy_claim(
    data: Mapping[str, Any], checks: Sequence[Mapping[str, Any]]
) -> dict[str, Any] | None:
    """The claim of the monitors this install made before 0.6.0 (None: none).

    The "Home Assistant online" monitor becomes the home; each other monitor
    is linked to the check of its watch (Device health → devices offline).
    """
    heartbeats: Mapping[str, Any] = data.get(CONF_HEARTBEATS) or {}
    keys = {str(c["key"]) for c in checks}
    linked: dict[str, str] = {}
    alive = ""
    for key, ref in heartbeats.items():
        monitor_id = (
            str(ref.get("monitor_id") or "") if isinstance(ref, Mapping) else ""
        )
        if not monitor_id:
            continue
        if key == PRESET_ALIVE:
            alive = monitor_id
            continue
        check_key = LEGACY_KEYS.get(key, key)
        if check_key in keys and monitor_id not in linked.values():
            linked[check_key] = monitor_id
    if not alive and not linked:
        return None
    claim: dict[str, Any] = {"legacy_monitor_ids": linked}
    if alive and alive not in linked.values():
        claim["alive_monitor_id"] = alive
    return claim


def home_data(home: Home, *, mode: str, previous: Mapping[str, Any]) -> dict[str, Any]:
    """What the entry keeps about its home (never the ping URL in logs)."""
    return {
        **previous,
        "id": home.id,
        "monitor_id": home.monitor_id,
        "ping_url": home.ping_url or str(previous.get("ping_url") or ""),
        "state": home.state,
        "alive_seconds": home.alive_seconds
        or int(previous.get("alive_seconds") or ALIVE_PERIOD_SECONDS),
        "silence_seconds": home.silence_seconds,
        "dashboard_url": home.dashboard_url,
        "claim": home.claim.status if home.claim else str(previous.get("claim") or ""),
        "mode": mode,
    }


def is_home_mode(entry: ConfigEntry[Any]) -> bool:
    """One report for every watch (else a monitor per watch, as in 0.5)."""
    data = entry.data.get(CONF_HOME) or {}
    return bool(data.get("ping_url")) and data.get("mode") == MODE_HOME


# Safety sensors by kind, for "What's watched" (the suggestion kinds).
SAFETY_KINDS: Final = {
    "moisture": "leak",
    "smoke": "smoke",
    "gas": "smoke",
    "carbon_monoxide": "smoke",
    "safety": "smoke",
    "door": "doors",
    "window": "doors",
    "opening": "doors",
    "garage_door": "garage",
}


def watched_lines(hass: HomeAssistant, options: Mapping[str, Any]) -> list[str]:
    """What the home's report covers, one line per group ("Safety: …")."""
    from .discovery import battery_count, found_label  # noqa: PLC0415

    lang = describe.language(hass)
    presets = options.get(CONF_PRESETS) or {}
    lines: list[str] = []
    kinds: dict[str, set[str]] = {}
    watches = 0
    for raw in options.get(CONF_WATCHES) or []:
        spec = WatchSpec.from_dict(raw)
        if watch_group(hass, spec) != GROUP_SAFETY:
            watches += 1
            continue
        for entity_id in explicit_entities(spec.target):
            kind = SAFETY_KINDS.get(registry_class(hass, entity_id) or "", "")
            if kind:
                kinds.setdefault(kind, set()).add(entity_id)
    if kinds:
        lines.append(
            describe.text(
                lang,
                "watched_safety",
                items=", ".join(
                    found_label(lang, kind, len(ids))
                    for kind, ids in sorted(kinds.items())
                ),
            )
        )
    if presets.get(PRESET_DEVICE_HEALTH):
        health = DeviceHealthEvaluator(hass, PRESET_DEVICE_HEALTH, "", options)
        lines.append(
            describe.text(
                lang,
                "watched_devices",
                devices=describe.plural(lang, "device", health.watched_count),
                batteries=describe.plural(lang, "battery_device", battery_count(hass)),
            )
        )
    system = [
        describe.text(lang, text)
        for key, text in (
            (PRESET_BACKUPS, "watched_backups"),
            (PRESET_SYSTEM_HEALTH, "watched_updates"),
            (PRESET_ZIGBEE, "watched_zigbee"),
        )
        if presets.get(key)
    ]
    if system:
        lines.append(describe.text(lang, "watched_system", items=", ".join(system)))
    if watches:
        lines.append(describe.text(lang, "watched_watches", count=watches))
    return lines or [describe.text(lang, "watched_nothing")]


# ------------------------------------------------------------------ verdicts


def _plain(item: ReportItem) -> Item:
    return Item(
        ok=item.ok,
        name=item.name,
        id=item.id or "",
        area=item.area or "",
        kind=item.kind,
        state=item.state or "",
        since=item.since,
        icon=item.icon or "",
        device_class=item.device_class or "",
        integration=item.integration or "",
    )


def _battery(item: ReportItem) -> Item | None:
    """A battery item with its level (a binary low battery has no %)."""
    if item.pct is None or item.level is None:
        return None
    return replace(
        _plain(item),
        battery=Battery(pct=item.pct, level=item.level, safety=bool(item.safety)),
    )


def _rows(result: WatchResult) -> list[ReportItem]:
    """What WatchFor gets: no grouped members, nothing left uncounted."""
    return [i for i in result.items if i.group is None and not i.quiet]


@dataclass(slots=True)
class _Track:
    """A check's history as far as the report needs it."""

    status: str = STATUS_UNKNOWN
    since: datetime | None = None
    problem_since: datetime | None = None
    summary: str = ""
    cause: str = ""
    last: LastProblem | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "since": self.since.isoformat() if self.since else None,
            "problem_since": self.problem_since.isoformat()
            if self.problem_since
            else None,
            "summary": self.summary,
            "cause": self.cause,
            "last": {
                "at": self.last.at.isoformat(),
                "cleared_at": self.last.cleared_at.isoformat(),
                "summary": self.last.summary,
                "cause": self.last.cause,
            }
            if self.last
            else None,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> _Track:
        last = data.get("last")
        at = cleared = None
        if isinstance(last, Mapping):
            at = dt_util.parse_datetime(str(last.get("at") or ""))
            cleared = dt_util.parse_datetime(str(last.get("cleared_at") or ""))
        status = str(data.get("status") or STATUS_UNKNOWN)
        return cls(
            status=status if status in (STATUS_OK, STATUS_PROBLEM) else STATUS_UNKNOWN,
            since=dt_util.parse_datetime(str(data.get("since") or "")),
            problem_since=dt_util.parse_datetime(str(data.get("problem_since") or "")),
            summary=str(data.get("summary") or ""),
            cause=str(data.get("cause") or ""),
            last=LastProblem(
                at=at,
                cleared_at=cleared,
                summary=str(last.get("summary") or ""),
                cause=str(last.get("cause") or ""),
            )
            if at is not None and cleared is not None and isinstance(last, Mapping)
            else None,
        )


# ------------------------------------------------------------------- channel


class HomeChannel:
    """The home of one config entry: registration, verdicts and reports."""

    def __init__(self, manager: HeartbeatManager) -> None:
        """Read what the entry knows about its home; nothing starts yet."""
        self.manager = manager
        self.hass = manager.hass
        self.entry = manager.entry
        self.active = is_home_mode(manager.entry)
        self.instance = ""
        # A new id at every start or load, never stored (≥ 96 random bits):
        # WatchFor drops late reports of the boots it saw replaced.
        self.boot = secrets.token_urlsafe(16)
        self.seq = 0
        self._store: Store[dict[str, Any]] = Store(
            self.hass, STORE_VERSION, f"{DOMAIN}.home_{self.entry.entry_id}"
        )
        self._tracks: dict[str, _Track] = {}
        # Schedule ("happens by") watches: when it last happened, and the
        # deadline it missed (a problem until it happens again).
        self._occurred: dict[str, datetime] = {}
        self._missed: dict[str, datetime] = {}
        self._latest: dict[str, Check] = {}
        self._started_at = dt_util.utcnow()
        self._loaded = time.monotonic()
        # Sending.
        self._change_at: float | None = None
        self._last_attempt = 0.0
        self._last_delivered: float | None = None
        self._wait_until = 0.0
        self._backoff = 0.0
        self._general: deque[float] = deque()
        self._safety: deque[float] = deque()
        self._sent_fp: dict[str, tuple[Any, ...]] = {}
        self._sent_status: dict[str, str] = {}
        self._timer: CALLBACK_TYPE | None = None
        self._timer_at: float | None = None
        self._busy = False
        self._stopped = False
        self._unsubs: list[CALLBACK_TYPE] = []
        self._next_verify = 0.0
        self._register_after: datetime | None = None
        self._registering = False
        # For diagnostics and the card.
        self.reports_sent = 0
        self.coalesced = 0
        self.last_result: str | None = None
        self.last_report_at: datetime | None = None
        self.last_error: str | None = None

    # ------------------------------------------------------------ lifecycle

    @property
    def data(self) -> Mapping[str, Any]:
        """What the entry keeps about its home."""
        return self.entry.data.get(CONF_HOME) or {}

    @property
    def home_id(self) -> str:
        """The home's id in WatchFor ("" before registration)."""
        return str(self.data.get("id") or "")

    @property
    def monitor_id(self) -> str:
        """The home monitor (the restart window covers it)."""
        return str(self.data.get("monitor_id") or "")

    async def async_start(self) -> None:
        """Load the history; in home mode sync the checks and start reporting."""
        self.instance = await async_instance_hash(self.hass)
        stored = await self._store.async_load() or {}
        for key, raw in (stored.get("tracks") or {}).items():
            if isinstance(raw, Mapping):
                self._tracks[str(key)] = _Track.from_dict(raw)
        for name, target in (("occurred", self._occurred), ("missed", self._missed)):
            for key, value in (stored.get(name) or {}).items():
                if when := dt_util.parse_datetime(str(value)):
                    target[str(key)] = when
        self._unsubs.append(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_HOME_STATE.format(self.entry.entry_id),
                self._state_heard,
            )
        )
        if self.active:
            self._sync_issues(str(self.data.get("state") or ""))
            self.manager.background(self.async_sync_checks(), "watchfor home checks")
            return
        if self.data.get("unmerged"):
            return
        if self.manager.can_write:
            self.manager.background(self.async_register(), "watchfor home")

    @callback
    def stop(self) -> None:
        """Send nothing more (entry unload)."""
        self._stopped = True
        self._cancel_timer()
        while self._unsubs:
            self._unsubs.pop()()

    def _save(self) -> None:
        self._store.async_delay_save(self._stored, STORE_SAVE_DELAY)

    def _stored(self) -> dict[str, Any]:
        return {
            "tracks": {k: t.as_dict() for k, t in self._tracks.items()},
            "occurred": {k: v.isoformat() for k, v in self._occurred.items()},
            "missed": {k: v.isoformat() for k, v in self._missed.items()},
        }

    @callback
    def _set_data(self, **changes: Any) -> None:
        data = {**self.data, **changes}
        self.hass.config_entries.async_update_entry(
            self.entry, data={**self.entry.data, CONF_HOME: data}
        )

    @callback
    def _switch(self, mode: str, why: str) -> None:
        """Change mode: the entry reloads and starts over in the new one."""
        LOGGER.info("WatchFor home: %s, %s mode from now on", why, mode)
        self._set_data(mode=mode)
        self.hass.config_entries.async_schedule_reload(self.entry.entry_id)

    # --------------------------------------------------------- registration

    def _idempotency_key(self, body: Mapping[str, Any], now: datetime) -> str:
        """One key per attempt (the client's own retries reuse it).

        Asking again later (a deferred claim) is a new request with a fresh
        answer, not the cached first one.
        """
        raw = json.dumps(
            [
                self.entry.entry_id,
                body.get("claim"),
                body.get("instance_id"),
                int(now.timestamp()),
            ],
            sort_keys=True,
        )
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    async def async_register(self) -> None:
        """``POST /homes`` with the claim of this install's monitors.

        Organizations without homes answer 404 (or 403 for a key that may
        not): legacy mode, asked again in 6 hours. A deferred or blocked claim
        keeps legacy mode and also starts the home's alive ping, whose answer
        says when the home becomes active.
        """
        now = dt_util.utcnow()
        if (
            self._registering
            or self._stopped
            or (self._register_after is not None and now < self._register_after)
        ):
            return
        self._registering = True
        try:
            await self._async_register(now)
        finally:
            self._registering = False

    async def _async_register(self, now: datetime) -> None:
        body = registration_body(self.hass, self.instance, self.entry.options)
        claim = legacy_claim(self.entry.data, body["checks"])
        if claim is not None:
            body["claim"] = claim
        try:
            home = await self.manager.client.create_home(
                body, idempotency_key=self._idempotency_key(body, now)
            )
        except (WatchForNotFoundError, WatchForForbiddenError) as err:
            LOGGER.debug("No homes in WatchFor yet (%s): a monitor per watch", err)
            self._register_after = now + REGISTER_RETRY
            return
        except WatchForConflictError:
            # claim_blocked: WatchFor changed nothing (no home, no monitor);
            # the monitors per watch go on, Repairs says why.
            LOGGER.info("WatchFor could not group the watches into one home yet")
            self._blocked(True)
            self._register_after = now + REGISTER_RETRY
            return
        except WatchForError as err:
            LOGGER.debug("Could not register the home: %s", err)
            self._register_after = now + (
                REGISTER_RETRY
                if err.status is not None and 400 <= err.status < 500
                else REGISTER_RETRY_SOON
            )
            return
        self._blocked(False)
        if not home.id or not home.ping_url:
            self._register_after = now + REGISTER_RETRY
            LOGGER.debug("WatchFor answered POST /homes without a home")
            return
        status = home.claim.status if home.claim else ""
        # Deferred: asked again in 30 minutes, until the answer says linked
        # (or the home's alive ping says active, or a legacy token says 410).
        self._register_after = now + (
            REGISTER_RETRY_SOON if status == CLAIM_DEFERRED else REGISTER_RETRY
        )
        self._set_data(**home_data(home, mode=MODE_LEGACY, previous=self.data))
        self._sync_issues(home.state)
        if claim is None:
            # Nothing to keep fed: one channel at once.
            self._switch(MODE_HOME, "home registered")
            return
        if status == CLAIM_LINKED and await self._async_confirm_active():
            return
        # Deferred (or linked but not active yet): the home's own alive ping
        # runs next to the legacy pings and tells the state.
        from .heartbeats import async_ensure_alive_pinger  # noqa: PLC0415

        async_ensure_alive_pinger(self.hass, self.entry)

    async def _async_confirm_active(self) -> bool:
        """``GET /homes/{id}``: active → home mode. True when switched."""
        try:
            home = await self.manager.client.get_home(self.home_id)
        except WatchForNotFoundError:
            self._home_gone()
            return False
        except WatchForError as err:
            LOGGER.debug("Could not read the home: %s", err)
            return False
        self._set_data(state=home.state)
        self._sync_issues(home.state)
        if home.state == STATE_ACTIVE:
            self._switch(MODE_HOME, "the home is active")
            return True
        return False

    @callback
    def _state_heard(self, state: str) -> None:
        """The alive ping's answer: a new home state (or "gone")."""
        if state == "gone":
            self.manager.background(self._async_verify(force=True), "watchfor home")
            return
        if state != self.data.get("state"):
            self._set_data(state=state)
        self._sync_issues(state)
        if not self.active and state == STATE_ACTIVE:
            self.manager.background(self._async_confirm_active(), "watchfor home")

    @callback
    def legacy_retired(self) -> None:
        """A monitor per watch answered 410: it was grouped into the home."""
        if self.home_id and self.data.get("ping_url"):
            self._switch(MODE_HOME, "a watch's own monitor was retired (410)")
            return
        LOGGER.warning(
            "A WatchFor monitor of this Home Assistant was grouped into a home "
            "this install doesn't know; it is no longer pinged"
        )

    async def _async_verify(self, *, force: bool = False) -> None:
        """Ask WatchFor whether the home still exists (unmerged, deleted)."""
        now = time.monotonic()
        if not self.home_id or (not force and now < self._next_verify):
            return
        self._next_verify = now + VERIFY_SECONDS
        try:
            home = await self.manager.client.get_home(self.home_id)
        except WatchForNotFoundError:
            self._home_gone()
            return
        except WatchForError as err:
            LOGGER.debug("Could not read the home: %s", err)
            return
        if home.state != self.data.get("state"):
            self._set_data(state=home.state)
        self._sync_issues(home.state)

    @callback
    def _home_gone(self) -> None:
        """The home is gone from WatchFor (unmerged or deleted): legacy mode."""
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{ISSUE_UNMERGED}_{self.entry.entry_id}",
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_UNMERGED,
            translation_placeholders={"organization": self.entry.title},
            data={"entry_id": self.entry.entry_id},
        )
        ir.async_delete_issue(
            self.hass, DOMAIN, f"{ISSUE_WAITING_FOR_SLOT}_{self.entry.entry_id}"
        )
        was_active = self.active
        self._set_data(unmerged=True, mode=MODE_LEGACY, state="")
        if was_active:
            self._switch(MODE_LEGACY, "the home is no longer in WatchFor")

    @callback
    def _sync_issues(self, state: str) -> None:
        """Waiting for a free slot: a Repairs note while it lasts."""
        issue_id = f"{ISSUE_WAITING_FOR_SLOT}_{self.entry.entry_id}"
        if state != STATE_WAITING_FOR_SLOT:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_WAITING_FOR_SLOT,
            translation_placeholders={"organization": self.entry.title},
            learn_more_url="https://watchfor.io/pricing",
        )

    @callback
    def _blocked(self, blocked: bool) -> None:
        """A claim WatchFor could not carry over (alerting not reproducible)."""
        issue_id = f"{ISSUE_BLOCKED}_{self.entry.entry_id}"
        if not blocked:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_BLOCKED,
            translation_placeholders={
                "url": self.manager.client.dashboard_url("/homes")
            },
        )

    async def async_sync_checks(self) -> None:
        """``PUT /homes/{id}/checks`` when the list changed since the last time."""
        defs = [d.with_pause() for d in check_defs(self.hass, self.entry.options)]
        signature = hashlib.sha256(
            json.dumps(defs, sort_keys=True).encode()
        ).hexdigest()[:16]
        if signature == self.data.get("checks_sig") or not self.manager.can_write:
            return
        try:
            await self.manager.client.put_home_checks(self.home_id, defs)
        except WatchForNotFoundError:
            self._home_gone()
            return
        except WatchForError as err:
            LOGGER.debug("Could not update the home's checks: %s", err)
            return
        self._set_data(checks_sig=signature)

    # -------------------------------------------------------------- verdicts

    def safety_devices(self) -> set[str]:
        """Devices with a leak, smoke or door sensor a Safety watch watches."""
        registry = er.async_get(self.hass)
        devices: set[str] = set()
        for runner in self.manager.runners.values():
            evaluator = runner.evaluator
            if (
                not isinstance(evaluator, CustomEvaluator)
                or watch_group(self.hass, evaluator.spec) != GROUP_SAFETY
            ):
                continue
            for entity_id in evaluator.entity_ids:
                entry = registry.async_get(entity_id)
                if (
                    entry is not None
                    and entry.device_id
                    and (entry.device_class or entry.original_device_class)
                    in SAFETY_DEVICE_CLASSES
                ):
                    devices.add(entry.device_id)
        return devices

    def _defs(self) -> dict[str, CheckDef]:
        return {d.key: d for d in check_defs(self.hass, self.entry.options)}

    def _include_ok(self) -> bool:
        return bool(self.entry.options.get(CONF_REPORT_OK_ITEMS, True))

    def checks_of(self, runner: Runner, now: datetime) -> list[Check]:
        """The verdicts of one watch (device health: three)."""
        defs = self._defs()
        evaluator = runner.evaluator
        if isinstance(evaluator, DeviceHealthEvaluator):
            return self._device_checks(runner, evaluator, defs)
        key = LEGACY_KEYS.get(runner.key, runner.key)
        definition = defs.get(key)
        if definition is None:
            return []
        base = Check(
            key=key,
            group=definition.group,
            name=definition.name,
            status=STATUS_UNKNOWN,
            origin=definition.origin,
        )
        if isinstance(evaluator, CustomEvaluator) and evaluator.spec.is_schedule:
            return [self._schedule_check(base, evaluator.spec, now)]
        result = runner.result
        if result is None:
            return [base]
        if result.waiting:
            return [replace(base, status=STATUS_PAUSED, summary=result.reason)]
        severity = ""
        if isinstance(evaluator, CustomEvaluator):
            severity = evaluator.spec.severity
        ok = result.ok
        if ok is None and result.hold:
            track = self._tracks.get(key)
            ok = (
                None
                if track is None or track.status == STATUS_UNKNOWN
                else (track.status == STATUS_OK)
            )
        if result.silent:
            ok = True
        if ok is None:
            return [replace(base, status=STATUS_UNKNOWN, summary=result.reason)]
        rows = _rows(result)
        items = [_plain(i) for i in rows if not i.ok or self._include_ok()]
        gone = not ok and (result.gone_only or (result.silent and result.gone == "all"))
        return [
            replace(
                base,
                status=STATUS_OK if ok else STATUS_PROBLEM,
                summary=result.reason,
                cause=CAUSE_SENSORS_GONE if gone else "",
                severity=(result.severity or severity)
                if result.gone_only
                else ("" if ok else severity),
                fix_url=REPAIRS_URL if gone else "",
                counts=(
                    sum(1 for i in rows if not i.ok),
                    sum(1 for i in rows if i.ok),
                ),
                items=tuple(items),
            )
        ]

    def _device_checks(
        self,
        runner: Runner,
        evaluator: DeviceHealthEvaluator,
        defs: Mapping[str, CheckDef],
    ) -> list[Check]:
        lang = describe.language(self.hass)
        result = runner.result
        split = evaluator.split
        rows = _rows(result) if result is not None else []
        include_ok = self._include_ok()
        offline_kinds = (KIND_DEVICE, KIND_COORDINATOR, KIND_INTEGRATION)
        offline = [
            _plain(i)
            for i in rows
            if i.kind in offline_kinds and (not i.ok or include_ok)
        ]
        batteries = [
            (i, b)
            for i in rows
            if i.kind == KIND_BATTERY and (b := _battery(i)) is not None
        ]
        low = [b for i, b in batteries if i.level != LEVEL_CRITICAL]
        critical = [b for i, b in batteries if i.level == LEVEL_CRITICAL]
        undecided = result is None or (split.hold and result.ok is not False)

        def status(problems: bool) -> str:
            if problems:
                return STATUS_PROBLEM
            return STATUS_UNKNOWN if undecided else STATUS_OK

        checks: list[Check] = []
        if (d := defs.get(GROUP_DEVICES_OFFLINE)) is not None:
            problem = bool(split.offline) and result is not None
            checks.append(
                Check(
                    key=d.key,
                    group=d.group,
                    name=d.name,
                    origin=d.origin,
                    status=status(problem),
                    severity="warning" if problem else "",
                    summary=". ".join(
                        [*split.offline, *split.notes]
                        if problem
                        else [
                            describe.text(
                                lang,
                                "devices_online",
                                devices=describe.plural(lang, "device", split.devices),
                            ),
                            *split.notes,
                        ]
                    ),
                    counts=(
                        split.offline_problems,
                        max(split.devices - split.offline_problems, 0),
                    ),
                    items=tuple(offline),
                )
            )
        if (d := defs.get(GROUP_BATTERIES_LOW)) is not None:
            problem = bool(split.low) and result is not None
            if problem:
                summary = describe.text(
                    lang,
                    "batteries_low",
                    count=len(split.low),
                    items=describe.join_items(lang, list(split.low)),
                )
            elif split.batteries:
                summary = describe.text(lang, "batteries_ok", count=split.batteries)
            else:
                summary = describe.text(lang, "batteries_none")
            checks.append(
                Check(
                    key=d.key,
                    group=d.group,
                    name=d.name,
                    origin=d.origin,
                    status=status(problem),
                    severity="warning" if problem else "",
                    summary=summary,
                    counts=(
                        len(split.low),
                        max(split.batteries - len(split.low) - len(split.critical), 0),
                    ),
                    items=tuple(
                        b
                        for b in low
                        if b.battery is not None and (not b.ok or include_ok)
                    ),
                )
            )
        if (d := defs.get(GROUP_BATTERIES_CRITICAL)) is not None:
            problem = bool(split.critical) and result is not None
            checks.append(
                Check(
                    key=d.key,
                    group=d.group,
                    name=d.name,
                    origin=d.origin,
                    status=status(problem),
                    severity="critical" if problem else "",
                    summary=describe.text(
                        lang,
                        "batteries_critical",
                        count=len(split.critical),
                        items=describe.join_items(lang, list(split.critical)),
                    )
                    if problem
                    else describe.text(lang, "batteries_none_critical"),
                    counts=(
                        len(split.critical),
                        max(split.batteries - len(split.critical), 0),
                    ),
                    items=tuple(critical),
                )
            )
        return checks

    def _schedule_check(self, base: Check, spec: WatchSpec, now: datetime) -> Check:
        """A "must happen by" watch, judged here (0.5 left it to WatchFor).

        A deadline that passes while Home Assistant runs without the event
        since the deadline before is a problem until it happens again.
        """
        lang = describe.language(self.hass)
        key = base.key
        hour, _, minute = spec.deadline.partition(":")
        grace = timedelta(minutes=max(spec.for_minutes, 1))
        local = dt_util.as_local(now)
        deadline = local.replace(
            hour=int(hour), minute=int(minute or 0), second=0, microsecond=0
        )
        if deadline + grace > local:
            deadline -= timedelta(days=1)
        deadline_utc = dt_util.as_utc(deadline)
        occurred = self._occurred.get(key)
        missed = self._missed.get(key)
        if missed is not None and occurred is not None and occurred > missed:
            missed = None
            self._missed.pop(key, None)
            self._save()
        if (
            missed is None
            and deadline_utc + grace >= self._started_at
            and (
                occurred is None or occurred <= deadline_utc + grace - timedelta(days=1)
            )
        ):
            missed = deadline_utc
            self._missed[key] = missed
            self._save()
        time_text = f"{int(hour):02d}:{int(minute or 0):02d}"
        if missed is not None:
            return replace(
                base,
                status=STATUS_PROBLEM,
                severity=spec.severity,
                summary=describe.text(lang, "schedule_missed", time=time_text),
                counts=(1, 0),
                items=(
                    Item(
                        ok=False,
                        name=spec.name,
                        kind=KIND_EVENT,
                        since=dt_util.as_utc(missed),
                    ),
                ),
            )
        if occurred is not None:
            summary = describe.text(
                lang,
                "schedule_happened",
                time=describe.format_time(occurred, now),
            )
        else:
            summary = describe.text(lang, "schedule_expected", time=time_text)
        return replace(base, status=STATUS_OK, summary=summary, counts=(0, 1))

    @callback
    def occurrence(self, runner: Runner) -> None:
        """A "must happen by" watch's event happened."""
        self._occurred[LEGACY_KEYS.get(runner.key, runner.key)] = dt_util.utcnow()
        self._save()
        self.observe(runner)

    # ------------------------------------------------------------ observing

    def _track(self, check: Check, now: datetime) -> Check:
        """Remember transitions; add ``since`` and a recent ``last_problem``."""
        track = self._tracks.setdefault(check.key, _Track())
        status = check.status
        changed = False
        if status in (STATUS_OK, STATUS_PROBLEM) and status != track.status:
            if status == STATUS_PROBLEM:
                track.problem_since = track.problem_since or now
            elif track.problem_since is not None:
                track.last = LastProblem(
                    at=track.problem_since,
                    cleared_at=now,
                    summary=track.summary[:200],
                    cause=track.cause,
                )
                track.problem_since = None
            track.status = status
            track.since = now
            changed = True
        if status == STATUS_PROBLEM and (
            track.summary != check.summary or track.cause != check.cause
        ):
            track.summary, track.cause = check.summary, check.cause
            changed = True
        if changed:
            self._save()
        last = track.last
        recent = (
            last
            if last is not None
            and status == STATUS_OK
            and (now - last.cleared_at).total_seconds() <= LAST_PROBLEM_SECONDS
            else None
        )
        since = track.since if status in (STATUS_OK, STATUS_PROBLEM) else None
        return replace(
            check,
            since=since if check.since is None else check.since,
            last_problem=recent,
        )

    @staticmethod
    def _fingerprint(check: Check) -> tuple[Any, ...]:
        """What makes a report worth sending now (not a battery's 1 %)."""
        return (
            check.status,
            check.cause,
            check.summary,
            check.name,
            check.group,
            tuple(sorted(i.id or i.name for i in check.items if not i.ok)),
        )

    @callback
    def observe(self, runner: Runner) -> None:
        """A watch was evaluated: remember its verdicts; send a change soon."""
        now = dt_util.utcnow()
        for check in self.checks_of(runner, now):
            tracked = self._track(check, now)
            self._latest[check.key] = tracked
            if self._fingerprint(tracked) != self._sent_fp.get(check.key):
                self.request_change()

    def current_checks(self, now: datetime) -> list[Check]:
        """Every configured check as known now (unknown until evaluated)."""
        result: list[Check] = []
        for definition in self._defs().values():
            check = self._latest.get(definition.key)
            if check is None:
                check = Check(
                    key=definition.key,
                    group=definition.group,
                    name=definition.name,
                    status=STATUS_PAUSED if definition.paused else STATUS_UNKNOWN,
                    origin=definition.origin,
                )
            elif check.last_problem is not None and (
                (now - check.last_problem.cleared_at).total_seconds()
                > LAST_PROBLEM_SECONDS
            ):
                check = replace(check, last_problem=None)
            result.append(check)
        return result

    @callback
    def tick(self) -> None:
        """Every minute: schedule deadlines, the 10-minute refresh, the home."""
        if self._stopped:
            return
        if not self.active:
            if self.manager.can_write and not self.data.get("unmerged"):
                self.manager.background(self.async_register(), "watchfor home")
            return
        for runner in self.manager.runners.values():
            evaluator = runner.evaluator
            if isinstance(evaluator, CustomEvaluator) and evaluator.spec.is_schedule:
                self.observe(runner)
        self._plan()
        self.manager.background(self._async_verify(), "watchfor home check")

    # --------------------------------------------------------------- sending

    @callback
    def request_change(self) -> None:
        """Something changed: a report within 3 s (debounced, newest wins)."""
        if self._change_at is None:
            self._change_at = time.monotonic()
        self._plan()

    @callback
    def request_refresh(self) -> None:
        """Send everything now (start-up, a switch of mode)."""
        self._last_delivered = None
        self._plan()

    def _room(self, window: deque[float], limit: int, now: float) -> float:
        """When fewer than ``limit`` reports went in the last 60 s."""
        while window and window[0] <= now - 60:
            window.popleft()
        return now if len(window) < limit else window[-limit] + 60

    def _safety_news(self) -> bool:
        """A Safety check's status differs from what WatchFor was last told."""
        if self._last_delivered is None:
            return False
        return any(
            check.group == GROUP_SAFETY
            and self._sent_status.get(key, STATUS_UNKNOWN) != check.status
            and (key in self._sent_status or check.status == STATUS_PROBLEM)
            for key, check in self._latest.items()
        )

    def _due(self, now: float) -> float:
        """When the next report may go (debounce, gap, Retry-After, budget).

        Safety news may also use the safety reserve; anything else waits for
        the general budget (the newest report then goes: nothing is lost).
        """
        refresh_at = (
            self._last_delivered + REFRESH_SECONDS
            if self._last_delivered is not None
            else now
        )
        at = refresh_at
        if self._change_at is not None:
            at = min(
                at,
                max(
                    self._change_at + CHANGE_DEBOUNCE_SECONDS,
                    self._last_attempt + MIN_GAP_SECONDS,
                ),
            )
        room = self._room(self._general, GENERAL_PER_MINUTE, now)
        if self._change_at is not None and self._safety_news():
            room = min(room, self._room(self._safety, SAFETY_PER_MINUTE, now))
        return max(
            at, self._wait_until, room, self._loaded + FIRST_REPORT_AFTER_LOAD_SECONDS
        )

    @callback
    def _plan(self) -> None:
        if self._stopped:
            return
        now = time.monotonic()
        at = self._due(now)
        if self._timer is not None and self._timer_at is not None:
            if self._timer_at <= at:
                return
            self._cancel_timer()
        self._timer_at = at
        self._timer = async_call_later(
            self.hass,
            max(at - now, 0.0),
            HassJob(self._fire, "watchfor home report", cancel_on_shutdown=True),
        )

    @callback
    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer()
        self._timer = None
        self._timer_at = None

    @callback
    def _fire(self, _: datetime) -> None:
        self._timer = None
        self._timer_at = None
        self.manager.background(self._async_run(), "watchfor home report")

    async def _async_run(self) -> None:
        if self._busy or self._stopped:
            return
        self._busy = True
        try:
            now = time.monotonic()
            if self.manager.paused:
                # New options are loading: the reloaded entry reports at once.
                self._wait_until = now + MIN_GAP_SECONDS
            elif now >= self._due(now):
                await self._async_send(now)
        finally:
            self._busy = False
        self._plan()

    def _summary(self, checks: Sequence[Check]) -> str:
        lang = describe.language(self.hass)
        home = home_name(self.hass)
        problems = [c for c in order_checks(checks) if c.status == STATUS_PROBLEM]
        if problems:
            return describe.text(
                lang,
                "home_problems",
                home=home,
                count=len(problems),
                names=", ".join(c.name for c in problems),
            )
        return describe.text(lang, "home_ok", home=home, count=len(checks))

    def source(self) -> Source:
        """The report's ``source``."""
        return Source(
            name=home_name(self.hass),
            version=VERSION,
            instance=self.instance,
            platform_version=ha_version,
            time_zone=str(self.hass.config.time_zone),
            language=self.hass.config.language or "",
        )

    def build(
        self, mode: str, priority: bool, now: datetime
    ) -> tuple[str, list[Check]]:
        """The report body (and the checks in it) as of now."""
        checks = self.current_checks(now)
        self.seq += 1
        body = build_home_report(
            summary=self._summary(checks),
            mode=mode,
            sent_at_ms=int(now.timestamp() * 1000),
            source=self.source(),
            checks=checks,
            priority=priority,
            boot=self.boot,
            seq=self.seq,
        )
        return body, checks

    async def _async_send(self, now: float) -> None:
        ping_url = str(self.data.get("ping_url") or "")
        # The first report since start-up is a refresh (the whole home anew).
        change = self._change_at is not None and self._last_delivered is not None
        mode = MODE_CHANGE if change else MODE_REFRESH
        utc = dt_util.utcnow()
        # At most 4 safety reports a minute: more safety news goes plain.
        priority = (
            change
            and self._safety_news()
            and self._room(self._safety, SAFETY_PER_MINUTE, now) <= now
        )
        if not priority and self._room(self._general, GENERAL_PER_MINUTE, now) > now:
            # The general budget is used up and this is no safety news.
            return
        body, checks = self.build(mode, priority, utc)
        (self._safety if priority else self._general).append(now)
        self._last_attempt = now
        self._change_at = None
        try:
            answer = await send_home_ping(
                self.manager.session,
                ping_url,
                body,
                priority=priority,
                user_agent=USER_AGENT,
            )
        except WatchForRateLimitError as err:
            self._not_sent("rate_limited", now, err.retry_after or RATE_LIMIT_SECONDS)
            return
        except WatchForConnectionError:
            self._not_sent("connection", now, RETRY_SECONDS)
            return
        except WatchForError as err:
            if err.status in (404, 410):
                self._not_sent(str(err.status), now, RETRY_SECONDS)
                async_dispatcher_send(
                    self.hass, SIGNAL_HOME_STATE.format(self.entry.entry_id), "gone"
                )
                return
            if err.status is None or err.status >= 500:
                self._not_sent(str(err.status), now, RETRY_SECONDS)
                return
            self._backoff = min(
                max(self._backoff * 2, RETRY_SECONDS), REFUSED_BACKOFF_MAX
            )
            self._not_sent(str(err.status), now, self._backoff)
            LOGGER.warning("WatchFor refused the home report (HTTP %s)", err.status)
            return
        self._backoff = 0.0
        self.reports_sent += 1
        self.last_error = None
        self.last_report_at = utc
        self._last_delivered = now
        self._sent_fp = {c.key: self._fingerprint(c) for c in checks}
        self._sent_status = {c.key: c.status for c in checks}
        if answer.coalesced:
            # Kept by WatchFor and published at its window's end (newest wins).
            self.coalesced += 1
            self.last_result = "coalesced"
            self._wait_until = now + (answer.retry_after or MIN_GAP_SECONDS)
        else:
            self.last_result = "published"
        pinger = async_get_home_pinger(self.hass, self.entry.entry_id)
        if pinger is not None:
            pinger.heard(answer.alive_seconds, answer.home_state)

    def _not_sent(self, error: str, now: float, wait: float) -> None:
        """Not delivered: the newest report goes after ``wait`` (nothing lost)."""
        self.last_error = error
        self.last_result = "not_sent"
        self._wait_until = now + wait
        if self._change_at is None:
            self._change_at = now

    # ------------------------------------------------------------ inspection

    def diagnostics(self) -> dict[str, Any]:
        """For diagnostics (no token, no URL)."""
        pinger = async_get_home_pinger(self.hass, self.entry.entry_id)
        return {
            "mode": MODE_HOME if self.active else MODE_LEGACY,
            "registered": bool(self.home_id),
            "state": self.data.get("state"),
            "claim": self.data.get("claim"),
            "unmerged": bool(self.data.get("unmerged")),
            "alive_seconds": pinger.period if pinger else None,
            "alive_last_error": pinger.last_error if pinger else None,
            "reports_sent": self.reports_sent,
            "coalesced": self.coalesced,
            "last_result": self.last_result,
            "last_error": self.last_error,
            "last_report": self.last_report_at.isoformat()
            if self.last_report_at
            else None,
            "checks": len(self._defs()),
        }

    def facts(self) -> dict[str, Any] | None:
        """For the card: the home in WatchFor (None before registration)."""
        if not self.home_id:
            return None
        return {
            "mode": MODE_HOME if self.active else MODE_LEGACY,
            "state": self.data.get("state"),
            "url": self.data.get("dashboard_url") or None,
            "last_report_at": self.last_report_at.isoformat()
            if self.last_report_at
            else None,
        }


# ------------------------------------------------------------------- alive


@dataclass(slots=True)
class HomeAlivePinger:
    """The home's dead-man switch: an empty POST every alive period.

    Needs only the home's ping URL (no API key, no sign-in), so an API
    outage never looks like "Home Assistant unreachable". The period follows
    ``X-WatchFor-Alive-Seconds`` from the next ping on.
    """

    hass: HomeAssistant
    entry_id: str
    ping_url: str
    period: int = ALIVE_PERIOD_SECONDS
    session: aiohttp.ClientSession | None = None
    pings_sent: int = 0
    last_ping: datetime | None = None
    last_error: str | None = None
    state: str | None = None
    missing: bool = False
    _timer: CALLBACK_TYPE | None = None
    _unsubs: list[CALLBACK_TYPE] = field(default_factory=list)
    _task: asyncio.Task[None] | None = None

    @callback
    def start(self) -> None:
        """Ping now and then every period (until Home Assistant stops)."""
        self.session = async_get_clientsession(self.hass)
        self._unsubs.append(
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._on_stop)
        )
        self._task = self.hass.async_create_background_task(
            self._run(), "watchfor home alive"
        )

    @callback
    def stop(self) -> None:
        """Stop pinging."""
        while self._unsubs:
            self._unsubs.pop()()
        if self._timer is not None:
            self._timer()
            self._timer = None
        if self._task is not None and not self._task.done():
            self._task.cancel()

    @callback
    def _on_stop(self, _: Event[Any]) -> None:
        self.stop()

    @callback
    def _schedule(self, wait: float) -> None:
        if self._timer is not None:
            self._timer()
        self._timer = async_call_later(
            self.hass,
            wait,
            HassJob(self._fire, "watchfor home alive", cancel_on_shutdown=True),
        )

    @callback
    def _fire(self, _: datetime) -> None:
        self._timer = None
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or entry.disabled_by is not None:
            async_stop_home_pinger(self.hass, self.entry_id)
            return
        self._task = self.hass.async_create_background_task(
            self._run(), "watchfor home alive"
        )

    async def _run(self) -> None:
        retry_after = 0.0
        try:
            await self._ping()
        except WatchForRateLimitError as err:
            self.last_error = "rate_limited"
            retry_after = err.retry_after or 0.0
        except WatchForError as err:
            self.last_error = err.code or str(err.status)
            if err.status in (404, 410):
                self.missing = True
                async_dispatcher_send(
                    self.hass, SIGNAL_HOME_STATE.format(self.entry_id), "gone"
                )
                return
            LOGGER.debug("Home alive ping not delivered: %s", self.last_error)
        # The period as of this answer (X-WatchFor-Alive-Seconds).
        self._schedule(max(float(self.period), retry_after))

    async def _ping(self) -> None:
        assert self.session is not None
        answer = await send_home_ping(
            self.session, self.ping_url, None, user_agent=USER_AGENT
        )
        self.pings_sent += 1
        self.last_ping = dt_util.utcnow()
        self.last_error = None
        self.heard(answer.alive_seconds, answer.home_state)

    @callback
    def heard(self, alive_seconds: int | None, state: str | None) -> None:
        """An answer of the ingest: follow the period, pass a new state on."""
        if alive_seconds is not None and alive_seconds != self.period:
            self.period = alive_seconds
            entry = self.hass.config_entries.async_get_entry(self.entry_id)
            if entry is not None:
                home = dict(entry.data.get(CONF_HOME) or {})
                home["alive_seconds"] = alive_seconds
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_HOME: home}
                )
        if state and state != self.state:
            self.state = state
            async_dispatcher_send(
                self.hass, SIGNAL_HOME_STATE.format(self.entry_id), state
            )


@callback
def async_ensure_home_pinger(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Start (or keep) the home's alive ping from the stored URL."""
    pingers: dict[str, HomeAlivePinger] = hass.data.setdefault(DATA_HOME_ALIVE, {})
    data = entry.data.get(CONF_HOME) or {}
    ping_url = str(data.get("ping_url") or "")
    if data.get("unmerged"):
        ping_url = ""
    current = pingers.get(entry.entry_id)
    if current is not None and current.ping_url == ping_url:
        return
    async_stop_home_pinger(hass, entry.entry_id)
    if ping_url:
        pinger = HomeAlivePinger(
            hass,
            entry.entry_id,
            ping_url,
            period=int(data.get("alive_seconds") or ALIVE_PERIOD_SECONDS),
        )
        pingers[entry.entry_id] = pinger
        pinger.start()


@callback
def async_stop_home_pinger(hass: HomeAssistant, entry_id: str) -> None:
    """Stop the home's alive ping."""
    pinger = hass.data.get(DATA_HOME_ALIVE, {}).pop(entry_id, None)
    if pinger is not None:
        pinger.stop()


@callback
def async_get_home_pinger(hass: HomeAssistant, entry_id: str) -> HomeAlivePinger | None:
    """The running home alive ping of an entry, if any."""
    pinger: HomeAlivePinger | None = hass.data.get(DATA_HOME_ALIVE, {}).get(entry_id)
    return pinger
