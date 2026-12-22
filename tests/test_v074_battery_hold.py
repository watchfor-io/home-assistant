"""0.7.4: a low battery behind an away Zigbee coordinator stays low past the week.

0.7.3 known: past the week's cap a battery behind a coordinator that can't
speak for it was no longer held. A low one then dropped out of Low batteries
(the incident closed while nothing could read it) and opened a new incident
when the coordinator came back still low. Now it behaves as an offline device
does (0.7.2 review): a battery that can't report is still low, for as long
as its coordinator is away (never OK after a week, never a new incident when
it's back), also through a reload or a restart a week on. A fine one is held
a week (as long as its level is remembered), then not checked: its level a
week on is no longer known.
"""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.watchfor.watches import HELD_MAX, DeviceHealthEvaluator

from .conftest import NOW, MockClient
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import NOTE, away, online, reports, start, zigbee_entry
from .test_v071_hold_review import door_low, evaluator_of
from .test_v071_restart import at, shown
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

LATER = NOW + timedelta(hours=1)


async def test_a_low_battery_stays_low_for_as_long_as_it_s_away(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """A week and a month on: the same Low batteries problem; back still low: never a new one."""
    online(hass, z2m, "15")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry
    home = manager.home
    assert reports(home_ping)[-1]["batteries_low"]["status"] == "problem"
    episode = home._tracks["batteries_low"].problem_since
    assert episode is not None

    away(hass, z2m)
    await at(hass, freezer, NOW + timedelta(minutes=30))
    count = len(sent(home_ping))
    for later in (HELD_MAX + timedelta(minutes=2), timedelta(days=30)):
        await at(hass, freezer, NOW + later)
        card = shown(hass, entry, "device_health")
        assert card["state"] == "failing", later
        assert card["reason"].startswith("Front door: 15 %")
    away_reports = reports(home_ping, count)
    assert away_reports
    for doc in away_reports:
        low = doc["batteries_low"]
        assert (low["status"], low["summary"]) == ("problem", "Front door: 15 %")
    assert home._tracks["batteries_low"].problem_since == episode
    count = len(sent(home_ping))

    # Back after a month, still low: the same problem, never a new one.
    online(hass, z2m, "15")
    await at(hass, freezer, NOW + timedelta(days=30, minutes=1))
    await at(hass, freezer, NOW + timedelta(days=30, minutes=2))
    back = reports(home_ping, count)
    assert back
    assert all(doc["batteries_low"]["status"] == "problem" for doc in back)
    assert home._tracks["batteries_low"].problem_since == episode
    assert home._tracks["batteries_low"].last is None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_fine_battery_is_not_checked_past_the_week(
    hass: HomeAssistant, z2m: SimpleZ2M, freezer: FrozenDateTimeFactory
) -> None:
    """Fine when it went: held a week, then not checked (its level a week on isn't known)."""
    online(hass, z2m, "80")
    evaluator = await evaluator_of(hass)
    assert evaluator.evaluate(LATER).ok is True
    freezer.move_to(LATER)
    away(hass, z2m)
    within = evaluator.evaluate(LATER + HELD_MAX - timedelta(minutes=1))
    assert within.ok is None
    assert (evaluator.split.batteries, evaluator.split.batteries_held) == (1, True)
    past = evaluator.evaluate(LATER + HELD_MAX + timedelta(minutes=1))
    # Not checked, never OK: nothing left to judge.
    assert (past.ok, past.reason) == (None, NOTE)
    assert (evaluator.split.batteries, evaluator.split.low) == (0, ())
    # Its level forgotten (too old to use); a low one's is kept (below).
    assert z2m.battery not in evaluator.memory.data["batteries"]
    evaluator.stop()


async def test_a_low_binary_battery_stays_low_through_a_restart_a_week_on(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    z2m: SimpleZ2M,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A "battery low" one (no level) and a level, restarted on day 8 while away: both still low."""
    low = door_low(entity_registry, z2m)
    online(hass, z2m, "15")
    hass.states.async_set(low, "on")
    evaluator = await evaluator_of(hass)
    assert evaluator.evaluate(LATER).ok is False
    freezer.move_to(LATER)
    away(hass, z2m)
    hass.states.async_set(low, "unavailable")
    day8 = LATER + HELD_MAX + timedelta(days=1)
    assert evaluator.evaluate(day8).ok is False
    assert evaluator.split.low == ("Front door: 15 %", "Front door: battery low")
    # What is low stays remembered past the week (a restart reads it).
    assert z2m.battery in evaluator.memory.data["batteries"]
    assert low in evaluator.memory.data["binary"]
    evaluator.stop()

    # A restart on day 8: every state written anew, the memory as saved.
    freezer.move_to(day8 + timedelta(minutes=5))
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery, low):
        hass.states.async_set(entity_id, "unavailable")
    again = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    again.memory = evaluator.memory
    await again.async_start(MagicMock())
    for later in (timedelta(hours=1), timedelta(days=20)):
        result = again.evaluate(day8 + later)
        assert result.ok is False
        assert again.split.low == ("Front door: 15 %", "Front door: battery low")
    again.stop()


async def test_a_low_battery_back_and_fine_is_fine(
    hass: HomeAssistant, z2m: SimpleZ2M, freezer: FrozenDateTimeFactory
) -> None:
    """Replaced while away: its new level when the bridge is back, never held."""
    online(hass, z2m, "15")
    evaluator = await evaluator_of(hass)
    assert evaluator.evaluate(LATER).ok is False
    freezer.move_to(LATER)
    away(hass, z2m)
    assert evaluator.evaluate(LATER + timedelta(days=10)).ok is False
    online(hass, z2m, "95")
    assert evaluator.evaluate(LATER + timedelta(days=10, minutes=1)).ok is True
    assert evaluator.split.low == ()
    evaluator.stop()
