"""Sensor groups: Home Assistant sends sensor values, WatchFor judges them.

Two halves:

* ``Capabilities`` asks WatchFor whether a watch's monitor has sensor groups
  switched on (``GET /monitors/{id}`` → ``sensor_groups``) within a small
  request budget, and remembers the last "on" across restarts. No answer, an
  old server, an organization without sensor groups or an answer older than
  30 minutes all mean the same thing: Home Assistant keeps judging the watch
  (``watchfor.report/v1``), exactly as before.
* ``ValuesSender`` sends one watch's values while they are on: a full
  snapshot on start and every few minutes (chunks of one batch, 1 s apart),
  and in between the changes that matter soon (deltas). It runs on timers
  only: nothing polls, nothing loops.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
import secrets
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, HassJob, State, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .api import (
    SensorGroups,
    WatchForClient,
    WatchForConnectionError,
    WatchForError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    send_ping,
)
from .const import (
    LOGGER,
    MIN_PING_GAP_SECONDS,
    SENSOR_GROUPS_FETCHES_PER_TICK,
    SENSOR_GROUPS_MAX_AGE,
    SENSOR_GROUPS_PROBE,
    SENSOR_GROUPS_REFRESH,
    USER_AGENT,
    VALUES_CHUNK_GAP_SECONDS,
    VALUES_DELTA_BURST,
    VALUES_DELTA_REFILL_SECONDS,
    VALUES_INTERVAL_SECONDS,
    VALUES_NORMAL_DELAY_SECONDS,
    VALUES_RATE_LIMIT_SECONDS,
    VALUES_REPORTS_PER_MINUTE,
    VALUES_RETRY_SECONDS,
    VALUES_SAFETY_RESERVE,
    VALUES_URGENT_DELAY_SECONDS,
)
from .values import (
    REPORT_SCHEMA_V2,
    SCOPE_FULL,
    Envelope,
    ValueItem,
    build_delta,
    build_item,
    build_snapshot,
    cap_items,
    order_items,
)

if TYPE_CHECKING:
    from .heartbeats import HeartbeatManager, Runner

URGENCY_NONE: Final = 0
URGENCY_NORMAL: Final = 1
URGENCY_URGENT: Final = 2
# While Home Assistant is held (options changing) look again this soon.
HELD_RECHECK_SECONDS: Final = 5.0
MIN_INTERVAL: Final = 30
MAX_INTERVAL: Final = 86_400


def timestamp() -> float:
    """Now, in unix seconds (the clock the tests move)."""
    return dt_util.utcnow().timestamp()


# ------------------------------------------------------------ capabilities


@dataclass(slots=True)
class _Answer:
    """What WatchFor last said about one monitor."""

    groups: SensorGroups | None
    checked: float = 0.0
    confirmed: float | None = None


class Capabilities:
    """Which monitors WatchFor wants values for, asked within a budget.

    While WatchFor offers sensor groups for any of the watches, each one is
    re-read every 5 minutes (at most 3 reads a minute). While it offers them
    for none (an older server, or an organization without them), one monitor
    is read every 15 minutes and stands in for all.
    """

    def __init__(self, stored: Mapping[str, Any], now: float) -> None:
        """Start from the answers kept in the config entry ("on" only)."""
        self._answers: dict[str, _Answer] = {}
        self._last_probe = 0.0
        for monitor_id, raw in stored.items():
            groups = SensorGroups.from_api({"sensor_groups": raw})
            if groups is not None and groups.enabled:
                # Stands until WatchFor confirms it again (soon after start),
                # for SENSOR_GROUPS_MAX_AGE at most.
                self._answers[str(monitor_id)] = _Answer(groups, 0.0, now)

    def advertised(self, monitor_id: str) -> SensorGroups | None:
        """The last answer for a monitor, however old (for the UI)."""
        answer = self._answers.get(monitor_id)
        return answer.groups if answer else None

    def enabled(self, monitor_id: str, now: float) -> SensorGroups | None:
        """Sensor groups, when WatchFor wants values for this monitor now."""
        answer = self._answers.get(monitor_id)
        if answer is None or answer.groups is None or answer.confirmed is None:
            return None
        groups = answer.groups
        if not groups.enabled or groups.report_schema != REPORT_SCHEMA_V2:
            return None
        if now - answer.confirmed > SENSOR_GROUPS_MAX_AGE.total_seconds():
            return None
        return groups

    def stored(self) -> dict[str, Any]:
        """What the config entry keeps: the monitors that are on."""
        return {
            monitor_id: answer.groups.as_dict()
            for monitor_id, answer in sorted(self._answers.items())
            if answer.groups is not None and answer.groups.enabled
        }

    def due(self, monitor_ids: Iterable[str], now: float) -> list[str]:
        """The monitors to read now (oldest answer first)."""
        ids = list(dict.fromkeys(monitor_ids))
        for gone in set(self._answers) - set(ids):
            del self._answers[gone]
        answers = {i: self._answers.get(i) for i in ids}
        offered = any(a is not None and a.groups is not None for a in answers.values())
        known = any(a is not None and a.confirmed is not None for a in answers.values())
        if known and not offered:
            if now - self._last_probe < SENSOR_GROUPS_PROBE.total_seconds():
                return []
            return [min(ids, key=lambda i: _checked(answers[i]))]
        refresh = SENSOR_GROUPS_REFRESH.total_seconds()
        wanted = [
            i
            for i, answer in answers.items()
            if answer is None or now - answer.checked >= refresh
        ]
        wanted.sort(key=lambda i: _checked(answers[i]))
        return wanted[:SENSOR_GROUPS_FETCHES_PER_TICK]

    async def async_refresh(
        self, client: WatchForClient, monitor_ids: Iterable[str], now: float
    ) -> bool:
        """Read ``monitor_ids``; True when what WatchFor wants changed."""
        changed = False
        # A probe is only due 15 minutes after the last read of any kind.
        self._last_probe = now
        for monitor_id in monitor_ids:
            answer = self._answers.setdefault(monitor_id, _Answer(None))
            answer.checked = now
            try:
                groups = await client.get_sensor_groups(monitor_id)
            except WatchForNotFoundError:
                # Deleted in WatchFor: nothing to send values to (the next
                # ping raises the repair).
                groups = None
            except WatchForRateLimitError:
                LOGGER.debug("Sensor groups not read: rate limited")
                break
            except WatchForError as err:
                LOGGER.debug("Sensor groups of %s not read: %s", monitor_id, err)
                continue
            changed = changed or groups != answer.groups
            answer.groups = groups
            answer.confirmed = now
        return changed


def _checked(answer: _Answer | None) -> float:
    return answer.checked if answer else 0.0


# ------------------------------------------------------------------ sender


def snapshot_interval(groups: SensorGroups) -> int:
    """Seconds between full snapshots: 5 minutes, or the plan's minimum."""
    wanted = max(VALUES_INTERVAL_SECONDS, groups.min_interval_seconds or 0)
    return min(max(wanted, MIN_INTERVAL), MAX_INTERVAL)


