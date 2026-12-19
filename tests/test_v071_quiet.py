"""0.7.1: an options save that reloads keeps every entity's state."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryDisabler,
    ConfigEntryState,
)
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.watchfor.api.exceptions import WatchForConnectionError
from custom_components.watchfor.const import CONF_RESTART_GRACE_MINUTES, DOMAIN
from custom_components.watchfor.heartbeats import DATA_RESULTS_CARRY
from custom_components.watchfor.home import DATA_CARRY
from custom_components.watchfor.host import DATA_HOST_CARRY, KIND_CPU
from custom_components.watchfor.quiet import (
    CARRIES,
    DATA_QUIET,
    QUIET_HOLD,
    async_quiet_reload,
    async_quiet_settle,
    async_schedule_settle,
    mark_quiet,
    take_carry,
)

from .conftest import MockClient, entry_options, make_config_entry, setup_entry
from .test_home import home_ping  # noqa: F401
from .test_options_flow import _configure, _finish, _open, _schema


def _watchfor_ids(hass: HomeAssistant, entry_id: str) -> set[str]:
    return {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
    }


async def test_an_options_save_never_flaps_the_entities(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """A save that reloads: no entity goes unavailable or unknown.

    The same boot goes on, and nothing is sent to WatchFor when the checks
    didn't change.
    """
    entry = await setup_entry(hass, make_config_entry())
    # Saved once as the form has it (its defaults stored).
    result = await _open(hass, entry, "advanced")
    defaults = {
        name: key.default()
        for name, key in _schema(result).items()
        if callable(getattr(key, "default", None)) and key.default() is not None
    }
    await _finish(hass, await _configure(hass, result, defaults))
    # The entities that have a state (some are off by default).
    ids = {i for i in _watchfor_ids(hass, entry.entry_id) if hass.states.get(i)}
    assert len(ids) > 10
    before = {i: hass.states.get(i) for i in ids}
    boot = entry.runtime_data.heartbeats.home.boot
    heartbeats = entry.runtime_data.heartbeats
    mock_client.put_home_checks.reset_mock()
    mock_client.create_home.reset_mock()
    seen: list[tuple[str, str | None, str | None]] = []

    @callback
    def changed(event: Event[Any]) -> None:
        if event.data["entity_id"] in ids:
            old, new = event.data["old_state"], event.data["new_state"]
            seen.append(
                (
                    event.data["entity_id"],
                    old.state if old else None,
                    new.state if new else None,
                )
            )

    unsub = hass.bus.async_listen("state_changed", changed)
    result = await _open(hass, entry, "advanced")
    await _finish(
        hass, await _configure(hass, result, {**defaults, "restart_grace_minutes": 20})
    )
    unsub()
    # It reloaded (a new manager), quietly.
    assert entry.runtime_data.heartbeats is not heartbeats
    assert entry.runtime_data.heartbeats.home.boot == boot
    # Never to "unavailable" or "unknown" (or removed): a state already
    # unknown (a button never pressed) stays so, nothing else changes.
    assert not [
        s
        for s in seen
        if s[2] in (STATE_UNAVAILABLE, STATE_UNKNOWN, None) and s[1] != s[2]
    ], seen
    assert all(old == new for _, old, new in seen), seen
    # Every state value is as it was (only attributes may change).
    for entity_id, state in before.items():
        assert hass.states.get(entity_id).state == state.state, entity_id
    mock_client.put_home_checks.assert_not_awaited()
    mock_client.create_home.assert_not_awaited()
    # Settled: nothing left out, nothing pending.
    async_quiet_settle(hass, entry.entry_id)
    assert entry.entry_id not in hass.data.get(DATA_QUIET, {})


async def test_what_does_not_come_back_says_so(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A watch removed in a quiet reload: its entity is "unavailable" then.

    Registered: as Home Assistant would; never registered: gone.
    """
    entry = await setup_entry(hass, make_config_entry())
    mark_quiet(hass, entry.entry_id)
    left = hass.data[DATA_QUIET][entry.entry_id]
    registered = next(
        i for i in _watchfor_ids(hass, entry.entry_id) if hass.states.get(i)
    )
    left.update({"sensor.watchfor_never_registered", registered})
    hass.states.async_set("sensor.watchfor_never_registered", "1")
    # The registered one is still loaded: it came back, nothing written.
    state = hass.states.get(registered).state
    async_quiet_settle(hass, entry.entry_id)
    assert hass.states.get(registered).state == state
    assert hass.states.get("sensor.watchfor_never_registered") is None
    # Nothing marked: nothing to settle (and settling twice is fine).
    async_quiet_settle(hass, entry.entry_id)
    async_schedule_settle(hass, entry.entry_id)
    # A registered entity that didn't come back: unavailable.
    gone = er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, "gone-watch", config_entry=entry
    )
    hass.states.async_set(gone.entity_id, "5")
    mark_quiet(hass, entry.entry_id)
    hass.data[DATA_QUIET][entry.entry_id].add(gone.entity_id)
    async_quiet_settle(hass, entry.entry_id)
    assert hass.states.get(gone.entity_id).state == STATE_UNAVAILABLE


