"""0.7: after a watch turns OK, WatchFor is read again soon (its incident closes).

0.7.2 QA: also after it turns failing (its incident opens).

Without it the card showed the watch OK with its incident still open (amber)
until the next poll. One refresh about 25 s later, however many watches
turned OK meanwhile.
"""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.watchfor.catch_up import (
    CATCH_UP_JITTER_SECONDS,
    CATCH_UP_SECONDS,
    IncidentCatchUp,
)

from .conftest import MockClient
from .test_v050_gone import WATCH_ID, start, tick, watch
from .test_v050_sensors import zha_leak


async def wait(hass: HomeAssistant, freezer: FrozenDateTimeFactory, s: float) -> None:
    """Let `s` seconds pass."""
    freezer.tick(timedelta(seconds=s))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_debounced_and_coalesced(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Three watches turning OK: one refresh, CATCH_UP_SECONDS after the first."""
    refresh = AsyncMock()
    catch_up = IncidentCatchUp(hass, refresh, jitter=0)
    catch_up.watch_ok()
    await wait(hass, freezer, 5)
    catch_up.watch_ok()
    catch_up.watch_ok()
    await wait(hass, freezer, CATCH_UP_SECONDS - 10)
    refresh.assert_not_called()
    await wait(hass, freezer, 6)
    assert refresh.await_count == 1
    # Nothing more without another turn.
    await wait(hass, freezer, CATCH_UP_SECONDS * 3)
    assert refresh.await_count == 1
    # A later turn: one more.
    catch_up.watch_ok()
    await wait(hass, freezer, CATCH_UP_SECONDS + 1)
    assert refresh.await_count == 2
    # Unloaded: never again.
    catch_up.watch_ok()
    catch_up.stop()
    await wait(hass, freezer, CATCH_UP_SECONDS + 1)
    assert refresh.await_count == 2


async def test_a_watch_turning_ok_reads_watchfor_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Two watches fixed within seconds: one refresh; staying OK: none."""
    first = zha_leak(hass)
    second = zha_leak(hass, ieee="00:11:22:33:44:55:66:77", name="Kitchen leak")
    hass.states.async_set(first, "on")
    hass.states.async_set(second, "on")
    entry = await start(
        hass, watch(first), watch(second, id=f"{WATCH_ID}b", name="Kitchen leak")
    )
    await tick(hass, freezer, 1)
    heartbeats = entry.runtime_data.heartbeats
    assert {r.state for r in heartbeats.runners.values()} == {"failing"}
    coordinator = entry.runtime_data.coordinator
    coordinator.async_request_refresh = AsyncMock()
    delay = heartbeats.catch_up.delay

    hass.states.async_set(first, "off")
    await wait(hass, freezer, 3)
    hass.states.async_set(second, "off")
    await wait(hass, freezer, 3)
    assert {r.state for r in heartbeats.runners.values()} == {"ok"}
    coordinator.async_request_refresh.assert_not_called()
    await wait(hass, freezer, delay)
    assert coordinator.async_request_refresh.await_count == 1

    # OK and staying OK (a sensor update, no turn): no extra refresh.
    hass.states.async_set(first, "off", {"note": "still dry"})
    await wait(hass, freezer, delay + 1)
    assert coordinator.async_request_refresh.await_count == 1


async def test_a_watch_turning_failing_reads_watchfor_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """0.7.2 QA: a watch turning failing reads WatchFor again soon (its new incident)."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "off")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 1)
    heartbeats = entry.runtime_data.heartbeats
    assert {r.state for r in heartbeats.runners.values()} == {"ok"}
    coordinator = entry.runtime_data.coordinator
    coordinator.async_request_refresh = AsyncMock()
    delay = heartbeats.catch_up.delay

    hass.states.async_set(leak, "on")
    await wait(hass, freezer, 3)
    assert {r.state for r in heartbeats.runners.values()} == {"failing"}
    coordinator.async_request_refresh.assert_not_called()
    await wait(hass, freezer, delay)
    assert coordinator.async_request_refresh.await_count == 1

    # Failing and staying failing: no extra refresh.
    hass.states.async_set(leak, "on", {"note": "still wet"})
    await wait(hass, freezer, delay + 1)
    assert coordinator.async_request_refresh.await_count == 1


async def test_a_watch_that_cant_check_reads_watchfor_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """0.7.2 QA final: "not checked" turning "can't check" reads WatchFor again soon.

    The watch is "unknown" before and after (never OK, never failing), yet
    WatchFor opens its "sensors gone" incident: Open incidents said "None"
    for a whole poll. Its first verdict at the start: no extra read.
    """
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable")
    entry = await start(hass, watch(leak))
    coordinator = entry.runtime_data.coordinator
    coordinator.async_request_refresh = AsyncMock()
    heartbeats = entry.runtime_data.heartbeats
    delay = heartbeats.catch_up.delay
    home = heartbeats.home
    await tick(hass, freezer, 1)
    (runner,) = heartbeats.runners.values()
    assert runner.shown_ok is None
    await wait(hass, freezer, delay + 1)
    coordinator.async_request_refresh.assert_not_called()

    for _ in range(20):
        await tick(hass, freezer, 1)
        if any(c.status == "problem" for c in home.current_checks(dt_util.utcnow())):
            break
    assert runner.shown_ok is False
    assert heartbeats._card_state(runner) == "unknown"
    await wait(hass, freezer, delay)
    reads = coordinator.async_request_refresh.await_count
    assert reads == 1

    # Can't check and staying so: nothing more.
    await tick(hass, freezer, 3)
    assert coordinator.async_request_refresh.await_count == reads


async def test_each_home_waits_its_own_few_seconds_more(hass: HomeAssistant) -> None:
    """0.7.2 review (round 4): homes an outage reaches at once don't read WatchFor in step."""
    delays = {IncidentCatchUp(hass, AsyncMock()).delay for _ in range(40)}
    assert len(delays) > 1
    assert all(
        CATCH_UP_SECONDS <= d <= CATCH_UP_SECONDS + CATCH_UP_JITTER_SECONDS
        for d in delays
    )
    assert IncidentCatchUp(hass, AsyncMock(), jitter=2).delay == CATCH_UP_SECONDS + 2
