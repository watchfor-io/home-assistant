"""0.7.2 review (round 7): a ZHA still down outlives a watch turned off and a restart.

- P2: a watch turned off forgot that ZHA was down, and so did one turned on
  again. After a restart nothing else remembers that ZHA ran, so with ZHA
  down the whole time the Zigbee watch turned on again said "Waiting for the
  Zigbee coordinator to start" with no end, and Device health "Nothing to
  check". A ZHA still down now stays in what they keep (since when it is
  down, and Device health's failing clock of it); one that came back, a
  Zigbee2MQTT bridge or anything else still goes.
- Device health turned on starts its battery checks without their old
  history too, not only "devices offline".
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_PRESETS, CONF_WATCHES
from custom_components.watchfor.watches import DATA_WATCHES_RAN, memory_key
from custom_components.watchfor.zigbee import ZHA_DOWN

from .conftest import NOW, MockClient, entry_options, make_config_entry, setup_entry
from .test_home import home_entry_data, home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import online, reports, start, zigbee_entry
from .test_v071_restart import at, shown
from .test_v072_qa_reload import reload_with
from .test_v072_restart_alone import new_process, restored
from .test_v072_zha_hold import zha_sensor
from .test_zigbee import SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

BOOT = NOW + timedelta(minutes=40)
SAID = {
    "zigbee": "ZHA isn't running — is the Zigbee radio plugged in? (since 12:00)",
    "device_health": "ZHA offline (since 12:00), devices unreachable: 1",
}


def presets(watch: str, on: bool) -> dict[str, Any]:
    """Only this watch on or off (with the home's own check)."""
    other = "device_health" if watch == "zigbee" else "zigbee"
    return {CONF_PRESETS: {"alive": True, watch: on, other: False}}


async def zha_away(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    watch: str,
) -> tuple[MockConfigEntry, MockConfigEntry, str]:
    """ZHA away since 12:00 (the watch kept it), Home Assistant restarted at 12:40."""
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    key = f"zha:{zha.entry_id}"
    entry = make_config_entry(
        data=home_entry_data(),
        options=entry_options(**presets(watch, True), **{CONF_WATCHES: []}),
    )
    memory = memory_key(entry.entry_id, watch)
    down = {key: NOW.isoformat()}
    hass_storage[memory] = {
        "version": 1,
        "minor_version": 1,
        "key": memory,
        "data": {"down_since": down}
        | ({"zha_down": down} if watch == "device_health" else {}),
    }
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(BOOT)
    restored(hass, lamp)
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    await boot(hass, entry, setup=lambda: setup_entry(hass, entry))
    for minutes in range(1, 25):
        await at(hass, freezer, BOOT + timedelta(minutes=minutes))
    row = shown(hass, entry, watch)
    assert (row["state"], row["reason"]) == ("failing", SAID[watch])
    return entry, zha, key


async def boot(
    hass: HomeAssistant, entry: MockConfigEntry, setup: Callable[[], Any]
) -> None:
    """Home Assistant starts with the entry set up."""
    hass.set_state(CoreState.starting)
    await setup()
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)


async def restart(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Home Assistant restarted: only what was saved stays."""
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    new_process(hass)
    hass.data.pop(DATA_WATCHES_RAN, None)

    async def setup() -> None:
        assert await hass.config_entries.async_setup(entry.entry_id)

    await boot(hass, entry, setup)


async def off_restart_on(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
    watch: str,
    meanwhile: Callable[[], None] = lambda: None,
) -> None:
    """The watch off at +25 min, Home Assistant restarted at +26, the watch on at +27."""
    await reload_with(hass, entry, **presets(watch, False))
    meanwhile()
    await at(hass, freezer, BOOT + timedelta(minutes=26))
    await restart(hass, entry)
    assert hass.data.get(ZHA_DOWN, {}) == {}
    await at(hass, freezer, BOOT + timedelta(minutes=27))
    await reload_with(hass, entry, **presets(watch, True))


@pytest.mark.parametrize("watch", ["zigbee", "device_health"])
async def test_zha_down_all_along_is_said_again_after_a_restart(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    watch: str,
) -> None:
    """Off, a restart, on, ZHA down the whole time: its outage since 12:00 at once.

    Never "Waiting for the Zigbee coordinator to start" with no end, never
    "Nothing to check" while ZHA retries in the restart's hold.
    """
    entry, _, key = await zha_away(hass, hass_storage, freezer, make_entry, watch)
    await off_restart_on(hass, freezer, entry, watch)
    assert set(hass.data[ZHA_DOWN]) == {key}
    for minutes in (28, 30, 45, 90, 300):
        await at(hass, freezer, BOOT + timedelta(minutes=minutes))
        row = shown(hass, entry, watch)
        assert (row["state"], row["reason"]) == ("failing", SAID[watch]), minutes
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("watch", ["zigbee", "device_health"])
async def test_zha_back_while_off_is_forgotten(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    watch: str,
) -> None:
    """ZHA running again while the watch was off: fine once on, never "(since 12:00)"."""
    entry, zha, key = await zha_away(hass, hass_storage, freezer, make_entry, watch)

    def back() -> None:
        zha.mock_state(hass, ConfigEntryState.LOADED)
        for state in hass.states.async_all("sensor"):
            if state.attributes.get("restored"):
                hass.states.async_remove(state.entity_id)
                hass.states.async_set(state.entity_id, "21")

    await off_restart_on(hass, freezer, entry, watch, back)
    assert key not in hass.data.get(ZHA_DOWN, {})
    for minutes in (28, 30, 45):
        await at(hass, freezer, BOOT + timedelta(minutes=minutes))
        row = shown(hass, entry, watch)
        assert row["state"] == "ok", (minutes, row)
        assert "12:00" not in row["reason"], (minutes, row)
    memory = entry.runtime_data.heartbeats.runners[watch].evaluator.memory.data
    assert not memory.get("down_since")
    assert not memory.get("zha_down")
    assert not memory.get("failing")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_device_health_on_again_starts_its_batteries_afresh(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """A low battery, Device health off, the battery replaced, on again: no last problem."""
    online(hass, z2m, "15")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry
    assert reports(home_ping)[-1]["batteries_low"]["status"] == "problem"
    on = {"alive": True, "device_health": True, "zigbee": True}
    await reload_with(hass, entry, **{CONF_PRESETS: on | {"device_health": False}})
    hass.states.async_set(z2m.battery, "100")
    count = len(sent(home_ping))
    await reload_with(hass, entry, **{CONF_PRESETS: on})
    for minutes in (2, 5):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    docs = reports(home_ping, count)
    assert docs
    for doc in docs:
        for key in ("batteries_low", "batteries_critical"):
            assert doc[key]["status"] == "ok", (key, doc[key])
            assert not doc[key].get("last_problem"), (key, doc[key])
    tracks = entry.runtime_data.heartbeats.home._tracks
    for key in ("batteries_low", "batteries_critical"):
        assert tracks[key].problem_since is None, key
        assert tracks[key].last is None, (key, tracks[key].last)
    await hass.config_entries.async_unload(entry.entry_id)
