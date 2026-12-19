"""Error-log spikes (0.7.2): an integration that logs far more errors than usual.

A logging handler on the root logger counts ERROR records per integration,
from the logger's name only (``homeassistant.components.<domain>…`` and
``custom_components.<domain>…``; an automation's own logger counts as
"automation", ``homeassistant.setup`` as "setup"; anything else counts in
the total only). It never reads a record's message or arguments and keeps
nothing but counts: O(1) per record, thread-safe (a record can be logged in
any thread), no event-loop work.

Each hour the counts go into a 7-day baseline (per integration and the
total, the 50 busiest integrations of an hour plus "other"), kept in a store
of its own. An integration (or the total) is a System health problem when
it logged at least 20 errors in an hour and at least 5 times its own 7-day
hourly median, two hours in a row; it clears when the last completed hour no
longer does. A spike is measured against the week before it started: its
own hours never become its usual, so a flood that lasts stays a problem
(Ignore it, if that is its new normal). Nothing is judged while the week
holds fewer than 3 days of counted hours (the baseline is being learned: a
new install, or Home Assistant off for days).

Ignore: for good, per integration, or until it calms down (released by
itself once its last completed hour is below the rule again). The total
leaves ignored integrations out; it shows only when no integration does.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
import logging
import math
import re
import statistics
import threading
from typing import Any, Final

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
import probatio

from . import describe
from .const import DOMAIN
from .home_report import KIND_ERROR_SPIKE
from .report import ReportItem
from .watches import HealthNews, integration_name

STORE_VERSION: Final = 1
# An automation's logger is "homeassistant.components.automation.<id>": its
# domain is "automation" by the rule below; setup failures have their own.
SETUP: Final = "setup"
# The total of every ERROR record, and the integrations an hour keeps no row
# for (more than MAX_DOMAINS of them logged errors).
TOTAL: Final = "_total"
OTHER: Final = "_other"
_COMPONENTS: Final = "homeassistant.components."
_CUSTOM: Final = "custom_components."
_SETUP_LOGGER: Final = "homeassistant.setup"
# Integrations kept per hour (the busiest); the rest are summed as "other".
MAX_DOMAINS: Final = 50
# Integrations counted apart within one hour in memory (a bound, never hit).
MAX_LIVE_DOMAINS: Final = 200
# The baseline: one week of hours.
WINDOW_HOURS: Final = 7 * 24
# Nothing is judged before the week has this many hours counted.
LEARN_HOURS: Final = 3 * 24
# A spike: at least this many errors in an hour, and this many times the
# usual (the median hour of the week before).
SPIKE_MIN: Final = 20
SPIKE_FACTOR: Final = 5
# Options (the dashboard's Ignore): for good, and until it calms down.
CONF_IGNORED_ERROR_LOGS: Final = "ignored_error_logs"
CONF_SNOOZED_ERROR_LOGS: Final = "snoozed_error_logs"
# What Ignored & paused shows as the snooze's end.
UNTIL_CALM: Final = "until_calm"
ICON: Final = "mdi:text-box-remove-outline"
# A domain, "setup" or the total (never anything a person typed).
TOKEN_RE: Final = re.compile(r"_?[a-z0-9][a-z0-9_]{0,63}", re.ASCII)


def _token(value: Any) -> str:
    """A token as the card sends it back (a domain, "setup", the total)."""
    if isinstance(value, str) and TOKEN_RE.fullmatch(value):
        return value
    raise probatio.Invalid("not an error log")


# The settings commands (admins), each with its way back.
ERROR_LOG_CHANGES: Final = {
    probatio.Optional("ignore_error_log"): _token,
    probatio.Optional("unignore_error_log"): _token,
    probatio.Optional("snooze_error_log"): _token,
    probatio.Optional("unsnooze_error_log"): _token,
}


def domain_of(logger_name: str) -> str | None:
    """The integration a logger belongs to ("automation", "setup"), else None."""
    if logger_name.startswith(_COMPONENTS):
        return logger_name[len(_COMPONENTS) :].partition(".")[0] or None
    if logger_name.startswith(_CUSTOM):
        return logger_name[len(_CUSTOM) :].partition(".")[0] or None
    if logger_name == _SETUP_LOGGER:
        return SETUP
    return None


class ErrorCounter(logging.Handler):
    """Counts ERROR records per integration; never reads or keeps their text."""

    def __init__(self) -> None:
        """Counting from zero, at level ERROR."""
        super().__init__(logging.ERROR)
        self._counts_lock = threading.Lock()
        self._total = 0
        self._counts: dict[str, int] = {}

    def emit(self, record: logging.LogRecord) -> None:
        """Count one record by its logger's name (any thread, O(1))."""
        domain = domain_of(record.name)
        with self._counts_lock:
            self._total += 1
            if domain is None:
                return
            counts = self._counts
            if domain not in counts and len(counts) >= MAX_LIVE_DOMAINS:
                domain = OTHER
            counts[domain] = counts.get(domain, 0) + 1

    def take(self) -> tuple[int, dict[str, int]]:
        """The counts so far, and start again from zero."""
        with self._counts_lock:
            total, counts = self._total, self._counts
            self._total, self._counts = 0, {}
        return total, counts

    def peek(self) -> tuple[int, dict[str, int]]:
        """The counts so far (a copy)."""
        with self._counts_lock:
            return self._total, dict(self._counts)

    def add(self, total: int, counts: Mapping[str, int]) -> None:
        """Counts from before a reload or restart (the same hour)."""
        with self._counts_lock:
            self._total += total
            for domain, count in counts.items():
                self._counts[domain] = self._counts.get(domain, 0) + count


