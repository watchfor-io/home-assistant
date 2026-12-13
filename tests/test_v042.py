"""0.4.2: the online monitor is fitted once per plan minimum, and to the silence."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant

from custom_components.watchfor.api import WatchForError

from .conftest import (
    HEARTBEATS,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    make_plan,
    setup_entry,
)

REFUSED = "Check interval must be at least 3 min for heartbeat monitors on your plan. Got 1 min."


def _alive(**ref: str) -> dict[str, dict[str, str]]:
    heartbeats = {k: dict(v) for k, v in HEARTBEATS.items()}
    heartbeats["alive"] = {**heartbeats["alive"], **ref}
    return heartbeats


def _writes(mock_client: MockClient) -> list[tuple[int, int]]:
    return [
        (c.args[1]["config"]["periodSeconds"], c.args[1]["config"]["graceSeconds"])
        for c in mock_client.update_monitor.await_args_list
        if c.args[0] == "hb_alive"
    ]


async def test_overruled_period_stays_across_reloads(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """WatchFor insisted on 3 min while the plan says 1: no write, now or after a reload."""
    mock_client.get_plan.return_value = make_plan(min_interval_seconds=60)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(
                heartbeats=_alive(period="180", grace="120", plan_min="60")
            ),
            options=entry_options(),
        ),
    )
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _writes(mock_client) == []


async def test_a_new_plan_minimum_refits_without_data_changes(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: Any,
) -> None:
    """The plan read again with a new minimum: one write, though no monitor changed."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    await hass.async_block_till_done()
    assert _writes(mock_client) == []
    coordinator = entry.runtime_data.coordinator
    mock_client.get_plan.return_value = make_plan(min_interval_seconds=180)
    freezer.tick(timedelta(hours=1, minutes=1))
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _writes(mock_client) == [(180, 120)]
    alive = entry.data["heartbeats"]["alive"]
    assert (alive["period"], alive["grace"], alive["plan_min"]) == ("180", "120", "180")
    # Read again, the same: nothing more.
    freezer.tick(timedelta(hours=1, minutes=1))
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert len(_writes(mock_client)) == 1


async def test_set_before_042_gets_one_write(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A 0.4.1 entry (period only): its grace is written once, the period kept."""
    heartbeats = _alive(period="180")
    for key in ("grace", "plan_min"):
        heartbeats["alive"].pop(key)
    mock_client.get_plan.return_value = make_plan(min_interval_seconds=180)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=heartbeats), options=entry_options()
        ),
    )
    await hass.async_block_till_done()
    assert _writes(mock_client) == [(180, 120)]
    assert entry.data["heartbeats"]["alive"]["plan_min"] == "180"
    entry.runtime_data.heartbeats._plan_changed()
    await hass.async_block_till_done()
    assert len(_writes(mock_client)) == 1


async def test_silence_change_updates_the_grace(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Silence 5 → 10 min: one write, grace 9 min, the period kept."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    await hass.async_block_till_done()
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "silence_minutes": 10}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _writes(mock_client) == [(60, 540)]
    assert entry.data["heartbeats"]["alive"]["grace"] == "540"

    # Without the plan (no access) the grace still follows the silence.
    mock_client.update_monitor.reset_mock()
    entry.runtime_data.coordinator.plan = None
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "silence_minutes": 3}
    )
    entry.runtime_data.heartbeats._plan_changed()
    await hass.async_block_till_done()
    assert _writes(mock_client) == [(60, 120)]


async def test_a_refused_grace_write_waits(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A failed write waits an hour before the next try (no write per poll)."""
    mock_client.update_monitor.side_effect = WatchForError("down", status=503)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=_alive(grace="999")), options=entry_options()
        ),
    )
    await hass.async_block_till_done()
    assert _writes(mock_client) == [(60, 240)]  # tried once at start
    entry.runtime_data.heartbeats._plan_changed()
    await hass.async_block_till_done()
    assert mock_client.update_monitor.await_count == 1
    assert entry.data["heartbeats"]["alive"]["grace"] == "999"


async def test_set_before_042_with_another_period_is_refitted(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A 0.4.1 entry at 60 s on a plan that now needs 3 min: the period moves."""
    heartbeats = _alive(period="60")
    for key in ("grace", "plan_min"):
        heartbeats["alive"].pop(key)
    mock_client.get_plan.return_value = make_plan(min_interval_seconds=180)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=heartbeats), options=entry_options()
        ),
    )
    await hass.async_block_till_done()
    assert _writes(mock_client) == [(180, 120)]
    assert entry.data["heartbeats"]["alive"]["plan_min"] == "180"
