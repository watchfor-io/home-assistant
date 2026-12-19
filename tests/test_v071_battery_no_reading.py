"""0.7.1 QA: a battery whose level isn't a number ("nan", "inf").

- The Batteries view says "No reading" (its own status), never "Offline":
  the device is there, it just sends no level. The last known level stays.
- Device health never counts it as fine and never breaks on it: a "nan"
  level raised ValueError in the whole evaluation (and, once remembered,
  after every later reading too). It is no reading, like unavailable: its
  last known level for a while, else left out.
"""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MockClient, entry_options, make_config_entry, setup_entry
from .test_v071_batteries import _battery, _rows


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "NaN"])
async def test_the_batteries_view_says_no_reading(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    raw: str,
) -> None:
    """Its own status, the last known level kept; unavailable stays offline."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    _, door = _battery(hass, zha, "door", "Front door sensor")
    _, leak = _battery(hass, zha, "leak", "Leak sensor")
    _, gone = _battery(hass, zha, "gone", "Garden sensor")
    hass.states.async_set(door, "37")
    hass.states.async_set(leak, raw)
    hass.states.async_set(gone, "unavailable")
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    rows = {r["entity_id"]: r for r in _rows(entry)}
    assert (rows[leak]["status"], rows[leak]["level"]) == ("no_reading", None)
    assert rows[gone]["status"] == "offline"
    # With a level remembered: that level, still "no reading".
    evaluator = entry.runtime_data.heartbeats.runners["device_health"].evaluator
    evaluator.memory.data.setdefault("batteries", {})[door] = [
        37,
        dt_util.utcnow().isoformat(),
    ]
    hass.states.async_set(door, raw)
    rows = {r["entity_id"]: r for r in _rows(entry)}
    assert (rows[door]["status"], rows[door]["level"]) == ("no_reading", 37)


async def test_device_health_never_breaks_on_it(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """No reading: never fine, never a crash, never remembered."""
    zha = MockConfigEntry(domain="fake_zigbee")
    zha.add_to_hass(hass)
    zha.mock_state(hass, ConfigEntryState.LOADED)
    _, door = _battery(hass, zha, "door", "Front door sensor")
    _, leak = _battery(hass, zha, "leak", "Leak sensor")
    hass.states.async_set(door, "12")
    hass.states.async_set(leak, "80")
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    evaluator = entry.runtime_data.heartbeats.runners["device_health"].evaluator
    later = dt_util.utcnow() + timedelta(minutes=30)
    result = evaluator.evaluate(later)
    assert result.ok is False
    assert "Front door sensor: 12 %" in result.reason
    # "nan" now: its last known level (12 %, low), as for a sleepy sensor.
    for raw in ("nan", "inf", "-inf"):
        hass.states.async_set(door, raw)
        result = evaluator.evaluate(later)
        assert "Front door sensor: 12 %" in result.reason, raw
    levels = evaluator.memory.data["batteries"]
    assert levels[door][0] == 12
    # Never a level remembered: none left (or too old) → left out, not fine.
    del levels[door]
    result = evaluator.evaluate(later)
    assert result.ok is True
    assert door not in levels
    # Counted: the leak sensor only (never "2 batteries fine").
    assert evaluator.split.batteries == 1
    # A real level again: judged as before.
    hass.states.async_set(door, "64")
    evaluator.evaluate(later)
    assert levels[door][0] == 64
    zha.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_change_to_no_reading_is_a_change(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """50 % → "nan": no grade any more (re-judged); "nan" → "inf": nothing new."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    _, door = _battery(hass, zha, "door", "Front door sensor")
    hass.states.async_set(door, "50")
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    evaluator = entry.runtime_data.heartbeats.runners["device_health"].evaluator
    assert evaluator._battery_grade(door, State(door, "50")) == "ok"
    assert evaluator._battery_grade(door, State(door, "nan")) is None
    assert evaluator._battery_grade(door, State(door, "inf")) is None
    assert evaluator._battery_grade(door, State(door, "unavailable")) is None
    changed = MagicMock()
    evaluator._changed = changed
    hass.states.async_set(door, "nan")
    await hass.async_block_till_done()
    assert changed.call_count == 1
    hass.states.async_set(door, "inf")
    await hass.async_block_till_done()
    assert changed.call_count == 1


async def test_a_non_finite_level_never_survives_a_restart(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Stored "NaN" / null / "inf" levels are dropped when read back."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    evaluator = entry.runtime_data.heartbeats.runners["device_health"].evaluator
    at = dt_util.utcnow().isoformat()
    cleaned = evaluator._clean_memory(
        {
            "batteries": {
                "sensor.a": [float("nan"), at],
                "sensor.b": [float("inf"), at],
                "sensor.c": [None, at],
                "sensor.d": [41, at],
            }
        }
    )
    assert cleaned["batteries"] == {"sensor.d": [41.0, at]}
