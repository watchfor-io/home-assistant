"""0.7.2 review (round 8) and QA final 3: what a watch turned off leaves behind.

- Review P3: round 7 kept a failing integration's clock when Device health
  was turned off only for a ZHA still down, but asked about every entry as
  if it were ZHA: a Shelly not running kept its old failing time too. Only
  a ZHA entry is kept now.
- QA: the bridge away (the Zigbee watch's incident open), both device
  presets turned off, the bridge back and both turned on again within a
  second. WatchFor must never be sent the old outage as a last problem
  (it replays it as a 0-second incident), neither then nor on another
  off and on.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_PRESETS
from custom_components.watchfor.watches import DeviceHealthEvaluator
from custom_components.watchfor.zigbee import zha_still_down

from .conftest import NOW, MockClient
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at
from .test_v072_qa_reload import reload_with
from .test_v072_round5 import zigbee_said
from .test_v072_zha_hold import zha_sensor
from .test_v072_zigbee_hold import hold_entry, online, sensors
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

ON = {"alive": True, "zigbee": True, "device_health": True}
OFF = {"alive": True, "zigbee": False, "device_health": False}


async def test_device_health_off_keeps_only_a_zha_still_down(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """A Shelly and ZHA both failing, Device health off: only ZHA's failing clock stays."""
    zha = make_entry("zha")
    shelly = make_entry("shelly")
    lamps = {entry: zha_sensor(hass, entry, entry.domain) for entry in (zha, shelly)}
    for lamp in lamps.values():
        hass.states.async_set(lamp, "on")
    health = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    await health.async_start(MagicMock())
    health.evaluate(NOW)
    freezer.move_to(NOW + timedelta(minutes=1))
    for entry, lamp in lamps.items():
        entry.mock_state(hass, ConfigEntryState.SETUP_RETRY)
        hass.states.async_set(lamp, "unavailable")
    for minutes in (1, 30):
        health.evaluate(NOW + timedelta(minutes=minutes))
    assert set(health.memory.data["failing"]) == {zha.entry_id, shelly.entry_id}
    health.forget_down()
    assert set(health.memory.data["failing"]) == {zha.entry_id}
    assert not zha_still_down(hass, f"zha:{shelly.entry_id}")
    health.stop()


async def test_off_and_on_within_a_second_never_replays_the_outage(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """QA's run: off while the incident is open, the bridge back, on within a second.

    Inside the home's save delay: the history it had on disk is still the
    one from before it was off.
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    entry = hold_entry(mock_client, leak, fridge, ON)
    await start(hass, freezer, entry)
    freezer.move_to(NOW + timedelta(minutes=2))
    hass.states.async_set(BRIDGE_ENTITY, "unavailable")
    for minutes in range(3, 10):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    assert zigbee_said(home_ping)[-1]["status"] == "problem"
    off_at = NOW + timedelta(minutes=10)
    for turn in range(2):
        freezer.move_to(off_at)
        await reload_with(hass, entry, **{CONF_PRESETS: OFF})
        freezer.move_to(off_at + timedelta(seconds=21))
        hass.states.async_set(BRIDGE_ENTITY, "on")
        count = len(sent(home_ping))
        freezer.move_to(off_at + timedelta(seconds=21, milliseconds=500))
        await reload_with(hass, entry, **{CONF_PRESETS: ON})
        for seconds in (25, 30, 60, 90):
            await at(hass, freezer, off_at + timedelta(seconds=seconds))
        said = zigbee_said(home_ping, count)
        assert said, turn
        assert said[0]["status"] == "ok", (turn, said[0])
        assert all(not c.get("last_problem") for c in said), (turn, said)
        track = entry.runtime_data.heartbeats.home._tracks.get("zigbee")
        assert track is None or (track.problem_since is None and track.last is None)
        # Another off and on a few minutes later, the bridge up all along.
        off_at += timedelta(minutes=5)
    await hass.config_entries.async_unload(entry.entry_id)