def hour_of(when: datetime) -> int:
    """Hours since the epoch (UTC)."""
    return int(when.timestamp()) // 3600


def hour_start(hour: int) -> datetime:
    """When an hour began (UTC)."""
    return datetime.fromtimestamp(hour * 3600, UTC)


@dataclass(frozen=True, slots=True)
class Bucket:
    """One hour: every error, and per integration (the 50 busiest, then other)."""

    total: int
    counts: Mapping[str, int]

    @classmethod
    def trimmed(cls, total: int, counts: Mapping[str, int]) -> Bucket:
        """At most MAX_DOMAINS integrations; the rest are summed as "other"."""
        # "Other" so far, and a logger name that is no integration's domain.
        named = {
            d: c for d, c in counts.items() if d != OTHER and TOKEN_RE.fullmatch(d)
        }
        odd = sum(c for d, c in counts.items() if d not in named)
        ranked = sorted(named.items(), key=lambda kv: (-kv[1], kv[0]))
        kept = dict(ranked[:MAX_DOMAINS])
        if rest := odd + sum(count for _, count in ranked[MAX_DOMAINS:]):
            kept[OTHER] = kept.get(OTHER, 0) + rest
        return cls(total, kept)

    def merged(self, other: Bucket) -> Bucket:
        """Two parts of one hour (before and after a restart)."""
        counts = dict(self.counts)
        for domain, count in other.counts.items():
            counts[domain] = counts.get(domain, 0) + count
        return Bucket.trimmed(self.total + other.total, counts)

    def as_dict(self) -> dict[str, Any]:
        """Stored form."""
        return {"t": self.total, "d": dict(self.counts)}

    @classmethod
    def from_dict(cls, raw: object) -> Bucket | None:
        """A stored hour, or None when it isn't one."""
        if not isinstance(raw, Mapping):
            return None
        total = raw.get("t")
        counts = raw.get("d")
        if not isinstance(total, int) or total < 0 or not isinstance(counts, Mapping):
            return None
        return cls.trimmed(
            total,
            {
                str(k): v
                for k, v in counts.items()
                if isinstance(v, int) and v > 0 and TOKEN_RE.fullmatch(str(k))
            },
        )


@dataclass(frozen=True, slots=True)
class Spike:
    """An integration (or the total) logging far more errors than usual."""

    token: str
    count: int
    usual: int
    since: datetime


