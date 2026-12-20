"""0.7.2 review (round 6): a watch turned off or on keeps the truth, never an old record.

- P2: the Zigbee watch turned off while ZHA is still down (down since before
  the last restart) kept erasing the shared record of it: Device health,
  turned on in the same save, said "Nothing to check" for hours, and the
  Zigbee watch turned on again waited for ZHA "to start" with no end. That
  record now stays while ZHA is down; it goes once ZHA runs or is removed.
- P3: a watch turned off left its history on disk (the home saved without it
  only when something else changed). Turned on again, its old problem time
  came back ("since 12:04" at once, no grace), or an outage that never
  happened showed as its last problem. A watch turned on starts without it,
  and the history of one turned off is saved away at once.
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
from custom_components.watchfor.watches import memory_key
from custom_components.watchfor.zigbee import ZHA_DOWN

from .conftest import NOW, MockClient, entry_options, make_config_entry, setup_entry
from .test_home import home_entry_data, home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at, shown
from .test_v072_qa_reload import reload_with
from .test_v072_restart_alone import restored
from .test_v072_round5 import zigbee_said
from .test_v072_zha_hold import zha_sensor
from .test_v072_zigbee_hold import hold_entry, online, sensors
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

ZHA_LINE = "ZHA offline (since 12:00), devices unreachable: 1"
ZHA_WATCH = "ZHA isn't running — is the Zigbee radio plugged in? (since 12:00)"


async def zha_away_since_before_a_restart(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> tuple[MockConfigEntry, str]:
    """ZHA away since 12:00 (the Zigbee watch kept it), Home Assistant restarted at 12:40."""
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    key = f"zha:{zha.entry_id}"
    entry = make_config_entry(
        data=home_entry_data(),
        options=entry_options(
            **{
                CONF_PRESETS: {"alive": True, "zigbee": True, "device_health": False},
                CONF_WATCHES: [],
            }
        ),
    )
    memory = memory_key(entry.entry_id, "zigbee")
    hass_storage[memory] = {
        "version": 1,
        "minor_version": 1,
        "key": memory,
        "data": {"down_since": {key: NOW.isoformat()}},
    }
    boot = NOW + timedelta(minutes=40)
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(boot)
    restored(hass, lamp)
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.set_state(CoreState.starting)
    await setup_entry(hass, entry)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    for minutes in range(1, 25):
        await at(hass, freezer, boot + timedelta(minutes=minutes))
    row = shown(hass, entry, "zigbee")
    assert (row["state"], row["reason"]) == ("failing", ZHA_WATCH)
    return entry, key


async def test_zigbee_watch_swapped_for_device_health_keeps_zha_down(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """One save: the Zigbee watch off, Device health on. It says ZHA's line, never "Nothing to check"."""
    entry, key = await zha_away_since_before_a_restart(
        hass, hass_storage, freezer, make_entry
    )
    boot = NOW + timedelta(minutes=40)
    await reload_with(
        hass,
        entry,
        **{CONF_PRESETS: {"alive": True, "zigbee": False, "device_health": True}},
    )
    assert set(hass.data[ZHA_DOWN]) == {key}
    for minutes in (26, 30, 45, 90, 300):
        await at(hass, freezer, boot + timedelta(minutes=minutes))
        row = shown(hass, entry, "device_health")
        assert row["state"] == "failing", (minutes, row)
        assert row["reason"].startswith(ZHA_LINE), (minutes, row["reason"])
    await hass.config_entries.async_unload(entry.entry_id)


async def test_zigbee_watch_off_and_on_keeps_zha_down(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """The Zigbee watch off, then on (Device health off): ZHA's outage again, never "waiting to start"."""
    entry, key = await zha_away_since_before_a_restart(
        hass, hass_storage, freezer, make_entry
    )
    boot = NOW + timedelta(minutes=40)
    await reload_with(
        hass,
        entry,
        **{CONF_PRESETS: {"alive": True, "zigbee": False, "device_health": False}},
    )
    assert set(hass.data[ZHA_DOWN]) == {key}
    await at(hass, freezer, boot + timedelta(minutes=26))
    await reload_with(
        hass,
        entry,
        **{CONF_PRESETS: {"alive": True, "zigbee": True, "device_health": False}},
    )
    for minutes in (27, 30, 45, 90, 300):
        await at(hass, freezer, boot + timedelta(minutes=minutes))
        row = shown(hass, entry, "zigbee")
        assert (row["state"], row["reason"]) == ("failing", ZHA_WATCH), minutes
    await hass.config_entries.async_unload(entry.entry_id)


async def test_zha_back_lets_the_shared_record_go_when_turned_off(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA running again (or removed) when the Zigbee watch is turned off: its record goes."""
    entry, key = await zha_away_since_before_a_restart(
        hass, hass_storage, freezer, make_entry
    )
    zha = hass.config_entries.async_get_entry(key.split(":", 1)[1])
    assert zha is not None
    zha.mock_state(hass, ConfigEntryState.LOADED)
    await reload_with(hass, entry, **{CONF_PRESETS: {"alive": True, "zigbee": False}})
    assert key not in hass.data.get(ZHA_DOWN, {})
    await hass.config_entries.async_unload(entry.entry_id)


def stored_tracks(hass_storage: dict[str, Any], entry: MockConfigEntry) -> set[str]:
    """The checks whose history the home has saved."""
    raw = hass_storage.get(f"watchfor.home_{entry.entry_id}") or {}
    return set((raw.get("data") or {}).get("tracks") or {})


@pytest.mark.parametrize("back", [False, True])
async def test_turned_on_again_never_brings_back_its_old_history(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
    back: bool,
) -> None:
    """The bridge away at 12:02 (a problem), the watch off, on again at 13:00.

    Away again at 13:00: a grace from then, never "(since 12:04)" at once.
    Up: OK with no last problem (never a 56-minute outage that didn't happen).
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    entry = hold_entry(mock_client, leak, fridge, {"alive": True, "zigbee": True})
    await start(hass, freezer, entry)
    freezer.move_to(NOW + timedelta(minutes=2))
    hass.states.async_set(BRIDGE_ENTITY, "unavailable")
    for minutes in range(3, 10):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    assert zigbee_said(home_ping)[-1]["status"] == "problem"
    await reload_with(hass, entry, **{CONF_PRESETS: {"alive": True, "zigbee": False}})
    for minutes in range(10, 14):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    # Saved away at once, nothing else having changed.
    assert "zigbee" not in stored_tracks(hass_storage, entry)
    freezer.move_to(NOW + timedelta(minutes=20))
    hass.states.async_set(BRIDGE_ENTITY, "on")
    for minutes in range(21, 60, 5):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    if not back:
        freezer.move_to(NOW + timedelta(minutes=60))
        hass.states.async_set(BRIDGE_ENTITY, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=60, seconds=5))
    count = len(sent(home_ping))
    await reload_with(hass, entry, **{CONF_PRESETS: {"alive": True, "zigbee": True}})
    for seconds in (20, 40, 60, 90, 150):
        await at(hass, freezer, NOW + timedelta(minutes=60, seconds=seconds))
    said = zigbee_said(home_ping, count)
    assert said
    assert said[0]["status"] == "ok", said[0]
    assert all(not c.get("last_problem") for c in said), said
    if not back:
        assert said[-1]["status"] == "problem"
        assert all("12:0" not in (c.get("summary") or "") for c in said), said
        assert "(since 13:00)" in said[-1]["summary"]
    else:
        assert {c["status"] for c in said} == {"ok"}
    await hass.config_entries.async_unload(entry.entry_id)
