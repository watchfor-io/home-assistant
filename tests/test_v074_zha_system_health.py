"""0.7.4: one lost ZHA radio, one incident.

0.7.3 known: with ZHA's radio away (ZHA retrying to start), System health's
"Integrations not loading" named ZHA while the Zigbee coordinator watch
reported the same ZHA down: two incidents for one radio. Now System health
leaves ZHA out while the Zigbee coordinator watch is on and reports it down
(as 0.7.4 does for the Matter and Z-Wave JS apps while Device health reports
their outage). Otherwise as before: with that watch off, or a ZHA it
doesn't report (left out of it, never run since the start), System health
names ZHA; its clock goes on meanwhile, so with the watch turned off it
counts from when ZHA went, never a fresh wait. A round judges System health
last, so it reads the Zigbee watch's verdict of the same round (also the
first round after a reload).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import (
    CONF_COORDINATORS_EXCLUDED,
    CONF_PRESETS,
    CONF_WATCHES,
)
from custom_components.watchfor.quiet import async_quiet_reload
from custom_components.watchfor.watches import SystemHealthEvaluator, ZigbeeEvaluator

from .conftest import NOW, MockClient, entry_options, make_config_entry
from .test_home import home_entry_data, home_ping  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at
from .test_v072_zha_hold import zha_sensor
from .test_zigbee import frozen, make_entry

__all__ = ["frozen", "make_entry"]

ZHA_NAMED = "Integrations not loading: zha"


def system_entry(**options: Any) -> MockConfigEntry:
    """A registered home with System health and the Zigbee coordinator watch."""
    return make_config_entry(
        data=home_entry_data(),
        options=entry_options(
            **{
                CONF_PRESETS: {"alive": True, "system_health": True, "zigbee": True},
                CONF_WATCHES: [],
                **options,
            }
        ),
    )


def watch(entry: MockConfigEntry, key: str) -> Any:
    """A running watch's evaluator and its last verdict."""
    runner = entry.runtime_data.heartbeats.runners[key]
    return runner.evaluator, runner.result


async def radio_lost(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    entry: MockConfigEntry,
) -> tuple[MockConfigEntry, MockConfigEntry]:
    """ZHA running at setup, its radio lost a minute later; 20 min on (past both waits)."""
    zha = make_entry("zha")
    hass.states.async_set(zha_sensor(hass, zha, "Hall lamp"), "on")
    manager = await start(hass, freezer, entry)
    freezer.move_to(NOW + timedelta(minutes=2))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    for minutes in (3, 6, 23):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    return manager.entry, zha


async def test_system_health_leaves_out_a_zha_the_zigbee_watch_reports(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """The Zigbee watch says "ZHA offline"; System health doesn't say "zha (retrying)" too."""
    entry, zha = await radio_lost(hass, freezer, make_entry, system_entry())
    zigbee, said = watch(entry, "zigbee")
    assert isinstance(zigbee, ZigbeeEvaluator)
    assert said.ok is False
    assert said.reason.startswith("ZHA")
    assert zigbee.zha_down == {zha.entry_id}
    system, verdict = watch(entry, "system_health")
    assert isinstance(system, SystemHealthEvaluator)
    assert verdict.ok is True
    assert ZHA_NAMED not in (verdict.reason or "")
    assert not [i for i in verdict.items if i.integration == "zha"]
    # Its clock goes on meanwhile (from when it went).
    assert system.failing_since == {zha.entry_id: NOW + timedelta(minutes=3)}

    # Back: neither says anything.
    zha.mock_state(hass, ConfigEntryState.LOADED)
    await at(hass, freezer, NOW + timedelta(minutes=24))
    assert watch(entry, "zigbee")[1].ok is True
    assert zigbee.zha_down == set()
    assert watch(entry, "system_health")[1].ok is True
    assert system.failing_since == {}
    await hass.config_entries.async_unload(entry.entry_id)


async def test_without_the_zigbee_watch_system_health_names_zha(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """As before: no Zigbee coordinator watch, System health is the one to say it."""
    entry = make_config_entry(
        data=home_entry_data(),
        options=entry_options(
            **{
                CONF_PRESETS: {"alive": True, "system_health": True},
                CONF_WATCHES: [],
            }
        ),
    )
    entry, _ = await radio_lost(hass, freezer, make_entry, entry)
    assert "zigbee" not in entry.runtime_data.heartbeats.runners
    verdict = watch(entry, "system_health")[1]
    assert verdict.ok is False
    assert verdict.reason.startswith(ZHA_NAMED)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_zha_the_zigbee_watch_leaves_out_is_named(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Left out of the Zigbee watch: it reports nothing about it, so System health does."""
    zha = make_entry("zha")
    hass.states.async_set(zha_sensor(hass, zha, "Hall lamp"), "on")
    entry = system_entry(**{CONF_COORDINATORS_EXCLUDED: [f"zha:{zha.entry_id}"]})
    manager = await start(hass, freezer, entry)
    freezer.move_to(NOW + timedelta(minutes=2))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    for minutes in (3, 6, 23):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    zigbee = watch(manager.entry, "zigbee")[0]
    assert zigbee.zha_down == set()
    verdict = watch(manager.entry, "system_health")[1]
    assert (verdict.ok, verdict.reason.startswith(ZHA_NAMED)) == (False, True)
    await hass.config_entries.async_unload(manager.entry.entry_id)


async def test_the_first_round_after_a_reload_reads_the_zigbee_watch(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """A quiet reload keeps System health's clock: still never ZHA named, not even for a round."""
    entry, zha = await radio_lost(hass, freezer, make_entry, system_entry())
    async_quiet_reload(hass, entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    system, verdict = watch(entry, "system_health")
    assert system.failing_since == {zha.entry_id: NOW + timedelta(minutes=3)}
    assert verdict is not None
    assert (verdict.ok, ZHA_NAMED in (verdict.reason or "")) == (True, False)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_the_zigbee_watch_turned_off_system_health_names_zha_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """System health on its own word again: from when ZHA went, never a fresh 15 minutes."""
    entry, _ = await radio_lost(hass, freezer, make_entry, system_entry())
    system = watch(entry, "system_health")[0]
    system.zha_reported = lambda _entry_id: False
    result = system.evaluate(NOW + timedelta(minutes=24))
    assert (result.ok, result.reason.startswith(ZHA_NAMED)) == (False, True)
    await hass.config_entries.async_unload(entry.entry_id)