def _usual(value: object) -> float | None:
    """A stored usual (errors an hour), or None when it isn't one."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) and value >= 0 else None


def round_half_up(value: float) -> int:
    """4.5 → 5 (never banker's rounding: "usually about 0" for 0.5)."""
    return int(value + 0.5)


class ErrorLog:
    """One entry's counter, its baseline and what it shows."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, options: Mapping[str, Any]
    ) -> None:
        """Nothing counts until ``async_start``."""
        self.hass = hass
        self.counter = ErrorCounter()
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, store_key(entry_id)
        )
        self.ignored: set[str] = set(options.get(CONF_IGNORED_ERROR_LOGS) or [])
        self.snoozed: set[str] = set(options.get(CONF_SNOOZED_ERROR_LOGS) or [])
        self.hours: dict[int, Bucket] = {}
        # Spiking now: the hour each one started, and its usual then (the
        # week before; a spike's own hours never become its usual).
        self.active: dict[str, int] = {}
        self.usuals: dict[str, float] = {}
        self.spikes: list[Spike] = []
        self._live_hour = 0
        self._unsubs: list[CALLBACK_TYPE] = []
        self._attached = False
        self._loaded = False
        # Snoozes that ended (calmed down): the manager drops them.
        self.on_released: Callable[[list[str]], None] = lambda _: None

    # ------------------------------------------------------------ lifecycle

    async def async_start(self, now: datetime | None = None) -> None:
        """Read the baseline, count from now on, roll every hour."""
        now = now or dt_util.utcnow()
        self._live_hour = hour_of(now)
        data = await self._store.async_load()
        self._restore(data if isinstance(data, Mapping) else {})
        self._loaded = True
        self._prune()
        self._judge(self._live_hour - 1)
        logging.getLogger().addHandler(self.counter)
        self._attached = True
        self._unsubs.append(
            async_track_utc_time_change(self.hass, self.roll, minute=0, second=0)
        )
        # A plain listener: its remover stays valid after the event fired.
        self._unsubs.append(
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._async_on_stop)
        )

    def _restore(self, data: Mapping[str, Any]) -> None:
        hours = data.get("hours")
        for raw_hour, raw in hours.items() if isinstance(hours, Mapping) else ():
            if str(raw_hour).isdigit() and (bucket := Bucket.from_dict(raw)):
                self.hours[int(raw_hour)] = bucket
        active = data.get("active")
        self.active = {
            str(token): since
            for token, since in (active.items() if isinstance(active, Mapping) else ())
            if isinstance(since, int) and TOKEN_RE.fullmatch(str(token))
        }
        live = data.get("live")
        if (
            isinstance(live, Mapping)
            and isinstance(live.get("h"), int)
            and (bucket := Bucket.from_dict(live)) is not None
        ):
            if live["h"] == self._live_hour:
                # Stopped and started within the hour: it goes on counting.
                self.counter.add(bucket.total, bucket.counts)
            elif live["h"] < self._live_hour:
                self._keep(live["h"], bucket)
        # Each spike's usual from before it started (none: from the hours kept).
        usuals = data.get("usuals")
        stored = usuals if isinstance(usuals, Mapping) else {}
        self.usuals = {
            token: usual
            for token in self.active
            if (usual := _usual(stored.get(token))) is not None
        }

    @callback
    def stop(self) -> None:
        """Stop counting (unload); idempotent."""
        if self._attached:
            logging.getLogger().removeHandler(self.counter)
            self._attached = False
        while self._unsubs:
            self._unsubs.pop()()

    async def async_save(self) -> None:
        """Written now (Home Assistant stops), the hour so far too."""
        if self._loaded:
            await self._store.async_save(self._data())

    async def async_stop(self) -> None:
        """Unload: no more counting, and the hour so far kept for the next setup."""
        self.stop()
        await self.async_save()

    async def _async_on_stop(self, _: Event[Any]) -> None:
        await self.async_stop()

    def _data(self) -> dict[str, Any]:
        total, counts = self.counter.peek()
        return {
            "hours": {str(h): b.as_dict() for h, b in sorted(self.hours.items())},
            "active": dict(self.active),
            "usuals": dict(self.usuals),
            "live": {"h": self._live_hour, **Bucket.trimmed(total, counts).as_dict()},
        }

    # ---------------------------------------------------------------- hours

    @callback
    def roll(self, now: datetime) -> None:
        """An hour ended: keep it, judge it, save."""
        hour = hour_of(now)
        if hour <= self._live_hour:
            return
        total, counts = self.counter.take()
        finished = self._live_hour
        self._live_hour = hour
        self._keep(finished, Bucket.trimmed(total, counts))
        self._prune()
        self._judge(hour - 1)
        self._store.async_delay_save(self._data, 10)

    def _keep(self, hour: int, bucket: Bucket) -> None:
        known = self.hours.get(hour)
        self.hours[hour] = known.merged(bucket) if known else bucket

    def _prune(self) -> None:
        oldest = self._live_hour - WINDOW_HOURS - 2
        for hour in [h for h in self.hours if h < oldest]:
            del self.hours[hour]

    def count(self, token: str, hour: int) -> int | None:
        """Errors of an hour (None: not counted then); the total without the ignored."""
        bucket = self.hours.get(hour)
        if bucket is None:
            return None
        if token != TOTAL:
            return bucket.counts.get(token, 0)
        left_out = self.ignored | self.snoozed
        return max(0, bucket.total - sum(bucket.counts.get(d, 0) for d in left_out))

    def usual(self, token: str, hour: int) -> float:
        """The median hour of the week before ``hour`` (hours counted only)."""
        counts = [
            c
            for h in range(hour - WINDOW_HOURS, hour)
            if (c := self.count(token, h)) is not None
        ]
        return float(statistics.median(counts)) if counts else 0.0

    def baseline(self, token: str, hour: int) -> float:
        """What ``hour`` is measured against (a spike: never its own hours).

        The week before it; for a spike, its usual from the week before it
        started.
        """
        if (since := self.active.get(token)) is None:
            return self.usual(token, hour)
        usual = self.usuals.get(token)
        return self.usual(token, since) if usual is None else usual

    def holds(self, token: str, hour: int, usual: float | None = None) -> bool:
        """At least 20 errors in that hour and at least 5× the usual."""
        count = self.count(token, hour)
        if count is None or count < SPIKE_MIN:
            return False
        if usual is None:
            usual = self.baseline(token, hour)
        return count >= SPIKE_FACTOR * usual

    def learning(self, hour: int) -> bool:
        """Fewer than 3 days of hours counted in the week before: only observed.

        Counted hours, not the time since the first one: after Home
        Assistant was off for days, it learns again before it judges.
        """
        start = hour - WINDOW_HOURS
        return sum(1 for h in self.hours if start <= h < hour) < LEARN_HOURS

    def _judge(self, last: int) -> None:
        """Spiking: two hours in a row to start, the last hour to go on."""
        if last not in self.hours or self.learning(last):
            self.active, self.usuals = {}, {}
        else:
            tokens = {
                *self.hours[last].counts,
                *(self.hours[last - 1].counts if last - 1 in self.hours else ()),
                *self.active,
                TOTAL,
            } - {OTHER}
            active: dict[str, int] = {}
            usuals: dict[str, float] = {}
            for token in sorted(tokens):
                if token in self.active:
                    # Going on: against its usual from before it started.
                    if self.holds(token, last):
                        active[token] = self.active[token]
                        usuals[token] = self.baseline(token, last)
                    continue
                # Starting: both hours against the week before the first.
                usual = self.usual(token, last - 1)
                if self.holds(token, last, usual) and self.holds(
                    token, last - 1, usual
                ):
                    active[token] = last - 1
                    usuals[token] = usual
            self.active, self.usuals = active, usuals
        # "Until it calms down": its last hour is below the rule again.
        calm = sorted(
            t for t in self.snoozed if last in self.hours and not self.holds(t, last)
        )
        if calm:
            self.snoozed -= set(calm)
            self.on_released(calm)
        self.spikes = [
            Spike(
                token,
                self.count(token, last) or 0,
                round_half_up(self.usuals[token]),
                hour_start(since),
            )
            for token, since in self.active.items()
        ]

    # ------------------------------------------------------- System health

    def shown(self) -> list[Spike]:
        """Not ignored; the total only when no integration shows."""
        left_out = self.ignored | self.snoozed
        rows = [s for s in self.spikes if s.token not in left_out]
        named = [s for s in rows if s.token != TOTAL]
        rows = named or rows
        return sorted(rows, key=lambda s: (-s.count, s.token))

    def name_of(self, token: str, lang: str) -> str:
        """An integration's name, "Integration setup" or "Home Assistant"."""
        if token == TOTAL:
            return "Home Assistant"
        if token == SETUP:
            return describe.text(lang, "errors_setup")
        return integration_name(self.hass, token)

    def news(self, now: datetime, starting: bool, lang: str) -> HealthNews:
        """System health's rows and lines (held while Home Assistant starts)."""
        spikes = self.shown()
        if not spikes:
            return HealthNews()
        if starting:
            return HealthNews(held=True)
        items: list[ReportItem] = []
        lines: list[str] = []
        for spike in spikes:
            name = self.name_of(spike.token, lang)
            usual = (
                describe.text(lang, "errors_usual", n=spike.usual)
                if spike.usual
                else describe.text(lang, "errors_usual_none")
            )
            lines.append(
                describe.text(
                    lang,
                    "errors_spike",
                    name=name,
                    errors=describe.plural(lang, "errors_logged", spike.count),
                    usual=usual,
                )
            )
            items.append(
                ReportItem(
                    kind=KIND_ERROR_SPIKE,
                    ok=False,
                    name=name,
                    state=describe.plural(lang, "errors_in_hour", spike.count),
                    value=spike.count,
                    since=spike.since,
                    icon=ICON,
                    integration=None if spike.token in (TOTAL, SETUP) else spike.token,
                    detail=describe.text(lang, "errors_hint", n=spike.usual)
                    if spike.usual
                    else describe.text(lang, "errors_hint_none"),
                    key=spike.token,
                )
            )
        return HealthNews(items=tuple(items), lines=tuple(lines))


def store_key(entry_id: str) -> str:
    """Storage key of an entry's error-log baseline."""
    return f"{DOMAIN}.{entry_id}.error_log"


async def async_remove_error_log(hass: HomeAssistant, entry_id: str) -> None:
    """The baseline of a removed entry goes with it."""
    store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, store_key(entry_id))
    await store.async_remove()


