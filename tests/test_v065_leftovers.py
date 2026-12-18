"""0.6.5: an integration that can't reach its device never counts nowhere.

Device health owns it while it watches its devices: counted once it ran
within the week, else a gentle "still offline" nudge for the card. When
device health doesn't watch it, System health counts it as before 0.6.5.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.const import (
    CONF_EXCLUDE_CONFIG_ENTRIES,
    CONF_PRESETS,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_ENTRIES,
    CONF_UNAVAILABLE_MINUTES,
    SNOOZE_UNTIL_LOADED,
    SNOOZE_UNTIL_ONLINE,
)
from custom_components.watchfor.home import _plain
from custom_components.watchfor.report import build_report, card_items
from custom_components.watchfor.watches import (
    ENTRY_UNREACHABLE,
    KIND_INTEGRATION,
    DeviceHealthEvaluator,
    SystemHealthEvaluator,
)

from .conftest import MockClient, entry_options, make_config_entry, setup_entry

TITLE = "Garage plug"
REASON = "Could not connect to http://192.168.1.77:80/rpc"


def _failing(
    hass: HomeAssistant, *, domain: str = "shelly", title: str = TITLE
) -> MockConfigEntry:
    entry = MockConfigEntry(domain=domain, title=title)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.SETUP_RETRY, REASON)
    return entry


def _device(
    hass: HomeAssistant, entry: MockConfigEntry, name: str, *, radio: bool = False
) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(entry.domain, name)}, name=name
    )
    er.async_get(hass).async_get_or_create(
        "media_player" if radio else "switch",
        entry.domain,
        f"{name}_e",
        device_id=device.id,
        config_entry=entry,
    )
    return device


def _health(hass: HomeAssistant, **options: Any) -> DeviceHealthEvaluator:
    return DeviceHealthEvaluator(
        hass, "device_health", "x", {CONF_UNAVAILABLE_MINUTES: 5, **options}
    )


def _system_items(evaluator: SystemHealthEvaluator, at: Any) -> list[Any]:
    evaluator.evaluate(at)
    result = evaluator.evaluate(at + timedelta(minutes=20))
    return [i for i in result.items if i.kind == KIND_INTEGRATION]


async def test_system_health_counts_it_unless_device_health_watches_it(
    hass: HomeAssistant,
) -> None:
    """Device health off (or not watching it): System health, as before 0.6.5."""
    entry = _failing(hass)
    _device(hass, entry, "Plug")
    now = dt_util.utcnow()
    system = SystemHealthEvaluator(hass, "system_health", "System", {})
    found = _system_items(system, now)
    assert [(i.entry_id, i.entry_state) for i in found] == [
        (entry.entry_id, ENTRY_UNREACHABLE)
    ]
    # Device health watches it: its own, never System health's.
    system = SystemHealthEvaluator(hass, "system_health", "System", {})
    system.covers_entry = lambda entry_id: entry_id == entry.entry_id
    assert _system_items(system, now) == []
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_leftover_is_a_gentle_nudge_never_a_problem(
    hass: HomeAssistant,
) -> None:
    """No run within the week: not counted, not reported; the card's nudge."""
    entry = _failing(hass)
    plug = _device(hass, entry, "Plug")
    evaluator = _health(hass)
    assert evaluator.covers_entry(entry.entry_id) is True
    assert evaluator.covers_entry("other") is False
    now = dt_util.utcnow()
    last_run = now - timedelta(days=12)
    evaluator.memory.data["loaded"] = {entry.entry_id: last_run.isoformat()}
    evaluator.evaluate(now)
    # Not for the "gone after" time yet: no nudge (a retry is no news).
    assert evaluator.long_offline == []
    result = evaluator.evaluate(now + timedelta(minutes=10))
    assert evaluator.stuck == {}
    assert result.ok is True
    assert [i for i in result.items if i.kind == KIND_INTEGRATION] == []
    assert evaluator.long_offline == [
        {
            "entry_id": entry.entry_id,
            "name": f"{TITLE} (shelly)",
            "domain": "shelly",
            "device_ids": [plug.id],
            "offline_since": last_run.isoformat(),
            "days": 12,
        }
    ]
    # The name and Home Assistant's reason stay here: nothing in the report.
    report = build_report(
        source_name="Home",
        version="0.6.5",
        ok=result.ok,
        summary=result.reason,
        items=result.items,
    )
    plain = repr([_plain(i) for i in result.items])
    cards = repr(card_items(result.items))
    for secret in (TITLE, "192.168", "Garage"):
        assert secret not in report
        assert secret not in plain
        assert secret not in cards
        assert secret not in result.reason
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_the_days_survive_a_restart_and_end_when_it_loads(
    hass: HomeAssistant,
) -> None:
    """Never seen running: offline since first seen failing, kept in memory."""
    entry = _failing(hass)
    _device(hass, entry, "Plug")
    now = dt_util.utcnow()
    first = _health(hass)
    # Starting: every entry is "not loaded" for a moment, no clock yet.
    first._booted_at = now
    first.evaluate(now)
    assert first.memory.data["failing"] == {}
    first._booted_at = None
    first.evaluate(now)
    assert first.memory.data["failing"] == {entry.entry_id: now.isoformat()}
    # A restart three days later: the clock comes back from memory.
    later = now + timedelta(days=3)
    second = _health(hass)
    second.memory.data = dict(first.memory.data)
    second.evaluate(later)
    second.evaluate(later + timedelta(minutes=10))
    [row] = second.long_offline
    assert (row["offline_since"], row["days"]) == (now.isoformat(), 3)
    # It loads again: no nudge, the clock is gone, the run is stamped.
    entry.mock_state(hass, ConfigEntryState.LOADED)
    back = later + timedelta(minutes=20)
    second.evaluate(back)
    assert second.long_offline == []
    assert second.memory.data["failing"] == {}
    assert second.memory.data["loaded"] == {entry.entry_id: back.isoformat()}
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_the_users_decisions_leave_no_nudge(hass: HomeAssistant) -> None:
    """Ignored for good, until it's back, every device muted or not counted."""
    entry = _failing(hass)
    plug = _device(hass, entry, "Plug")
    now = dt_util.utcnow()
    for options in (
        {CONF_EXCLUDE_CONFIG_ENTRIES: [entry.entry_id]},
        {CONF_SNOOZED_ENTRIES: {entry.entry_id: SNOOZE_UNTIL_LOADED}},
        {CONF_SNOOZED_DEVICES: {plug.id: SNOOZE_UNTIL_ONLINE}},
    ):
        evaluator = _health(hass, **options)
        evaluator.evaluate(now)
        evaluator.evaluate(now + timedelta(minutes=10))
        assert evaluator.long_offline == []
    # Not loaded at all (not even retrying): the same nudge.
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    # A radio the TVs-and-speakers switch doesn't count: no nudge for it.
    radio = _failing(hass, domain="frontier_silicon", title="Kitchen radio")
    _device(hass, radio, "Kitchen radio", radio=True)
    evaluator = _health(hass)
    evaluator.evaluate(now)
    evaluator.evaluate(now + timedelta(minutes=10))
    assert [r["entry_id"] for r in evaluator.long_offline] == [entry.entry_id]
    radio.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_longest_offline_first(hass: HomeAssistant) -> None:
    """Sorted by days (most first), then by name."""
    now = dt_util.utcnow()
    older = _failing(hass, title="Attic plug")
    _device(hass, older, "Attic plug")
    newer = _failing(hass, title="Barn plug")
    _device(hass, newer, "Barn plug")
    evaluator = _health(hass)
    evaluator.memory.data["loaded"] = {
        older.entry_id: (now - timedelta(days=30)).isoformat(),
        newer.entry_id: (now - timedelta(days=9)).isoformat(),
    }
    evaluator.evaluate(now)
    evaluator.evaluate(now + timedelta(minutes=10))
    assert [(r["entry_id"], r["days"]) for r in evaluator.long_offline] == [
        (older.entry_id, 30),
        (newer.entry_id, 9),
    ]
    # Without a clock (memory lost under it): last. No device left: no row.
    attic = evaluator.long_offline[0]["device_ids"][0]
    barn = evaluator.long_offline[1]["device_ids"][0]
    evaluator.memory.data["loaded"] = {
        newer.entry_id: (now - timedelta(days=9)).isoformat()
    }
    evaluator.memory.data["failing"] = {}
    rows = evaluator._long_offline(
        {
            older.entry_id: ("shelly", {attic}),
            newer.entry_id: ("shelly", {barn}),
            "empty": ("shelly", set()),
        },
        now,
    )
    assert [(r["entry_id"], r["days"], r["offline_since"]) for r in rows] == [
        (newer.entry_id, 9, (now - timedelta(days=9)).isoformat()),
        (older.entry_id, None, None),
    ]
    older.mock_state(hass, ConfigEntryState.NOT_LOADED)
    newer.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_the_dashboard_gets_the_nudge(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The manager wires both watches; the card's payload carries the rows."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    plug_entry = _failing(hass)
    plug = _device(hass, plug_entry, "Plug")
    await hass.async_block_till_done()
    heartbeats = entry.runtime_data.heartbeats
    health = heartbeats.runners["device_health"].evaluator
    system = heartbeats.runners["system_health"].evaluator
    assert isinstance(health, DeviceHealthEvaluator)
    assert isinstance(system, SystemHealthEvaluator)
    assert system.covers_entry(plug_entry.entry_id) is True
    now = dt_util.utcnow()
    health.memory.data["loaded"] = {
        plug_entry.entry_id: (now - timedelta(days=12)).isoformat()
    }
    health.evaluate(now)
    health.evaluate(now + timedelta(minutes=30))
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    [payload] = (await client.receive_json())["result"]["entries"]
    [row] = payload["long_offline"]
    assert (row["entry_id"], row["device_ids"], row["days"]) == (
        plug_entry.entry_id,
        [plug.id],
        12,
    )
    plug_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_device_health_off_covers_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Without device health, System health keeps it and there's no nudge."""
    options = entry_options()
    options[CONF_PRESETS] = {**options[CONF_PRESETS], "device_health": False}
    entry = await setup_entry(hass, make_config_entry(options=options))
    plug_entry = _failing(hass)
    _device(hass, plug_entry, "Plug")
    heartbeats = entry.runtime_data.heartbeats
    system = heartbeats.runners["system_health"].evaluator
    assert isinstance(system, SystemHealthEvaluator)
    assert system.covers_entry(plug_entry.entry_id) is False
    assert heartbeats.long_offline() == []
    plug_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
