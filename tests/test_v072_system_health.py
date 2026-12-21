"""0.7.2: System health's error-log spikes and apps (add-ons) that should run.

- The handler counts ERROR records per integration from the logger's name
  only (never the text), in any thread, and goes with the entry (also with
  a setup that fails half-way).
- The baseline: hourly, a week, the median; observed until the week holds 3
  days of counted hours (also after a long gap); two hours in a row to
  start, the last hour to clear, against the week before it started (a
  lasting flood stays); Ignore for good or until it calms down.
- Apps: boot "auto", stopped or failed for 20 minutes; a new one held during
  a backup, a Supervisor update and the start, one already reported kept;
  Ignore; public catalogue names only (read again when the store changed);
  a count in private mode; nothing without the Supervisor; slugs redacted
  in diagnostics.
- The report in standard and private mode (contract §2.6a, body 51).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Generator
from datetime import UTC, datetime, timedelta
import json
import logging
import sys
import threading
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
import probatio
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.watchfor import describe
from custom_components.watchfor.addons import (
    CONF_IGNORED_ADDONS,
    CONF_SNOOZED_ADDONS,
    JOB_MAX_AGE,
    MAX_JOBS,
    STOPPED_AFTER,
    SUPERVISOR_EVENT,
    AddonWatch,
    _slug,
    addon_undo,
    apply_addon_changes,
    public_names,
)
from custom_components.watchfor.api.exceptions import WatchForConnectionError
from custom_components.watchfor.const import (
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_WATCHES,
)
from custom_components.watchfor.errorlog import (
    CONF_IGNORED_ERROR_LOGS,
    CONF_SNOOZED_ERROR_LOGS,
    MAX_DOMAINS,
    MAX_LIVE_DOMAINS,
    OTHER,
    SETUP,
    TOTAL,
    WINDOW_HOURS,
    Bucket,
    ErrorCounter,
    ErrorLog,
    apply_error_log_changes,
    domain_of,
    error_log_undo,
    hour_of,
    hour_start,
    round_half_up,
    store_key,
)
from custom_components.watchfor.heartbeats import DATA_HEALTH_CARRY, HealthCarry
from custom_components.watchfor.home_report import (
    KIND_ADDON_STOPPED,
    KIND_ERROR_SPIKE,
    PRIVATE_ITEM_KINDS,
    Item,
)
from custom_components.watchfor.quiet import DATA_QUIET, async_quiet_reload
from custom_components.watchfor.report import (
    KIND_REPAIR,
    ReportItem,
    card_items,
    private_system_rows,
)
from custom_components.watchfor.silenced import silenced_payload
from custom_components.watchfor.watches import (
    DeviceHealthEvaluator,
    HealthNews,
    SystemHealthEvaluator,
    integration_name,
)

from .conftest import (
    FREEZER_ENTITY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import (  # noqa: F401
    check,
    home_entry_data,
    home_ping,
    last_report,
    passes,
    settle,
)

NOW = datetime(2026, 12, 19, 10, 30, tzinfo=UTC)
H = hour_of(NOW)
SECRET = "password=hunter2 at 192.168.1.20 for anna@example.com"


def _hours(
    start: int, end: int, *, mqtt: int = 4, total: int = 10
) -> dict[str, dict[str, Any]]:
    return {str(h): {"t": total, "d": {"mqtt": mqtt}} for h in range(start, end + 1)}


def _seed(
    hass_storage: dict[str, Any],
    entry_id: str = "e1",
    *,
    hours: dict[str, dict[str, Any]] | None = None,
    **more: Any,
) -> None:
    hass_storage[store_key(entry_id)] = {
        "version": 1,
        "minor_version": 1,
        "key": store_key(entry_id),
        "data": {"hours": hours or {}, **more},
    }


async def _log(
    hass: HomeAssistant, options: dict[str, Any] | None = None, now: datetime = NOW
) -> ErrorLog:
    log = ErrorLog(hass, "e1", options or {})
    await log.async_start(now)
    return log


# ------------------------------------------------------------------ handler


@pytest.mark.parametrize(
    ("name", "domain"),
    [
        ("homeassistant.components.mqtt", "mqtt"),
        ("homeassistant.components.zha.core.gateway", "zha"),
        # An automation's own logger counts as "automation".
        ("homeassistant.components.automation.kitchen_lights", "automation"),
        ("custom_components.hacs.base", "hacs"),
        ("custom_components.watchfor", "watchfor"),
        ("homeassistant.setup", SETUP),
        # Anything else: in the total only.
        ("homeassistant.core", None),
        ("homeassistant.setup.extra", None),
        ("aiohttp.server", None),
        ("homeassistant.components.", None),
        ("custom_components.", None),
        ("", None),
    ],
)
def test_the_logger_name_says_the_integration(name: str, domain: str | None) -> None:
    assert domain_of(name) == domain


def test_the_handler_counts_and_keeps_no_text() -> None:
    """Per integration, ERROR and up only; the message is never read or kept."""
    counter = ErrorCounter()
    root = logging.getLogger()
    root.addHandler(counter)
    try:
        logging.getLogger("homeassistant.components.mqtt.client").error(
            "Lost the broker: %s", SECRET
        )
        logging.getLogger("homeassistant.components.mqtt").critical(SECRET)
        logging.getLogger("homeassistant.components.automation.morning").error(SECRET)
        logging.getLogger("homeassistant.setup").error("Setup of %s failed", "x")
        logging.getLogger("homeassistant.core").error(SECRET)
        # Below ERROR: not counted.
        logging.getLogger("homeassistant.components.mqtt").warning(SECRET)
    finally:
        root.removeHandler(counter)
    total, counts = counter.peek()
    assert total == 5
    assert counts == {"mqtt": 2, "automation": 1, SETUP: 1}
    # Nothing of the text anywhere in the handler.
    assert SECRET not in repr(vars(counter))
    assert "hunter2" not in repr(counter.peek())

    class Exploding:
        def __str__(self) -> str:
            raise AssertionError("the message was read")

        __repr__ = __str__

    record = logging.LogRecord(
        "custom_components.hacs", logging.ERROR, __file__, 1, Exploding(), None, None
    )
    record.args = Exploding()  # type: ignore[assignment]
    counter.handle(record)
    assert counter.peek() == (6, {"mqtt": 2, "automation": 1, SETUP: 1, "hacs": 1})
    assert counter.take() == (6, {"mqtt": 2, "automation": 1, SETUP: 1, "hacs": 1})
    assert counter.peek() == (0, {})
    counter.add(3, {"zha": 2})
    counter.add(1, {"zha": 1})
    assert counter.take() == (4, {"zha": 3})


def test_the_handler_is_thread_safe() -> None:
    """Eight threads at once: not one count lost."""
    counter = ErrorCounter()
    records = [
        logging.LogRecord(name, logging.ERROR, __file__, 1, SECRET, None, None)
        for name in ("homeassistant.components.mqtt", "custom_components.hacs")
    ]

    def burst() -> None:
        for _ in range(2000):
            for record in records:
                counter.handle(record)

    threads = [threading.Thread(target=burst) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert counter.take() == (32000, {"mqtt": 16000, "hacs": 16000})


def test_the_handler_is_bounded() -> None:
    """More integrations in one hour than it keeps apart: "other"."""
    counter = ErrorCounter()
    for n in range(MAX_LIVE_DOMAINS + 5):
        counter.handle(
            logging.LogRecord(
                f"custom_components.c{n}", logging.ERROR, __file__, 1, "x", None, None
            )
        )
    total, counts = counter.peek()
    assert total == MAX_LIVE_DOMAINS + 5
    assert len(counts) == MAX_LIVE_DOMAINS + 1
    assert counts[OTHER] == 5


async def test_the_handler_comes_and_goes_with_the_entry(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_storage: dict[str, Any],
) -> None:
    """On the root logger while System health runs; gone on unload, saved."""
    entry = await setup_entry(hass, make_config_entry())
    errors = entry.runtime_data.heartbeats.errors
    assert errors.counter in logging.getLogger().handlers
    logging.getLogger("homeassistant.components.zha").error("Radio lost")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert errors.counter not in logging.getLogger().handlers
    # The hour so far, for the next setup (a reload).
    stored = hass_storage[store_key(entry.entry_id)]["data"]
    assert stored["live"]["d"] == {"zha": 1}
    assert stored["live"]["t"] >= 1
    # Set up again within the hour: it goes on counting.
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    again = entry.runtime_data.heartbeats.errors
    assert again.counter.peek()[1] == {"zha": 1}
    assert again.counter in logging.getLogger().handlers
    # Home Assistant stops: no more counting, saved at once.
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert again.counter not in logging.getLogger().handlers
    assert hass_storage[store_key(entry.entry_id)]["data"]["live"]["d"] == {"zha": 1}


async def test_a_failed_setup_takes_the_handler_with_it(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A start that fails after the counter attached: detached, not left behind.

    Otherwise a reload after the failed setup counts every error twice, two
    writers on the same store.
    """

    def counters() -> list[logging.Handler]:
        return [h for h in logging.getLogger().handlers if isinstance(h, ErrorCounter)]

    hass.states.async_set(FREEZER_ENTITY, "-18", {"unit_of_measurement": "°C"})
    before = counters()
    entry = make_config_entry()
    entry.add_to_hass(hass)
    with patch(
        "custom_components.watchfor.heartbeats.HostMonitor.async_find_source",
        side_effect=RuntimeError("boom"),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    manager = entry.runtime_data.heartbeats
    # Its later steps never ran; what the first ones started is stopped.
    assert manager.errors.counter not in logging.getLogger().handlers
    assert manager.errors._unsubs == []
    assert manager._unsubs == []
    assert counters() == before
    # Set up again: one counter, counting once.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(counters()) == len(before) + 1
    again = entry.runtime_data.heartbeats.errors
    logging.getLogger("homeassistant.components.zha").error("Radio lost")
    assert again.counter.peek()[1] == {"zha": 1}
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert counters() == before


async def test_without_system_health_nothing_counts(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """System health off: no handler, nothing learned, nothing saved."""
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    entry = await setup_entry(hass, make_config_entry(options=options))
    errors = entry.runtime_data.heartbeats.errors
    assert errors.counter not in logging.getLogger().handlers
    assert await hass.config_entries.async_unload(entry.entry_id)


# ----------------------------------------------------------------- baseline


def test_an_hour_keeps_the_busiest_fifty() -> None:
    counts = {f"d{n:02d}": 100 - n for n in range(MAX_DOMAINS + 3)}
    counts["Bad Name"] = 7
    bucket = Bucket.trimmed(1000, counts)
    assert len(bucket.counts) == MAX_DOMAINS + 1
    # The three quietest and the logger that is no domain: "other".
    assert bucket.counts[OTHER] == (100 - 50) + (100 - 51) + (100 - 52) + 7
    merged = bucket.merged(Bucket(5, {"d00": 1, "zz": 2}))
    assert merged.total == 1005
    assert merged.counts["d00"] == 101
    assert Bucket.from_dict(bucket.as_dict()) == bucket
    for raw in (None, [], {"t": -1, "d": {}}, {"t": 1}, {"t": "1", "d": {}}):
        assert Bucket.from_dict(raw) is None
    assert Bucket.from_dict({"t": 3, "d": {"ok": 2, "BAD": 1, "zero": 0}}) == Bucket(
        3, {"ok": 2}
    )


def test_hours_and_rounding() -> None:
    assert hour_start(H) == NOW.replace(minute=0)
    assert round_half_up(0.5) == 1
    assert round_half_up(4.4) == 4
    assert round_half_up(2.5) == 3


async def test_the_baseline_rolls_hourly_and_keeps_a_week(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Each hour is kept (bounded); the week before is the baseline."""
    freezer.move_to(NOW)
    _seed(hass_storage, hours=_hours(H - 300, H - 1))
    log = await _log(hass)
    # Older than a week (and two hours): gone.
    assert min(log.hours) == H - 170
    assert log.usual("mqtt", H - 1) == 4.0
    assert log.usual(TOTAL, H - 1) == 10.0
    # No hours at all: zero.
    assert log.usual("mqtt", H - 400) == 0.0
    assert log.count("mqtt", H) is None
    log.counter.add(30, {"mqtt": 25, "zha": 5})
    # Not yet the next hour: nothing rolls.
    log.roll(NOW)
    assert H not in log.hours
    # The timer at the top of the hour.
    freezer.move_to(NOW.replace(minute=0) + timedelta(hours=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert log.hours[H] == Bucket(30, {"mqtt": 25, "zha": 5})
    assert log.counter.peek() == (0, {})
    freezer.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    stored = hass_storage[store_key("e1")]["data"]
    assert stored["hours"][str(H)] == {"t": 30, "d": {"mqtt": 25, "zha": 5}}
    assert stored["live"]["h"] == H + 1
    assert (stored["active"], stored["usuals"]) == ({}, {})
    log.stop()
    log.stop()


async def test_it_only_observes_for_three_days(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A spike in the first 3 days of history is never a problem."""
    hours = {**_hours(H - 70, H - 3), **_hours(H - 2, H - 1, mqtt=400, total=500)}
    _seed(hass_storage, hours=hours)
    log = await _log(hass)
    assert log.learning(H - 1)
    assert log.spikes == []
    assert log.news(NOW, False, "en") == HealthNews()
    log.stop()
    # A fresh install: learning until 3 days of hours are counted.
    fresh = ErrorLog(hass, "e2", {})
    await fresh.async_start(NOW)
    assert fresh.learning(H)
    fresh.hours = {h: Bucket(0, {}) for h in range(H, H + 72)}
    assert fresh.learning(H + 71)
    assert not fresh.learning(H + 72)
    fresh.stop()


async def test_after_a_long_gap_it_learns_again(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Home Assistant off for 10 days: counted hours, not days since the first.

    A store from before (with its "first" hour, now unused) once judged at
    once against an empty week: "usually none", a spike after two hours.
    """
    _seed(hass_storage, hours=_hours(H - 400, H - 241), first=H - 400)
    log = await _log(hass)
    assert log.hours == {}
    log.counter.add(25, {"mqtt": 25})
    log.roll(NOW + timedelta(hours=1))
    log.counter.add(130, {"mqtt": 130})
    log.roll(NOW + timedelta(hours=2))
    assert log.learning(H + 1)
    assert log.active == {}
    # Three days counted again (4 an hour): judged, against them.
    for n in range(3, 3 + 72):
        log.counter.add(4, {"mqtt": 4})
        log.roll(NOW + timedelta(hours=n))
    assert not log.learning(H + 73)
    assert log.active == {}
    for n in (75, 76):
        log.counter.add(130, {"mqtt": 130})
        log.roll(NOW + timedelta(hours=n))
    assert log.active == {"mqtt": H + 74, TOTAL: H + 74}
    (spike,) = log.shown()
    assert spike.usual == 4
    log.stop()


async def test_two_hours_in_a_row_then_clears(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """≥ 20 and ≥ 5× the median, two hours running; one calm hour clears it."""
    events: list[list[str]] = []
    # One hour high, the next calm: nothing.
    hours = {**_hours(H - 100, H - 3), str(H - 2): {"t": 400, "d": {"mqtt": 312}}}
    hours[str(H - 1)] = {"t": 10, "d": {"mqtt": 4}}
    _seed(hass_storage, hours=hours)
    log = await _log(hass)
    log.on_released = events.append
    assert log.spikes == []
    log.stop()
    # The last hour high, the one before calm: not yet.
    hours[str(H - 2)] = {"t": 10, "d": {"mqtt": 4}}
    hours[str(H - 1)] = {"t": 400, "d": {"mqtt": 312}}
    _seed(hass_storage, hours=hours)
    log = await _log(hass)
    assert log.active == {}
    assert log.holds("mqtt", H - 1)
    # The second hour in a row: a spike, since the first of the two.
    log.counter.add(330, {"mqtt": 320})
    log.roll(NOW + timedelta(hours=1))
    # The total spikes with it; only the integration is shown.
    assert log.active == {"mqtt": H - 1, TOTAL: H - 1}
    (spike,) = log.shown()
    assert spike.token == "mqtt"
    assert spike.count == 320
    assert spike.usual == 4
    assert spike.since == hour_start(H - 1)
    # Under 20 errors is never a spike, whatever the usual.
    assert not log.holds("zha", H - 1)
    # Under 5× the usual: neither.
    log.hours[H - 5] = Bucket(10, {"zha": 19})
    assert not log.holds("zha", H - 5)
    # Still high: it stays, since the same hour.
    log.counter.add(100, {"mqtt": 90})
    log.roll(NOW + timedelta(hours=2))
    assert log.active == {"mqtt": H - 1, TOTAL: H - 1}
    # One calm hour: it clears.
    log.counter.add(10, {"mqtt": 3})
    log.roll(NOW + timedelta(hours=3))
    assert log.active == {}
    assert log.news(NOW, False, "en") == HealthNews()
    assert events == []
    log.stop()


async def test_the_total_and_ignored_integrations(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The total shows only when no integration does; it leaves the ignored out."""
    base = {
        str(h): {"t": 10, "d": {"mqtt": 2, "zha": 2}} for h in range(H - 100, H - 2)
    }
    # Many small integrations at once (and loggers that are none): the total.
    spread = {"t": 300, "d": {f"c{n}": 10 for n in range(15)}}
    hours = {**base, str(H - 2): spread, str(H - 1): spread}
    _seed(hass_storage, hours=hours)
    log = await _log(hass)
    (total,) = log.shown()
    assert total.token == TOTAL
    assert total.count == 300
    news = log.news(NOW, False, "en")
    assert news.lines == (
        "Home Assistant logged 300 errors in the last hour (usually about 10) — "
        "check its logs",
    )
    (item,) = news.items
    assert item.name == "Home Assistant"
    assert item.integration is None
    assert item.key == TOTAL
    log.stop()
    # One integration spiking: its own row, the total not besides it.
    loud = {"t": 330, "d": {"mqtt": 320, "zha": 2}}
    _seed(hass_storage, hours={**base, str(H - 2): loud, str(H - 1): loud})
    log = await _log(hass)
    assert {s.token for s in log.spikes} == {"mqtt", TOTAL}
    assert [s.token for s in log.shown()] == ["mqtt"]
    log.stop()
    # Ignored: neither its row nor the total it makes.
    log = await _log(hass, {CONF_IGNORED_ERROR_LOGS: ["mqtt"]})
    assert log.shown() == []
    assert log.count(TOTAL, H - 1) == 10
    log.stop()


async def test_until_it_calms_down(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Not shown meanwhile; released by itself once below the rule."""
    loud = {"t": 330, "d": {"mqtt": 320}}
    hours = {**_hours(H - 100, H - 3), str(H - 2): loud, str(H - 1): loud}
    _seed(hass_storage, hours=hours, active={"mqtt": H - 2})
    released: list[list[str]] = []
    log = ErrorLog(hass, "e1", {CONF_SNOOZED_ERROR_LOGS: ["mqtt", "zha"]})
    log.on_released = released.append
    await log.async_start(NOW)
    # zha logged nothing: it calmed down at once; mqtt still spikes.
    assert released == [["zha"]]
    # The total leaves the snoozed integration out: no spike of its own.
    assert log.active == {"mqtt": H - 2}
    assert log.shown() == []
    assert log.news(NOW, False, "en") == HealthNews()
    log.counter.add(5, {"mqtt": 5})
    log.roll(NOW + timedelta(hours=1))
    assert released == [["zha"], ["mqtt"]]
    assert log.snoozed == set()
    log.stop()


async def test_a_lasting_flood_stays_a_spike(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Its own hours never become its usual: a week later still a spike.

    4 errors an hour for a week, then 100 an hour for good. Once its own
    hours were half the week's, the median rose to 100 and the spike
    cleared itself (WatchFor resolved, the snooze released) while it still
    logged 25 times its old rate.
    """
    _seed(hass_storage, hours=_hours(H - 170, H - 1, mqtt=4, total=4))
    log = await _log(hass)
    for n in range(1, WINDOW_HOURS + 30):
        log.counter.add(100, {"mqtt": 100})
        log.roll(NOW + timedelta(hours=n))
        if n >= 2:
            assert log.active["mqtt"] == H, n
    # The week now holds nothing but the flood: still "usually about 4".
    assert log.usual("mqtt", H + WINDOW_HOURS + 28) == 100.0
    (spike,) = log.shown()
    assert (spike.count, spike.usual, spike.since) == (100, 4, hour_start(H))
    (item,) = log.news(NOW, False, "en").items
    assert item.detail == (
        "Usually about 4 — check its logs, or choose Ignore if this is its new normal"
    )
    # Across a restart within the hour (its usual is kept).
    await log.async_stop()
    assert hass_storage[store_key("e1")]["data"]["usuals"] == {
        "mqtt": 4.0,
        TOTAL: 4.0,
    }
    later = NOW + timedelta(hours=WINDOW_HOURS + 29, minutes=10)
    log = await _log(hass, now=later)
    assert log.active == {"mqtt": H, TOTAL: H}
    assert log.shown()[0].usual == 4
    # One calm hour: it clears.
    log.counter.add(4, {"mqtt": 4})
    log.roll(later + timedelta(hours=1))
    assert log.active == {}
    log.stop()
    # "Until it calms down" (chosen once it spiked: a reload) waits for that
    # calm hour too.
    released: list[list[str]] = []
    _seed(hass_storage, hours=_hours(H - 170, H - 1, mqtt=4, total=4))
    log = await _log(hass)
    for n in (1, 2):
        log.counter.add(100, {"mqtt": 100})
        log.roll(NOW + timedelta(hours=n))
    assert log.active["mqtt"] == H
    await log.async_stop()
    log = ErrorLog(hass, "e1", {CONF_SNOOZED_ERROR_LOGS: ["mqtt"]})
    log.on_released = released.append
    await log.async_start(NOW + timedelta(hours=2))
    for n in range(3, WINDOW_HOURS + 30):
        log.counter.add(100, {"mqtt": 100})
        log.roll(NOW + timedelta(hours=n))
    assert released == []
    assert log.active["mqtt"] == H
    assert log.shown() == []
    log.counter.add(4, {"mqtt": 4})
    log.roll(NOW + timedelta(hours=WINDOW_HOURS + 30))
    assert released == [["mqtt"]]
    log.stop()


async def test_restored_data_is_checked(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Odd stored values are dropped; an earlier hour so far is kept as an hour."""
    _seed(
        hass_storage,
        hours={
            "x": {"t": 1, "d": {}},
            str(H - 5): "bad",
            str(H - 4): {"t": 2, "d": {}},
        },
        active={"mqtt": "1", "BAD": 3, "zha": H - 9},
        live={"h": H - 3, "t": 7, "d": {"mqtt": 7}},
    )
    log = await _log(hass)
    assert set(log.hours) == {H - 4, H - 3}
    assert log.hours[H - 3] == Bucket(7, {"mqtt": 7})
    log.stop()
    # A spike's stored usual: kept when it is one, else from the hours kept.
    loud = {"t": 330, "d": {"mqtt": 320, "zha": 300, "hue": 200}}
    _seed(
        hass_storage,
        hours={**_hours(H - 100, H - 3), str(H - 2): loud, str(H - 1): loud},
        active={"mqtt": H - 2, "zha": H - 2, "hue": H - 2},
        usuals={"mqtt": 6, "zha": "4", "hue": True, "x": 1.5},
    )
    log = await _log(hass)
    # Not stored as a number: from the week before it started (none of it).
    assert log.usuals == {"mqtt": 6.0, "zha": 0.0, "hue": 0.0, TOTAL: 10.0}
    assert [(s.token, s.usual) for s in log.spikes] == [
        (TOTAL, 10),
        ("hue", 0),
        ("mqtt", 6),
        ("zha", 0),
    ]
    log.stop()
    for odd in (-1, float("nan"), float("inf")):
        _seed(
            hass_storage,
            hours={**_hours(H - 100, H - 3), str(H - 2): loud, str(H - 1): loud},
            active={"mqtt": H - 2},
            usuals={"mqtt": odd},
        )
        log = await _log(hass)
        assert log.usuals["mqtt"] == 4.0
        log.stop()
    # A broken "live", or one from the future (a clock moved back): ignored.
    for live in ({"h": H, "t": "x"}, {"h": H + 5, "t": 1, "d": {}}, {"h": "now"}):
        _seed(hass_storage, live=live)
        log = await _log(hass)
        assert log.counter.peek() == (0, {})
        assert H + 5 not in log.hours
        log.stop()
    # Nothing stored that is a dict at all.
    hass_storage[store_key("e1")] = {"version": 1, "key": store_key("e1"), "data": []}
    log = await _log(hass)
    assert log.hours == {}
    log.stop()


async def test_the_words_in_system_health(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Rows and lines: the integration, the count, the usual; held at start."""
    loud = {"t": 400, "d": {"mqtt": 312, SETUP: 40}}
    hours = {**_hours(H - 100, H - 3), str(H - 2): loud, str(H - 1): loud}
    _seed(hass_storage, hours=hours)
    log = await _log(hass)
    assert log.news(NOW, True, "en") == HealthNews(held=True)
    news = log.news(NOW, False, "en")
    mqtt = integration_name(hass, "mqtt")
    assert news.lines == (
        f"{mqtt} logged 312 errors in the last hour (usually about 4) — check its logs",
        "Integration setup logged 40 errors in the last hour (usually none) — "
        "check its logs",
    )
    first, second = news.items
    assert first.kind == KIND_ERROR_SPIKE
    assert first.state == "312 errors in the last hour"
    assert first.detail == (
        "Usually about 4 — check its logs, or choose Ignore if this is its new normal"
    )
    assert first.value == 312
    assert first.integration == "mqtt"
    assert first.key == "mqtt"
    assert first.since == hour_start(H - 2)
    assert first.icon == "mdi:text-box-remove-outline"
    assert second.name == "Integration setup"
    assert second.detail == (
        "Usually none — check its logs, or choose Ignore if this is its new normal"
    )
    assert second.integration is None
    # In Lithuanian (accusative after the verb) and German.
    lt = log.news(NOW, False, "lt")
    assert "užregistravo 312 klaidų (paprastai apie 4)" in lt.lines[0]
    assert lt.items[0].state == "312 klaidų per paskutinę valandą"
    assert log.name_of(SETUP, "de") == "Einrichtung von Integrationen"
    assert describe.plural("lt", "errors_logged", 21) == "21 klaidą"
    assert (
        describe.plural("pl", "errors_in_hour", 22) == "22 błędy w ostatniej godzinie"
    )
    log.stop()


async def test_spikes_in_the_system_health_watch(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """System health counts each row; the start grace holds them."""
    loud = {"t": 400, "d": {"mqtt": 312}}
    _seed(
        hass_storage,
        hours={**_hours(H - 100, H - 3), str(H - 2): loud, str(H - 1): loud},
    )
    log = await _log(hass)
    hass.set_state(CoreState.starting)
    system = SystemHealthEvaluator(hass, "system_health", "System", {})
    system.memory = MagicMock(data={})
    system.sources = [log.news]
    hass.set_state(CoreState.running)
    started = dt_util.utcnow()
    system.ha_started(started)
    assert system.evaluate(started).ok is None
    result = system.evaluate(started + timedelta(minutes=6))
    assert result.ok is False
    assert result.problems == 1
    assert "logged 312 errors in the last hour" in result.reason
    rows = card_items(result.items)
    assert rows == [
        {
            "kind": "error_spike",
            "ok": False,
            "name": integration_name(hass, "mqtt"),
            "since": hour_start(H - 2).isoformat().replace("+00:00", "Z"),
            "value": 312,
            "state": "312 errors in the last hour",
            "icon": "mdi:text-box-remove-outline",
            "integration": "mqtt",
            "detail": "Usually about 4 — check its logs, or choose Ignore if this "
            "is its new normal",
            "key": "mqtt",
        }
    ]
    log.stop()


def test_error_log_settings_and_undo() -> None:
    options: dict[str, Any] = {}
    apply_error_log_changes(options, {"ignore_error_log": "mqtt"})
    apply_error_log_changes(options, {"snooze_error_log": TOTAL})
    assert options == {
        CONF_IGNORED_ERROR_LOGS: ["mqtt"],
        CONF_SNOOZED_ERROR_LOGS: [TOTAL],
    }
    assert error_log_undo({}, {"ignore_error_log": "mqtt"}) == {
        "unignore_error_log": "mqtt"
    }
    # Already so: nothing to undo.
    assert error_log_undo(options, {"ignore_error_log": "mqtt"}) == {}
    assert error_log_undo(options, {"unsnooze_error_log": TOTAL}) == {
        "snooze_error_log": TOTAL
    }
    apply_error_log_changes(options, {"unignore_error_log": "mqtt"})
    apply_error_log_changes(options, {"unsnooze_error_log": TOTAL})
    assert options == {}


# -------------------------------------------------------------------- apps


def _supervisor(
    addons: dict[str, Any] | Exception,
    store: dict[str, Any] | None = None,
    info: dict[str, Any] | None = None,
    addon_info: Callable[[str], Awaitable[Any]] | None = None,
) -> ModuleType:
    module = ModuleType("homeassistant.components.hassio")

    def get_addons_info(_: HomeAssistant) -> dict[str, Any]:
        if isinstance(addons, Exception):
            raise addons
        return addons

    def get_store(_: HomeAssistant) -> dict[str, Any]:
        if store is None:
            raise RuntimeError("not ready")
        return store

    def get_info(_: HomeAssistant) -> dict[str, Any]:
        if info is None:
            raise RuntimeError("not ready")
        return info

    module.get_addons_info = get_addons_info  # type: ignore[attr-defined]
    module.get_store = get_store  # type: ignore[attr-defined]
    module.get_info = get_info  # type: ignore[attr-defined]
    if addon_info is not None:
        # The Supervisor's own answer about one app (aiohasupervisor's client).
        client = SimpleNamespace(addons=SimpleNamespace(addon_info=addon_info))
        module.get_supervisor_client = lambda _: client  # type: ignore[attr-defined]
    return module


def _app(
    name: str, state: str = "stopped", boot: str = "auto", startup: str = "application"
) -> dict[str, Any]:
    return {"name": name, "state": state, "boot": boot, "startup": startup}


STORE = {
    "repositories": [
        {"slug": "a0d7b954", "source": "https://github.com/hassio-addons/repository/"},
        {
            "slug": "45df7312",
            "source": "https://github.com/zigbee2mqtt/hassio-zigbee2mqtt",
        },
        "odd",
    ],
    "addons": [
        {"slug": "core_mosquitto", "name": "Mosquitto broker", "repository": "core"},
        {
            "slug": "a0d7b954_vscode",
            "name": "Studio Code Server",
            "repository": "a0d7b954",
        },
        {
            "slug": "45df7312_zigbee2mqtt",
            "name": "Zigbee2MQTT",
            "repository": "45df7312",
        },
        {"slug": "local_x", "name": "", "repository": "local"},
        "odd",
    ],
}


@pytest.fixture
def supervised(hass: HomeAssistant) -> Generator[dict[str, Any]]:
    """HA OS: the Supervisor's integration loaded; its answers in ``state``.

    Home Assistant's copy of the apps in "addons"; what the Supervisor itself
    says about one app (asked before its first report) in "fresh" (an app,
    or an error to raise; else the same), held back while "gate" is closed.
    """
    state: dict[str, Any] = {
        "addons": {
            "core_mosquitto": _app("Mosquitto broker"),
            "local_grandma": _app("Grandma's tracker", state="error"),
            "core_ssh": _app("Terminal & SSH", boot="manual"),
            "core_letsencrypt": _app("Let's Encrypt", startup="once"),
            "core_matter": _app("Matter Server", state="started"),
            "odd": None,
        },
        "store": STORE,
        "info": {"state": "running"},
        "fresh": {},
        "asked": [],
        "gate": None,
    }

    async def addon_info(slug: str) -> SimpleNamespace:
        state["asked"].append(slug)
        if state["gate"] is not None:
            await state["gate"].wait()
        app = state["fresh"].get(slug, state["addons"][slug])
        if isinstance(app, Exception):
            raise app
        # Enums, as aiohasupervisor has them.
        return SimpleNamespace(
            boot=SimpleNamespace(value=app["boot"]),
            state=SimpleNamespace(value=app["state"]),
        )

    def module() -> ModuleType:
        return _supervisor(state["addons"], state["store"], state["info"], addon_info)

    hass.config.components.add("hassio")
    with (
        patch("custom_components.watchfor.addons.is_hassio", return_value=True),
        patch.dict(sys.modules, {"homeassistant.components.hassio": module()}),
    ):
        state["refresh"] = lambda: sys.modules.__setitem__(
            "homeassistant.components.hassio", module()
        )
        yield state
    hass.config.components.remove("hassio")


def test_public_catalogue_names() -> None:
    """The official and default repositories only; never a local or third one."""
    assert public_names(STORE) == {
        "core_mosquitto": "Mosquitto broker",
        "a0d7b954_vscode": "Studio Code Server",
    }
    assert public_names({}) == {}


async def test_apps_stopped_for_twenty_minutes(
    hass: HomeAssistant, supervised: dict[str, Any]
) -> None:
    """Boot "auto", stopped or failed, 20 minutes: a row each.

    20, not 10: Home Assistant reads an app's "start at boot" again only
    every 15 minutes; an app whose start at boot was just switched off (and
    stopped) is gone from the candidates before it counts.
    """
    assert timedelta(minutes=20) == STOPPED_AFTER
    watch = AddonWatch(hass, {})
    now = dt_util.utcnow()
    assert watch.news(now, False, "en") == HealthNews()
    assert watch.news(now + timedelta(minutes=19), False, "en") == HealthNews()
    news = watch.news(now + timedelta(minutes=20), False, "en")
    assert news.lines == (
        "The Mosquitto broker app is stopped (it should start at boot) — start it "
        "in Settings › Apps",
        "An app is stopped (it should start at boot) — start it in Settings › Apps",
    )
    mosquitto, grandma = news.items
    assert mosquitto.kind == KIND_ADDON_STOPPED
    assert mosquitto.name == "Mosquitto broker"
    assert mosquitto.report_name == "Mosquitto broker"
    assert mosquitto.id == "core_mosquitto"
    assert mosquitto.state == "Stopped"
    assert mosquitto.detail == "It should start at boot — start it in Settings › Apps"
    assert mosquitto.since == now
    assert mosquitto.key == "core_mosquitto"
    # Not in a public catalogue: its own name on the card only.
    assert grandma.name == "Grandma's tracker"
    assert grandma.report_name == "An app"
    assert grandma.id is None
    assert grandma.state == "Stopped with an error"
    # Started again: gone at once (and its clock with it).
    supervised["addons"]["core_mosquitto"] = _app("Mosquitto broker", "started")
    supervised["refresh"]()
    news = watch.news(now + timedelta(minutes=21), False, "en")
    assert [i.key for i in news.items] == ["local_grandma"]
    assert "core_mosquitto" not in watch.stopped_since
    # Stopped with its start at boot switched off: Home Assistant reads the
    # new "start at boot" up to 15 minutes later; it never counts meanwhile.
    supervised["addons"]["core_matter"] = _app("Matter Server")
    supervised["refresh"]()
    switched = now + timedelta(minutes=22)
    for minutes in (0, 5, 10, 15):
        news = watch.news(switched + timedelta(minutes=minutes), False, "en")
        assert [i.key for i in news.items] == ["local_grandma"]
    supervised["addons"]["core_matter"] = _app("Matter Server", boot="manual")
    supervised["refresh"]()
    watch.news(switched + timedelta(minutes=16), False, "en")
    assert "core_matter" not in watch.stopped_since
    # No store yet: no name is public.
    supervised["addons"]["core_mosquitto"] = _app("Mosquitto broker")
    supervised["store"] = None
    supervised["refresh"]()
    watch.stopped_since = {"core_mosquitto": now, "local_grandma": now}
    news = watch.news(now + timedelta(minutes=22), False, "lt")
    assert all(i.report_name == "Programėlė" for i in news.items)
    assert news.lines[0].startswith("Viena programėlė sustabdyta")
    # Ignored & paused: every app's own name, read once.
    assert watch.own_names() == {
        "core_mosquitto": "Mosquitto broker",
        "local_grandma": "Grandma's tracker",
        "core_ssh": "Terminal & SSH",
        "core_letsencrypt": "Let's Encrypt",
        "core_matter": "Matter Server",
    }


async def test_the_supervisor_is_asked_once_before_the_first_report(
    hass: HomeAssistant, supervised: dict[str, Any]
) -> None:
    """Home Assistant's copy can be stale: the Supervisor's own word, once.

    Running, or no longer set to start at boot: not reported, its 20 minutes
    again. No answer: Home Assistant's copy stands. Never on every look.
    """
    watch = AddonWatch(hass, {})
    now = dt_util.utcnow()
    watch.news(now, False, "en")
    assert supervised["asked"] == []
    news = watch.news(now + timedelta(minutes=20), False, "en")
    assert [i.key for i in news.items] == ["core_mosquitto", "local_grandma"]
    assert supervised["asked"] == ["core_mosquitto", "local_grandma"]
    # Reported: never asked again.
    for minutes in (21, 40, 80):
        assert watch.news(now + timedelta(minutes=minutes), False, "en") == news
    assert supervised["asked"] == ["core_mosquitto", "local_grandma"]
    supervised["asked"].clear()
    # Home Assistant's copy still says "start at boot", stopped; the
    # Supervisor says start at boot is off (one) and running (the other).
    supervised["addons"]["core_matter"] = _app("Matter Server")
    supervised["addons"]["a0d7b954_vscode"] = _app("Studio Code Server")
    supervised["fresh"] = {
        "core_matter": _app("Matter Server", boot="manual"),
        "a0d7b954_vscode": _app("Studio Code Server", "started"),
    }
    supervised["refresh"]()
    start = now + timedelta(minutes=81)
    watch.news(start, False, "en")
    news = watch.news(start + timedelta(minutes=20), False, "en")
    assert [i.key for i in news.items] == ["core_mosquitto", "local_grandma"]
    assert supervised["asked"] == ["a0d7b954_vscode", "core_matter"]
    # Their 20 minutes start again; asked again only then.
    assert "core_matter" not in watch.stopped_since
    watch.news(start + timedelta(minutes=21), False, "en")
    assert watch.stopped_since["core_matter"] == start + timedelta(minutes=21)
    watch.news(start + timedelta(minutes=40), False, "en")
    assert len(supervised["asked"]) == 2
    # The Supervisor doesn't answer: Home Assistant's copy stands.
    supervised["fresh"]["core_matter"] = RuntimeError("Supervisor busy")
    news = watch.news(start + timedelta(minutes=41), False, "en")
    assert [i.key for i in news.items] == [
        "core_matter",
        "core_mosquitto",
        "local_grandma",
    ]
    assert news.items[0].since == start + timedelta(minutes=21)
    assert supervised["asked"][2:] == ["a0d7b954_vscode", "core_matter"]


async def test_the_supervisor_asked_while_system_health_looks_again(
    hass: HomeAssistant, supervised: dict[str, Any]
) -> None:
    """The answer takes a while: not reported meanwhile, nor asked twice."""
    watch = AddonWatch(hass, {})
    now = dt_util.utcnow()
    supervised["gate"] = gate = asyncio.Event()
    watch.news(now, False, "en")
    for seconds in (0, 60, 120):
        late = now + timedelta(minutes=20, seconds=seconds)
        assert watch.news(late, False, "en").items == ()
    assert supervised["asked"] == ["core_mosquitto", "local_grandma"]
    gate.set()
    await hass.async_block_till_done()
    news = watch.news(now + timedelta(minutes=23), False, "en")
    assert [(i.key, i.since) for i in news.items] == [
        ("core_mosquitto", now),
        ("local_grandma", now),
    ]
    assert supervised["asked"] == ["core_mosquitto", "local_grandma"]


async def test_public_names_come_from_the_public_store(
    hass: HomeAssistant, supervised: dict[str, Any]
) -> None:
    """0.7.3 (HACS review): hassio's get_store only, never its hass.data copy.

    The names are the same as before, and follow the store when it changes.
    """
    watch = AddonWatch(hass, {})
    now = dt_util.utcnow()
    hass.data["hassio_store"] = object()
    watch.news(now, False, "en")
    news = watch.news(now + timedelta(minutes=20), False, "en")
    assert news.items[0].report_name == "Mosquitto broker"
    assert news.lines[0].startswith("The Mosquitto broker app is stopped")
    supervised["store"] = {"repositories": [], "addons": []}
    supervised["refresh"]()
    news = watch.news(now + timedelta(minutes=21), False, "en")
    assert news.items[0].report_name == "An app"


async def test_apps_held_while_starting_or_busy(
    hass: HomeAssistant, supervised: dict[str, Any]
) -> None:
    """The start, an update, a backup or a Supervisor job: held, clock again.

    Only for an app not reported yet; one already reported stays, since the
    same time.
    """
    watch = AddonWatch(hass, {})
    watch.start()
    now = dt_util.utcnow()
    # Starting: held (System health says it is checking).
    assert watch.news(now, True, "en") == HealthNews(held=True)
    # The 20 minutes count from the end of the start grace.
    assert watch.news(now + timedelta(minutes=19), False, "en").items == ()
    later = now + timedelta(minutes=25)
    reported = watch.news(later, False, "en")
    assert [i.since for i in reported.items] == [now, now]
    # One of the Supervisor's updates installing (an app's): busy.
    registry = er.async_get(hass)
    app_update = registry.async_get_or_create(
        "update", "hassio", "core_mosquitto_version_latest"
    ).entity_id
    hass.states.async_set(app_update, "on", {"in_progress": True})
    assert watch.busy(later)
    # Meanwhile the update stops another app: its clock waits; those already
    # reported stay as they were.
    supervised["addons"]["core_matter"] = _app("Matter Server")
    supervised["refresh"]()
    for minutes in (0, 30, 60):
        assert watch.news(later + timedelta(minutes=minutes), False, "en") == reported
    hass.states.async_set(app_update, "on", {"in_progress": False})
    done = later + timedelta(minutes=60)
    assert not watch.busy(done)
    assert watch.news(done + timedelta(minutes=19), False, "en") == reported
    news = watch.news(done + timedelta(minutes=20), False, "en")
    assert [(i.key, i.since) for i in news.items] == [
        ("core_matter", done),
        ("core_mosquitto", now),
        ("local_grandma", now),
    ]
    # Any other update installing (Zigbee, ESPHome firmware): not busy.
    firmware = registry.async_get_or_create("update", "zha", "0x00158d0001").entity_id
    hass.states.async_set(firmware, "on", {"in_progress": True})
    hass.states.async_set("update.not_registered", "on", {"in_progress": True})
    assert not watch.busy(done)
    supervised["addons"]["core_matter"] = _app("Matter Server", "started")
    supervised["refresh"]()
    # Home Assistant's backup manager at work.
    hass.config.components.add("backup")
    with patch(
        "homeassistant.components.backup.async_get_manager",
        return_value=MagicMock(state="create_backup"),
    ):
        assert watch.busy(later)
    with patch(
        "homeassistant.components.backup.async_get_manager",
        return_value=MagicMock(state="idle"),
    ):
        assert not watch.busy(later)
    with patch(
        "homeassistant.components.backup.async_get_manager", side_effect=KeyError
    ):
        assert not watch.busy(later)
    hass.config.components.remove("backup")
    # The Supervisor frozen for a backup (or not ready: not busy).
    supervised["info"] = {"state": "freeze"}
    supervised["refresh"]()
    assert watch.busy(later)
    supervised["info"] = None
    supervised["refresh"]()
    assert not watch.busy(later)
    # A Supervisor backup job, from its events, until it is done.
    job = {"uuid": "j1", "name": "backup_manager_full_backup", "done": False}
    async_dispatcher_send(hass, SUPERVISOR_EVENT, {"event": "job", "data": job})
    assert watch.busy(dt_util.utcnow())
    async_dispatcher_send(
        hass, SUPERVISOR_EVENT, {"event": "job", "data": {**job, "done": True}}
    )
    assert not watch.busy(dt_util.utcnow())
    # Other events and jobs: not ours.
    for event in (
        "not a dict",
        {"event": "addon"},
        {"event": "job", "data": "x"},
        {"event": "job", "data": {"uuid": "j2", "name": "addon_start"}},
        {"event": "job", "data": {"name": "addon_update"}},
    ):
        async_dispatcher_send(hass, SUPERVISOR_EVENT, event)
    assert watch.jobs == {}
    # A job whose end never came stops holding after 3 hours.
    async_dispatcher_send(
        hass,
        SUPERVISOR_EVENT,
        {"event": "job", "data": {"uuid": "j3", "name": "addon_update"}},
    )
    assert watch.busy(dt_util.utcnow())
    assert not watch.busy(dt_util.utcnow() + JOB_MAX_AGE)
    # Bounded.
    for n in range(MAX_JOBS + 5):
        watch._supervisor_event(
            {"event": "job", "data": {"uuid": f"u{n}", "name": "addon_update"}}
        )
    assert len(watch.jobs) == MAX_JOBS
    watch.stop()
    watch.stop()


async def test_a_reported_app_stays_reported_through_a_backup(
    hass: HomeAssistant, supervised: dict[str, Any]
) -> None:
    """Never resolved and reopened around every nightly backup: the same since."""
    watch = AddonWatch(hass, {})
    system = SystemHealthEvaluator(hass, "system_health", "System", {})
    system.memory = MagicMock(data={})
    system.sources = [watch.news]
    t0 = dt_util.utcnow()
    assert system.evaluate(t0).ok is True
    reported = system.evaluate(t0 + timedelta(minutes=21))
    assert (reported.ok, reported.problems) == (False, 2)
    assert {i.since for i in reported.items} == {t0}
    hass.config.components.add("backup")
    with patch(
        "homeassistant.components.backup.async_get_manager",
        return_value=MagicMock(state="create_backup"),
    ):
        # A cold backup stops Matter Server too: not counted meanwhile.
        supervised["addons"]["core_matter"] = _app("Matter Server")
        supervised["refresh"]()
        for minutes in range(22, 60):
            result = system.evaluate(t0 + timedelta(minutes=minutes))
            assert result.ok is False
            assert result.items == reported.items
            assert result.reason == reported.reason
        # Started again after the backup: never counted.
        supervised["addons"]["core_matter"] = _app("Matter Server", "started")
        supervised["refresh"]()
    hass.config.components.remove("backup")
    for minutes in (60, 90):
        result = system.evaluate(t0 + timedelta(minutes=minutes))
        assert result.items == reported.items


async def test_apps_ignored_snoozed_or_already_in_repairs(
    hass: HomeAssistant, supervised: dict[str, Any]
) -> None:
    """Ignored for good, until it runs again, or the Supervisor's own repair."""
    released: list[list[str]] = []
    watch = AddonWatch(
        hass,
        {
            CONF_IGNORED_ADDONS: ["local_grandma"],
            CONF_SNOOZED_ADDONS: ["core_matter", "gone"],
        },
    )
    watch.on_released = released.append
    now = dt_util.utcnow()
    watch.news(now, False, "en")
    # Running again (and one that was removed): the snooze ends by itself.
    assert released == [["core_matter", "gone"]]
    assert watch.snoozed == set()
    ir.async_create_issue(
        hass,
        "hassio",
        "abc123",
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="issue_addon_boot_fail",
        translation_placeholders={"reference": "core_mosquitto"},
    )
    assert watch.news(now + timedelta(minutes=30), False, "en") == HealthNews()


@pytest.mark.parametrize("disabled", [True, False])
async def test_an_app_stopped_because_its_integration_is_disabled(
    hass: HomeAssistant, supervised: dict[str, Any], disabled: bool
) -> None:
    """Disabling Matter or Z-Wave JS stops its app, start at boot left on (0.7.3).

    Home Assistant does that itself (the user's choice): never "app stopped".
    Merely failing (enabled, not running): as any app.
    """
    supervised["addons"] = {
        "core_matter_server": _app("Matter Server"),
        "core_zwave_js": _app("Z-Wave JS"),
    }
    supervised["refresh"]()
    for domain in ("matter", "zwave_js"):
        entry = MockConfigEntry(
            domain=domain, disabled_by=ConfigEntryDisabler.USER if disabled else None
        )
        entry.add_to_hass(hass)
        if not disabled:
            entry.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    watch = AddonWatch(hass, {})
    now = dt_util.utcnow()
    watch.news(now, False, "en")
    watch.confirmed = {"core_matter_server", "core_zwave_js"}
    news = watch.news(now + timedelta(minutes=30), False, "en")
    if not disabled:
        assert [i.key for i in news.items] == ["core_matter_server", "core_zwave_js"]
        return
    assert news == HealthNews()
    assert watch.stopped_since == {}
    # A second Matter entry, enabled: Matter isn't off, its app counts again.
    MockConfigEntry(domain="matter").add_to_hass(hass)
    watch.news(now + timedelta(minutes=31), False, "en")
    watch.confirmed = {"core_matter_server"}
    news = watch.news(now + timedelta(minutes=52), False, "en")
    assert [i.key for i in news.items] == ["core_matter_server"]


async def test_apps_without_the_supervisor(hass: HomeAssistant) -> None:
    """Container or Core: nothing at all (not even a listener)."""
    watch = AddonWatch(hass, {})
    watch.start()
    assert not watch.supervised
    assert watch.news(dt_util.utcnow(), False, "en") == HealthNews()
    watch.stop()
    # The Supervisor not ready yet: nothing either.
    hass.config.components.add("hassio")
    with (
        patch("custom_components.watchfor.addons.is_hassio", return_value=True),
        patch.dict(
            sys.modules,
            {"homeassistant.components.hassio": _supervisor(RuntimeError("not ready"))},
        ),
    ):
        assert watch.news(dt_util.utcnow(), False, "en") == HealthNews()
        assert watch.own_names() == {}
    hass.config.components.remove("hassio")


def test_app_settings_and_undo() -> None:
    options: dict[str, Any] = {}
    apply_addon_changes(options, {"ignore_addon": "core_ssh"})
    apply_addon_changes(options, {"snooze_addon": "core_matter"})
    assert options == {
        CONF_IGNORED_ADDONS: ["core_ssh"],
        CONF_SNOOZED_ADDONS: ["core_matter"],
    }
    assert addon_undo({}, {"snooze_addon": "core_matter"}) == {
        "unsnooze_addon": "core_matter"
    }
    assert addon_undo(options, {"unignore_addon": "core_ssh"}) == {
        "ignore_addon": "core_ssh"
    }
    apply_addon_changes(options, {"unignore_addon": "core_ssh"})
    apply_addon_changes(options, {"unsnooze_addon": "core_matter"})
    assert options == {}


# --------------------------------------------------------------- the report


def test_private_rows_are_kinds_only() -> None:
    """Error spikes one row; each app a row; "Problem"; no names (body 51)."""
    rows = [
        ReportItem(kind=KIND_REPAIR, ok=True, name="Supervisor"),
        ReportItem(kind=KIND_ERROR_SPIKE, ok=False, name="MQTT", integration="mqtt"),
        ReportItem(kind=KIND_ERROR_SPIKE, ok=False, name="ZHA", integration="zha"),
        ReportItem(kind=KIND_ADDON_STOPPED, ok=False, name="Grandma", id=None),
        ReportItem(kind=KIND_ADDON_STOPPED, ok=False, name="Mosquitto", id="core_m"),
    ]
    out = private_system_rows(rows)
    assert [(i.kind, i.name, i.state) for i in out] == [
        (KIND_REPAIR, "Supervisor", None),
        (KIND_ERROR_SPIKE, "", "Problem"),
        (KIND_ADDON_STOPPED, "", "Problem"),
        (KIND_ADDON_STOPPED, "", "Problem"),
    ]
    assert {KIND_ERROR_SPIKE, KIND_ADDON_STOPPED} <= set(PRIVATE_ITEM_KINDS)
    sent = [
        Item(ok=i.ok, kind=i.kind, state=i.state or "").as_dict(
            battery_check=False, private=True
        )
        for i in out[1:]
    ]
    assert sent == [
        {"kind": "error_spike", "ok": False, "state": "Problem"},
        {"kind": "addon_stopped", "ok": False, "state": "Problem"},
        {"kind": "addon_stopped", "ok": False, "state": "Problem"},
    ]


async def _home_with_problems(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    supervised: dict[str, Any],
    **options: Any,
) -> dict[str, Any]:
    """A registered home with a spiking integration and two stopped apps."""
    freezer.move_to(NOW)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(),
            options=entry_options(
                **{
                    CONF_PRESETS: {"alive": True, "system_health": True},
                    CONF_WATCHES: [],
                    **options,
                }
            ),
        ),
    )
    errors = entry.runtime_data.heartbeats.errors
    loud = Bucket(400, {"mqtt": 312, "zha": 60})
    errors.hours = {
        **{h: Bucket(10, {"mqtt": 4, "zha": 2}) for h in range(H - 100, H - 2)},
        H - 2: loud,
        H - 1: loud,
    }
    errors._judge(H - 1)
    await settle(hass, freezer, 61)
    await settle(hass, freezer, 21 * 60)
    await passes(hass, freezer, 6)
    return entry.runtime_data.heartbeats


async def test_the_report_in_standard_mode(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    supervised: dict[str, Any],
) -> None:
    """Integrations and counts; an app by its public name or "An app"."""
    await _home_with_problems(hass, freezer, supervised)
    doc = last_report(home_ping)
    system = check(doc, "system_health")
    assert system["status"] == "problem"
    items = {(i["kind"], i["name"]): i for i in system["items"]}
    mqtt = items[("error_spike", integration_name(hass, "mqtt"))]
    assert mqtt["integration"] == "mqtt"
    assert mqtt["state"] == "312 errors in the last hour"
    assert ("error_spike", integration_name(hass, "zha")) in items
    assert items[("addon_stopped", "Mosquitto broker")]["id"] == "core_mosquitto"
    unnamed = items[("addon_stopped", "An app")]
    assert "id" not in unnamed
    assert unnamed["state"] == "Stopped with an error"
    body = json.dumps(doc)
    assert "Grandma" not in body
    assert "local_grandma" not in body
    assert "logged 312 errors in the last hour (usually about 4)" in system["summary"]
    assert system["counts"]["problem"] == 4


async def test_the_report_in_private_mode(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    supervised: dict[str, Any],
) -> None:
    """Totals only: one error-log row, a row per app, no names (body 51)."""
    await _home_with_problems(hass, freezer, supervised, **{CONF_PRIVATE_MODE: True})
    doc = last_report(home_ping)
    system = check(doc, "system_health")
    assert system["status"] == "problem"
    assert "summary" not in system
    assert system["items"] == [
        {"kind": "error_spike", "ok": False, "state": "Problem"},
        {"kind": "addon_stopped", "ok": False, "state": "Problem"},
        {"kind": "addon_stopped", "ok": False, "state": "Problem"},
    ]
    assert system["counts"] == {"problem": 3, "ok": 0}
    body = json.dumps(doc)
    # The count as a value or in words (a hex hash may hold the digits).
    for word in ("mqtt", "zha", "Mosquitto", "Grandma", "core_", ": 312", "312 "):
        assert word not in body


# ---------------------------------------------------- Ignore from the card


async def _set(hass: HomeAssistant, ws: Any, changes: dict[str, Any]) -> dict[str, Any]:
    client = await ws(hass)
    await client.send_json_auto_id(
        {"type": "watchfor/settings/set", "changes": changes}
    )
    answer: dict[str, Any] = await client.receive_json()
    await hass.async_block_till_done(wait_background_tasks=True)
    return answer


async def test_ignore_and_undo_from_the_card(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: Any,
    supervised: dict[str, Any],
) -> None:
    """Each Ignore has its Undo; Ignored & paused lists each with its way back."""
    entry = await setup_entry(hass, make_config_entry())
    for changes, undo in (
        ({"ignore_error_log": "mqtt"}, {"unignore_error_log": "mqtt"}),
        ({"snooze_error_log": TOTAL}, {"unsnooze_error_log": TOTAL}),
        ({"ignore_addon": "local_grandma"}, {"unignore_addon": "local_grandma"}),
        ({"snooze_addon": "core_mosquitto"}, {"unsnooze_addon": "core_mosquitto"}),
    ):
        answer = await _set(hass, hass_ws_client, changes)
        assert answer["result"]["undo"] == undo
    assert entry.options[CONF_IGNORED_ERROR_LOGS] == ["mqtt"]
    assert entry.options[CONF_SNOOZED_ADDONS] == ["core_mosquitto"]
    # Reloaded with them.
    manager = entry.runtime_data.heartbeats
    assert manager.errors.ignored == {"mqtt"}
    assert manager.addons.ignored == {"local_grandma"}
    rows = {
        r["key"]: r
        for r in silenced_payload(hass, entry)["rows"]
        if r["kind"] in ("errors", "addon")
    }
    assert {k: (r["group"], r["action"], r.get("until")) for k, r in rows.items()} == {
        "snr:_total": ("muted", "unsnooze_error_log", "until_calm"),
        "exr:mqtt": ("ignored", "unignore_error_log", None),
        "sna:core_mosquitto": ("muted", "unsnooze_addon", "until_running"),
        "exa:local_grandma": ("ignored", "unignore_addon", None),
    }
    assert rows["snr:_total"]["name"] == "Home Assistant"
    assert rows["exa:local_grandma"]["name"] == "Grandma's tracker"
    # Undo from Ignored & paused.
    answer = await _set(hass, hass_ws_client, {"unignore_error_log": "mqtt"})
    assert answer["result"]["undo"] == {"ignore_error_log": "mqtt"}
    assert CONF_IGNORED_ERROR_LOGS not in entry.options
    # Never a free word.
    for bad in (
        {"ignore_error_log": "Grandma's room"},
        {"ignore_addon": "../etc"},
        {"snooze_addon": ""},
        {"snooze_error_log": 3},
    ):
        answer = await _set(hass, hass_ws_client, bad)
        assert answer["success"] is False
        assert answer["error"]["code"] == "invalid_format"


def _system(entry: Any) -> SystemHealthEvaluator:
    system = entry.runtime_data.heartbeats.runners["system_health"].evaluator
    assert isinstance(system, SystemHealthEvaluator)
    return system


def _devices(entry: Any) -> DeviceHealthEvaluator:
    health = entry.runtime_data.heartbeats.runners["device_health"].evaluator
    assert isinstance(health, DeviceHealthEvaluator)
    return health


async def _reported_with_a_failing_integration(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> tuple[MockConfigEntry, datetime, str, str]:
    """Two apps reported; integrations failing for 21 minutes.

    Hue (no devices: System health's), Z-Wave (a device: Device health's).
    """
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())
    hue = MockConfigEntry(domain="hue", title="Hue")
    hue.add_to_hass(hass)
    hue.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    zwave = MockConfigEntry(domain="zwave_js", title="Z-Wave")
    zwave.add_to_hass(hass)
    zwave.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    lock = dr.async_get(hass).async_get_or_create(
        config_entry_id=zwave.entry_id, identifiers={("zwave_js", "lock")}, name="Lock"
    )
    er.async_get(hass).async_get_or_create(
        "lock", "zwave_js", "front", config_entry=zwave, device_id=lock.id
    )
    await hass.async_block_till_done()
    t0 = dt_util.utcnow()
    _system(entry).evaluate(t0)
    _devices(entry).evaluate(t0)
    freezer.tick(timedelta(minutes=21))
    result = _system(entry).evaluate(dt_util.utcnow())
    assert {(i.key, i.since) for i in result.items if i.kind == KIND_ADDON_STOPPED} == {
        ("core_mosquitto", t0),
        ("local_grandma", t0),
    }
    assert _system(entry).failing_since == {hue.entry_id: t0}
    assert _devices(entry).failing_since == {zwave.entry_id: t0}
    return entry, t0, hue.entry_id, zwave.entry_id


async def test_a_quiet_reload_keeps_what_system_and_device_health_know(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    supervised: dict[str, Any],
) -> None:
    """Ignore one app (a quiet reload): the other stays, since the same time.

    Never resolved and reopened by a settings change; a failing
    integration's wait goes on too, in System health and Device health.
    """
    entry, t0, hue, zwave = await _reported_with_a_failing_integration(hass, freezer)
    asked = list(supervised["asked"])
    # What the dashboard's Ignore does: the option, then a quiet reload.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_IGNORED_ADDONS: ["local_grandma"]}
    )
    async_quiet_reload(hass, entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.heartbeats.addons.ignored == {"local_grandma"}
    freezer.tick(timedelta(minutes=1))
    result = _system(entry).evaluate(dt_util.utcnow())
    assert [(i.key, i.since) for i in result.items if i.kind == KIND_ADDON_STOPPED] == [
        ("core_mosquitto", t0)
    ]
    assert _system(entry).failing_since == {hue: t0}
    assert result.reason.startswith("Integrations not loading: hue (retrying)")
    _devices(entry).evaluate(dt_util.utcnow())
    assert _devices(entry).failing_since == {zwave: t0}
    # Already reported: not asked again.
    assert supervised["asked"] == asked
    # The carry is taken once.
    assert entry.entry_id not in hass.data.get(DATA_HEALTH_CARRY, {})


async def test_a_full_reload_starts_system_and_device_health_afresh(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    supervised: dict[str, Any],
) -> None:
    """Not a quiet reload (Configure, Home Assistant's own): clocks from zero."""
    entry, _, hue, zwave = await _reported_with_a_failing_integration(hass, freezer)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    now = dt_util.utcnow()
    result = _system(entry).evaluate(now)
    assert not [i for i in result.items if i.kind == KIND_ADDON_STOPPED]
    assert entry.runtime_data.heartbeats.addons.stopped_since == {
        "core_mosquitto": now,
        "local_grandma": now,
    }
    assert _system(entry).failing_since == {hue: now}
    _devices(entry).evaluate(now)
    assert _devices(entry).failing_since == {zwave: now}
    assert entry.entry_id not in hass.data.get(DATA_HEALTH_CARRY, {})


async def test_a_failed_quiet_reload_leaves_no_clocks_for_later(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    supervised: dict[str, Any],
) -> None:
    """A quiet reload whose setup fails; two days later a plain reload.

    What it carried goes once it settles (two minutes after the failed
    setup): the apps start their 20 minutes afresh, the failing
    integrations their wait, never from a days-old clock.
    """
    entry, _, hue, zwave = await _reported_with_a_failing_integration(hass, freezer)
    mock_client.get_me.side_effect = WatchForConnectionError("down")
    async_quiet_reload(hass, entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.entry_id in hass.data[DATA_HEALTH_CARRY]
    freezer.tick(timedelta(days=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.entry_id not in hass.data[DATA_QUIET]
    assert entry.entry_id not in hass.data[DATA_HEALTH_CARRY]
    mock_client.get_me.side_effect = None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    now = dt_util.utcnow()
    result = _system(entry).evaluate(now)
    assert not [i for i in result.items if i.kind == KIND_ADDON_STOPPED]
    assert entry.runtime_data.heartbeats.addons.stopped_since == {
        "core_mosquitto": now,
        "local_grandma": now,
    }
    assert _system(entry).failing_since == {hue: now}
    _devices(entry).evaluate(now)
    assert _devices(entry).failing_since == {zwave: now}


async def test_a_plain_reload_never_takes_carried_clocks(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    supervised: dict[str, Any],
) -> None:
    """Days-old clocks left in the carry, no quiet reload: a fresh start.

    A plain unload drops what is carried; one that is there anyway at the
    next start (``take_carry``'s guard: only a quiet reload takes it) is
    never the apps' or the failing integrations' clock.
    """
    entry, _, hue, zwave = await _reported_with_a_failing_integration(hass, freezer)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    old = dt_util.utcnow() - timedelta(days=2)
    hass.data.setdefault(DATA_HEALTH_CARRY, {})[entry.entry_id] = HealthCarry(
        stopped_since={"core_mosquitto": old, "local_grandma": old},
        reported=frozenset({"core_mosquitto", "local_grandma"}),
        failing_since={hue: old},
        device_failing_since={zwave: old},
    )
    assert entry.entry_id not in hass.data.get(DATA_QUIET, {})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    now = dt_util.utcnow()
    result = _system(entry).evaluate(now)
    assert not [i for i in result.items if i.kind == KIND_ADDON_STOPPED]
    assert entry.runtime_data.heartbeats.addons.stopped_since == {
        "core_mosquitto": now,
        "local_grandma": now,
    }
    assert entry.runtime_data.heartbeats.addons.reported == set()
    assert _system(entry).failing_since == {hue: now}
    _devices(entry).evaluate(now)
    assert _devices(entry).failing_since == {zwave: now}
    # Gone, never waiting for a later start.
    assert entry.entry_id not in hass.data[DATA_HEALTH_CARRY]


async def test_a_snooze_released_by_the_manager(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    supervised: dict[str, Any],
) -> None:
    """Running again: the app's snooze leaves the options, without a reload."""
    options = entry_options(**{CONF_SNOOZED_ADDONS: ["core_matter", "core_mosquitto"]})
    entry = await setup_entry(hass, make_config_entry(options=options))
    manager = entry.runtime_data.heartbeats
    system = manager.runners["system_health"].evaluator
    assert isinstance(system, SystemHealthEvaluator)
    system.evaluate(dt_util.utcnow())
    assert entry.options[CONF_SNOOZED_ADDONS] == ["core_mosquitto"]
    supervised["addons"]["core_mosquitto"] = _app("Mosquitto broker", "started")
    supervised["refresh"]()
    system.evaluate(dt_util.utcnow())
    assert CONF_SNOOZED_ADDONS not in entry.options
    # Something not in the options: nothing changes.
    manager._release(CONF_SNOOZED_ADDONS, ["nothing"])
    assert CONF_SNOOZED_ADDONS not in entry.options


async def test_diagnostics_redact_the_apps(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_client: ClientSessionGenerator,
) -> None:
    """A local app's slug can be personal ("local_grandma"): never exported."""
    options = entry_options(
        **{
            CONF_IGNORED_ADDONS: ["local_grandma"],
            CONF_SNOOZED_ADDONS: ["local_grandpa_tracker"],
            CONF_IGNORED_ERROR_LOGS: ["mqtt"],
        }
    )
    entry = await setup_entry(hass, make_config_entry(options=options))
    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    dumped = json.dumps(result)
    assert "grandma" not in dumped
    assert "grandpa" not in dumped
    exported = result["entry"]["options"]
    assert exported[CONF_IGNORED_ADDONS] == "**REDACTED**"
    assert exported[CONF_SNOOZED_ADDONS] == "**REDACTED**"
    # An integration's domain is no one's name.
    assert exported[CONF_IGNORED_ERROR_LOGS] == ["mqtt"]


# --------------------------------------------- 0.7.3: a dot in an app's slug

PARADOX = "e92a3241_paradox_alarm_interface_3.x"


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        (PARADOX, True),
        ("core_mosquitto", True),
        ("a0d7b954_vscode", True),
        ("x" * 64, True),
        ("x" * 65, False),
        ("", False),
        (".", False),
        ("..", False),
        ("../etc", False),
        ("a/b", False),
        ("a b", False),
        (" core_ssh", False),
        ("core_ssh\n", False),
        ("ąžuolas", False),
        (3, False),
        (None, False),
    ],
)
def test_app_slugs_as_the_supervisor_has_them(value: Any, ok: bool) -> None:
    """Letters, digits, "-", "_" and "." (the Supervisor's pattern); 64 at most."""
    if ok:
        assert _slug(value) == value
    else:
        with pytest.raises(probatio.Invalid):
            _slug(value)


async def test_an_app_with_a_dot_ignored_paused_and_released(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: Any,
    supervised: dict[str, Any],
) -> None:
    """Paradox Alarm Interface 3.x (a real slug with a dot), as on 0.7.2's P1.

    Ignore → Ignored & paused → Undo; until it runs again → released by
    itself once it runs.
    """
    supervised["addons"][PARADOX] = _app("Paradox Alarm Interface")
    supervised["refresh"]()
    entry = await setup_entry(hass, make_config_entry())
    answer = await _set(hass, hass_ws_client, {"ignore_addon": PARADOX})
    assert answer["success"] is True
    assert answer["result"]["undo"] == {"unignore_addon": PARADOX}
    assert entry.options[CONF_IGNORED_ADDONS] == [PARADOX]
    assert entry.runtime_data.heartbeats.addons.ignored == {PARADOX}
    rows = {r["key"]: r for r in silenced_payload(hass, entry)["rows"]}
    row = rows[f"exa:{PARADOX}"]
    assert (row["group"], row["action"], row["id"]) == (
        "ignored",
        "unignore_addon",
        PARADOX,
    )
    assert row["name"] == "Paradox Alarm Interface"
    answer = await _set(hass, hass_ws_client, {row["action"]: row["id"]})
    assert answer["success"] is True
    assert CONF_IGNORED_ADDONS not in entry.options
    # Until it runs again: muted, then released once it runs.
    answer = await _set(hass, hass_ws_client, {"snooze_addon": PARADOX})
    assert answer["result"]["undo"] == {"unsnooze_addon": PARADOX}
    assert entry.options[CONF_SNOOZED_ADDONS] == [PARADOX]
    rows = {r["key"]: r for r in silenced_payload(hass, entry)["rows"]}
    assert rows[f"sna:{PARADOX}"]["until"] == "until_running"
    supervised["addons"][PARADOX] = _app("Paradox Alarm Interface", state="started")
    supervised["refresh"]()
    entry.runtime_data.heartbeats.addons.news(dt_util.utcnow(), False, "en")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert CONF_SNOOZED_ADDONS not in entry.options