# --------------------------------------------------------------- settings


def apply_error_log_changes(
    options: dict[str, Any], changes: Mapping[str, Any]
) -> None:
    """Ignore an integration's errors (or count them again), in place."""
    for key, field, add in (
        ("ignore_error_log", CONF_IGNORED_ERROR_LOGS, True),
        ("unignore_error_log", CONF_IGNORED_ERROR_LOGS, False),
        ("snooze_error_log", CONF_SNOOZED_ERROR_LOGS, True),
        ("unsnooze_error_log", CONF_SNOOZED_ERROR_LOGS, False),
    ):
        if key not in changes:
            continue
        tokens = [t for t in options.get(field) or [] if t != changes[key]]
        if add:
            tokens.append(changes[key])
        if tokens:
            options[field] = sorted(tokens)
        else:
            options.pop(field, None)


def error_log_undo(
    before: Mapping[str, Any], changes: Mapping[str, Any]
) -> dict[str, Any]:
    """The way back from what this change did (a delta)."""
    undo: dict[str, Any] = {}
    for key, field, back, added in (
        ("ignore_error_log", CONF_IGNORED_ERROR_LOGS, "unignore_error_log", True),
        ("unignore_error_log", CONF_IGNORED_ERROR_LOGS, "ignore_error_log", False),
        ("snooze_error_log", CONF_SNOOZED_ERROR_LOGS, "unsnooze_error_log", True),
        ("unsnooze_error_log", CONF_SNOOZED_ERROR_LOGS, "snooze_error_log", False),
    ):
        token = changes.get(key)
        if token is not None and (token in (before.get(field) or [])) is not added:
            undo[back] = token
    return undo