async def test_only_a_quiet_reload_carries_anything(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Unloaded otherwise (disabled, removed, a plain reload): nothing carried.

    The entities then go unavailable as Home Assistant has them, and the
    next start begins from nothing (the start hold rules as ever).
    """
    from custom_components.watchfor.heartbeats import (  # noqa: PLC0415
        DATA_RESULTS_CARRY,
    )
    from custom_components.watchfor.host import DATA_HOST_CARRY  # noqa: PLC0415

    entry = await setup_entry(hass, make_config_entry())
    ids = {i for i in _watchfor_ids(hass, entry.entry_id) if hass.states.get(i)}
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.entry_id not in hass.data.get(DATA_RESULTS_CARRY, {})
    assert entry.entry_id not in hass.data.get(DATA_HOST_CARRY, {})
    assert {hass.states.get(i).state for i in ids} == {STATE_UNAVAILABLE}


async def _left_by_a_failed_quiet_reload(
    hass: HomeAssistant, mock_client: MockClient, entry: ConfigEntry
) -> datetime:
    """A quiet reload whose setup fails (WatchFor unreachable): retrying.

    What it handed over waits, the host's "CPU high since" clock with it.
    """
    mock_client.get_me.side_effect = WatchForConnectionError("down")
    async_quiet_reload(hass, entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.entry_id in hass.data[DATA_RESULTS_CARRY]
    since = dt_util.utcnow()
    host = hass.data[DATA_HOST_CARRY][entry.entry_id]
    hass.data[DATA_HOST_CARRY][entry.entry_id] = (*host[:5], {KIND_CPU: since})
    mock_client.get_me.side_effect = None
    return since


async def test_a_failed_quiet_reload_carries_nothing_past_its_settle(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Settled (two minutes on), its carry goes; days later a plain reload.

    The host starts afresh: never "CPU high" at once from a days-old clock.
    """
    entry = await setup_entry(hass, make_config_entry())
    await _left_by_a_failed_quiet_reload(hass, mock_client, entry)
    # Still unreachable when it settles.
    mock_client.get_me.side_effect = WatchForConnectionError("down")
    freezer.tick(QUIET_HOLD + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert entry.entry_id not in hass.data[DATA_QUIET]
    for key in CARRIES:
        assert entry.entry_id not in hass.data.get(key, {})
    freezer.tick(timedelta(days=2))
    mock_client.get_me.side_effect = None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.heartbeats.host._over == {}


async def test_a_carry_left_behind_goes_with_a_plain_reload(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Not a quiet reload: what an earlier one left is dropped, never taken."""
    entry = await setup_entry(hass, make_config_entry())
    host = ("", "no_source", "Home Assistant Core", None, {})
    hass.data.setdefault(DATA_HOST_CARRY, {})[entry.entry_id] = (
        *host,
        {KIND_CPU: dt_util.utcnow()},
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.heartbeats.host._over == {}
    assert entry.entry_id not in hass.data[DATA_HOST_CARRY]


async def test_only_a_quiet_start_takes_a_carry(hass: HomeAssistant) -> None:
    """A carry found by any other start (its quiet reload over) is dropped."""
    assert {DATA_RESULTS_CARRY, DATA_HOST_CARRY} <= CARRIES
    hass.data[DATA_HOST_CARRY] = {"e1": "old"}
    assert take_carry(hass, DATA_HOST_CARRY, "e1") is None
    assert "e1" not in hass.data[DATA_HOST_CARRY]
    hass.data[DATA_HOST_CARRY]["e1"] = "old"
    mark_quiet(hass, "e1")
    assert take_carry(hass, DATA_HOST_CARRY, "e1") == "old"
    assert take_carry(hass, DATA_HOST_CARRY, "e1") is None


async def test_a_quiet_reload_retried_at_once_still_carries(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Its setup retried before it settles: still quiet, it goes on."""
    entry = await setup_entry(hass, make_config_entry())
    since = await _left_by_a_failed_quiet_reload(hass, mock_client, entry)
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.heartbeats.host._over == {KIND_CPU: since}
    for key in CARRIES:
        assert entry.entry_id not in hass.data.get(key, {})


@pytest.mark.parametrize(
    ("quiet", "grace", "after", "kept"),
    [
        (False, None, timedelta(minutes=14), True),
        (True, None, timedelta(minutes=14), True),
        (True, None, timedelta(minutes=16), False),
        (False, 30, timedelta(minutes=20), True),
    ],
    ids=["plain", "quiet", "past-the-grace", "own-grace"],
)
async def test_the_home_goes_on_only_within_the_restart_grace(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    quiet: bool,
    grace: int | None,
    after: timedelta,
    kept: bool,
) -> None:
    """Set up again within the restart grace: the same boot (no restart).

    Later than it (15 minutes, or the grace the person set): a new boot.
    """
    options = entry_options(**({CONF_RESTART_GRACE_MINUTES: grace} if grace else {}))
    entry = await setup_entry(hass, make_config_entry(options=options))
    boot = entry.runtime_data.heartbeats.home.boot
    if quiet:
        mark_quiet(hass, entry.entry_id)
    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(after)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert (entry.runtime_data.heartbeats.home.boot == boot) is kept
    assert entry.entry_id not in hass.data[DATA_CARRY]


async def test_enabled_again_days_later_is_a_new_boot(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Disabled, then enabled two days on: a start, never the old boot."""
    entry = await setup_entry(hass, make_config_entry())
    boot = entry.runtime_data.heartbeats.home.boot
    await hass.config_entries.async_set_disabled_by(
        entry.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()
    assert entry.entry_id in hass.data[DATA_CARRY]
    freezer.tick(timedelta(days=2))
    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.heartbeats.home.boot != boot


async def test_a_setup_that_failed_for_days_is_a_new_boot(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A reload whose setup kept failing (WatchFor unreachable) for days."""
    entry = await setup_entry(hass, make_config_entry())
    boot = entry.runtime_data.heartbeats.home.boot
    mock_client.get_me.side_effect = WatchForConnectionError("down")
    assert not await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.entry_id in hass.data[DATA_CARRY]
    freezer.tick(timedelta(days=2))
    mock_client.get_me.side_effect = None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.heartbeats.home.boot != boot