class ValuesSender:
    """Sends the values of one watch's sensors to its monitor."""

    def __init__(
        self, manager: HeartbeatManager, runner: Runner, groups: SensorGroups
    ) -> None:
        """Prepare; nothing is sent until ``start``."""
        self.hass = manager.hass
        self.groups = groups
        self._manager = manager
        self._runner = runner
        self._queue: deque[str] = deque()
        # entity id → urgency of its change waiting for a delta
        self._pending: dict[str, int] = {}
        self._delta_due: float | None = None
        # entity id → (online, state, value) as WatchFor last got it
        self._last_sent: dict[str, tuple[bool, str | None, int | float | None]] = {}
        # entity id → (scope, safety) as of the last snapshot
        self._meta: dict[str, tuple[str, bool]] = {}
        # entity id → when it came back online (unix s), as seen here
        self._back_at: dict[str, int] = {}
        self._tokens = float(VALUES_DELTA_BURST)
        self._tokens_at = 0.0
        self._last_send = 0.0
        # When the last values pings went (any kind): one 60 s window.
        self._sent_times: deque[float] = deque()
        self._next_snapshot = 0.0
        self._wait_until = 0.0
        self._timer: CALLBACK_TYPE | None = None
        self._timer_at: float | None = None
        self._busy = False
        self._stopped = False
        booted = manager.booted_at
        self._grace_until = (
            booted.timestamp() + manager.restart_grace.total_seconds()
            if booted is not None
            else 0.0
        )
        # For the card and diagnostics.
        self.sensors: list[tuple[str, str, str]] = []
        self.dropped = 0
        self.last_snapshot_at: datetime | None = None
        self.last_values_at: datetime | None = None
        self.snapshots = 0
        self.chunks_sent = 0
        self.deltas_sent = 0
        self.bytes_sent = 0
        self.largest_chunk = 0

    @property
    def interval(self) -> int:
        """Seconds between full snapshots."""
        return snapshot_interval(self.groups)

    # -------------------------------------------------------------- control

    @callback
    def start(self) -> None:
        """Send a full snapshot soon (honouring the gap after the last ping)."""
        now = timestamp()
        last = self._runner.last_ping
        self._last_send = last.timestamp() if last else 0.0
        self._tokens_at = now
        self._next_snapshot = max(now, self._last_send + MIN_PING_GAP_SECONDS)
        self._plan()

    @callback
    def stop(self) -> None:
        """Send nothing more."""
        self._stopped = True
        self._cancel_timer()
        self._queue.clear()
        self._pending.clear()

    @callback
    def update(self, groups: SensorGroups) -> None:
        """WatchFor's settings changed (cadence, cap): used from the next snapshot."""
        if groups.min_interval_seconds != self.groups.min_interval_seconds:
            last = self.last_snapshot_at.timestamp() if self.last_snapshot_at else 0.0
            self.groups = groups
            self._next_snapshot = max(last + self.interval, timestamp())
            self._plan()
            return
        self.groups = groups

    @callback
    def entity_changed(
        self, entity_id: str, new: State | None, old: State | None
    ) -> None:
        """A watched entity changed: maybe a delta (never for plain numbers)."""
        if self._stopped or entity_id not in self._last_sent:
            return
        urgency = self._urgency(entity_id, new, old)
        if urgency == URGENCY_NONE:
            return
        self._pending[entity_id] = max(self._pending.get(entity_id, 0), urgency)
        delay = (
            VALUES_URGENT_DELAY_SECONDS
            if urgency == URGENCY_URGENT
            else VALUES_NORMAL_DELAY_SECONDS
        )
        due = timestamp() + delay
        self._delta_due = due if self._delta_due is None else min(self._delta_due, due)
        self._plan()

    def _urgency(self, entity_id: str, new: State | None, old: State | None) -> int:
        if new is None or old is None:
            return URGENCY_NONE
        scope, safety = self._meta[entity_id]
        was_online = old.state != STATE_UNAVAILABLE
        online = new.state != STATE_UNAVAILABLE
        if was_online != online:
            if online:
                self._back_at[entity_id] = int(new.last_changed_timestamp)
            # Devices coming back after a restart (or a planned Zigbee2MQTT
            # restart started from here) ride on the next snapshot.
            quiet = self._manager.quiet_until
            if timestamp() < self._grace_until or (
                quiet is not None and timestamp() < quiet.timestamp()
            ):
                return URGENCY_NONE
            return URGENCY_NORMAL
        if (
            scope == SCOPE_FULL
            and online
            and new.domain == "binary_sensor"
            and new.state != old.state
        ):
            return URGENCY_URGENT if safety else URGENCY_NORMAL
        return URGENCY_NONE

    # --------------------------------------------------------------- timing

    def _refill(self, now: float) -> None:
        self._tokens = min(
            float(VALUES_DELTA_BURST),
            self._tokens
            + max(now - self._tokens_at, 0.0) / VALUES_DELTA_REFILL_SECONDS,
        )
        self._tokens_at = now

    def _room_at(self, now: float, limit: int) -> float:
        """When fewer than ``limit`` pings are left in the last 60 s."""
        window = self._sent_times
        while window and window[0] <= now - 60:
            window.popleft()
        if len(window) < limit:
            return now
        return window[-limit] + 60

    def _chunk_ready_at(self, now: float) -> float:
        """When the next snapshot chunk may go (gap, shared window)."""
        return max(
            self._last_send + VALUES_CHUNK_GAP_SECONDS,
            self._room_at(now, VALUES_REPORTS_PER_MINUTE - VALUES_SAFETY_RESERVE),
        )

    def _delta_ready_at(self, now: float) -> float:
        """When the waiting changes may go (coalescing, gap, bucket, window).

        Leak, smoke, gas and CO skip the token bucket and may use the
        window's reserve: they go within about 2 s whatever went before.
        """
        due = self._delta_due or now
        if URGENCY_URGENT in self._pending.values():
            return max(
                due,
                self._last_send + VALUES_CHUNK_GAP_SECONDS,
                self._room_at(now, VALUES_REPORTS_PER_MINUTE),
            )
        self._refill(now)
        token_at = (
            now
            if self._tokens >= 1
            else now + (1 - self._tokens) * VALUES_DELTA_REFILL_SECONDS
        )
        return max(
            due,
            token_at,
            self._last_send + MIN_PING_GAP_SECONDS,
            self._room_at(now, VALUES_REPORTS_PER_MINUTE - VALUES_SAFETY_RESERVE),
        )

    @callback
    def _plan(self) -> None:
        """Wake up when the next thing is due (one timer, never a loop)."""
        if self._stopped:
            return
        now = timestamp()
        at = self._chunk_ready_at(now) if self._queue else self._next_snapshot
        if self._pending:
            at = min(at, self._delta_ready_at(now))
        self._wake(max(at, self._wait_until))

    @callback
    def _wake(self, at: float) -> None:
        if self._timer is not None and self._timer_at is not None:
            if self._timer_at <= at:
                return
            self._cancel_timer()
        self._timer_at = at
        self._timer = async_call_later(
            self.hass,
            max(at - timestamp(), 0.0),
            HassJob(self._fire, "watchfor sensor values", cancel_on_shutdown=True),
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
        self._manager.background(self._run(), f"watchfor values {self._runner.key}")

    async def _run(self) -> None:
        if self._busy or self._stopped:
            return
        self._busy = True
        try:
            await self._step()
        finally:
            self._busy = False
        self._plan()

    async def _step(self) -> None:
        now = timestamp()
        if self._manager.paused:
            self._wait_until = now + HELD_RECHECK_SECONDS
            return
        if now < self._wait_until:
            return
        urgent = URGENCY_URGENT in self._pending.values()
        if urgent and now >= self._delta_ready_at(now):
            await self._send_delta(now)
            return
        if not self._queue and now >= self._next_snapshot:
            self._capture(now)
        if self._queue and now >= self._chunk_ready_at(now):
            await self._send_chunk(now)
            return
        if self._pending and now >= self._delta_ready_at(now):
            await self._send_delta(now)

    # --------------------------------------------------------------- sending

    def _envelope(self) -> Envelope:
        return self._manager.values_envelope(self.interval)

    def _item(self, entity_id: str) -> ValueItem | None:
        return build_item(
            self.hass,
            entity_id,
            self._manager.sensor_salt,
            back_at=self._back_at,
            send_ids=self._manager.send_entity_ids,
        )

    def _capture(self, now: float) -> None:
        """Take a snapshot now and queue its chunks."""
        ids = self._manager.values_entities(self._runner)
        items = [item for i in ids if (item := self._item(i)) is not None]
        kept, dropped = cap_items(order_items(items), self.groups.max_sensors)
        snapshot = build_snapshot(
            self._envelope(),
            kept,
            batch_id=secrets.token_hex(4),
            sent_at=int(now * 1000),
            dropped=dropped,
        )
        self._queue.extend(snapshot.chunks)
        # The snapshot carries every change so far.
        self._pending.clear()
        self._delta_due = None
        self._last_sent = {i.entity_id: i.fingerprint for i in snapshot.items}
        self._meta = {i.entity_id: (i.scope, i.safety) for i in snapshot.items}
        self._back_at = {k: v for k, v in self._back_at.items() if k in self._meta}
        self.sensors = [(i.entity_id, i.name, i.scope) for i in snapshot.items]
        self.dropped = snapshot.dropped
        self.last_snapshot_at = dt_util.utc_from_timestamp(now)
        self.snapshots += 1
        self._next_snapshot = now + self.interval

    async def _send_chunk(self, now: float) -> None:
        body = self._queue[0]
        if await self._send(body, now):
            self._queue.popleft()
            self.chunks_sent += 1
            self.largest_chunk = max(self.largest_chunk, len(body.encode()))
        elif not self._stopped:
            # Not delivered: give this snapshot up; a fresh one follows soon
            # (WatchFor drops an unfinished batch when the next one starts).
            self._queue.clear()
            self._next_snapshot = max(self._wait_until, now)

    async def _send_delta(self, now: float) -> None:
        changed: list[ValueItem] = []
        for entity_id in list(self._pending):
            item = self._item(entity_id)
            if item is None or item.fingerprint == self._last_sent.get(entity_id):
                # Gone, or back to what WatchFor already has.
                del self._pending[entity_id]
                continue
            changed.append(item)
        urgent = URGENCY_URGENT in self._pending.values()
        body, sent, too_big = build_delta(
            self._envelope(), order_items(changed), sent_at=int(now * 1000)
        )
        for item in too_big:
            self._pending.pop(item.entity_id, None)
        if body is None:
            self._delta_due = now if self._pending else None
            return
        if not await self._send(body, now):
            return
        if not urgent:
            self._refill(now)
            self._tokens = max(self._tokens - 1, 0.0)
        self.deltas_sent += 1
        for item in sent:
            self._last_sent[item.entity_id] = item.fingerprint
            self._pending.pop(item.entity_id, None)
        self._delta_due = now if self._pending else None

    async def _send(self, body: str, now: float) -> bool:
        """One values ping; False when it was not delivered."""
        runner = self._runner
        if await self._manager.gone.async_paused(runner):
            # Paused in WatchFor: nothing goes until it is resumed.
            self._wait_until = now + VALUES_RETRY_SECONDS
            return False
        # Counted when tried: WatchFor may have got it even if we didn't hear.
        self._sent_times.append(now)
        try:
            await send_ping(
                self._manager.session,
                runner.ping_url,
                "success",
                body,
                server=self._manager.client.server,
                user_agent=USER_AGENT,
                content_type="application/json",
            )
        except WatchForRateLimitError:
            runner.last_error = "rate_limited"
            self._wait_until = now + VALUES_RATE_LIMIT_SECONDS
            return False
        except WatchForConnectionError as err:
            runner.last_error = "connection"
            LOGGER.debug("Sensor values for %s not delivered: %s", runner.key, err)
            self._wait_until = now + VALUES_RETRY_SECONDS
            return False
        except WatchForError as err:
            runner.last_error = err.code or str(err.status)
            self._manager.ping_refused(runner.key, err)
            if err.status is None or err.status >= 500:
                self._wait_until = now + VALUES_RETRY_SECONDS
            else:
                self._manager.values_refused(runner, err.status)
            return False
        self._last_send = now
        self._manager.ping_refused(runner.key, None)
        self.bytes_sent += len(body.encode())
        self.last_values_at = dt_util.utc_from_timestamp(now)
        self._manager.values_delivered(runner)
        return True

    # ------------------------------------------------------------ inspection

    def diagnostics(self) -> dict[str, Any]:
        """Counters for diagnostics (no names, ids or keys)."""
        return {
            "interval_s": self.interval,
            "sensors": len(self.sensors),
            "availability_only": sum(1 for s in self.sensors if s[2] != SCOPE_FULL),
            "dropped": self.dropped,
            "snapshots": self.snapshots,
            "chunks_sent": self.chunks_sent,
            "deltas_sent": self.deltas_sent,
            "bytes_sent": self.bytes_sent,
            "largest_chunk_bytes": self.largest_chunk,
            "queued_chunks": len(self._queue),
            "pending_changes": len(self._pending),
            "last_snapshot": self.last_snapshot_at.isoformat()
            if self.last_snapshot_at
            else None,
            "last_values": self.last_values_at.isoformat()
            if self.last_values_at
            else None,
        }


def refused_backoff(previous: float, base: timedelta, cap: timedelta) -> float:
    """Seconds to judge in Home Assistant after a refusal (doubling, capped)."""
    if previous <= 0:
        return base.total_seconds()
    return min(previous * 2, cap.total_seconds())
