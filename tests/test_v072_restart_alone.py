"""0.7.2 review (round 4): Device health alone, through a restart.

With no Zigbee watch, Device health is the only one to report a ZHA that is
down. After a restart ZHA hadn't run yet and only the Zigbee watch's record
of the outage counted it: Device health said "Nothing to check" for its
whole wait, then "isn't running … Moved them to another integration?" (the
wrong advice for an unplugged radio). Since 0.6.5 a failing integration's
clock started again at every start too: once the start's hold ended it read
OK for a round and then failing again, and WatchFor closed and reopened its
incident. Now Device health keeps both (the ZHA it reported down and since
when an integration fails) across the restart; and while a coordinator only
it reports counts down, it says so ("Checking ZHA — offline, waiting …"),
also when everything it checks is behind it.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_PRESETS, CONF_WATCHES
from custom_components.watchfor.home import _Track
from custom_components.watchfor.home_report import STATUS_PROBLEM
from custom_components.watchfor.watches import (
    DeviceHealthEvaluator,
    WatchResult,
    memory_key,
)
from custom_components.watchfor.zigbee import (
    ZHA_DOWN,
    ZHA_RAN,
    async_find_coordinators,
    coordinator_status,
)

from .conftest import (
    NOW,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import home_entry_data, home_ping, sent  # noqa: F401
from .test_v071_restart import at, shown
from .test_v072_zha_hold import zha_sensor
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

MOVED = "Moved them to another integration?"


async def device_health(
    hass: HomeAssistant, before: DeviceHealthEvaluator | None = None, **options: Any
) -> DeviceHealthEvaluator:
    """Device health, started (with what it kept before a restart)."""
    health = DeviceHealthEvaluator(hass, "device_health", "Device health", options)
    if before is not None:
        health.memory = before.memory
    await health.async_start(MagicMock())
    return health


def new_process(hass: HomeAssistant) -> None:
    """A restart: what this process noted of ZHA is gone (only what was saved stays)."""
    hass.data.pop(ZHA_RAN, None)
    hass.data.pop(ZHA_DOWN, None)


def restored(hass: HomeAssistant, entity_id: str) -> None:
    """As Home Assistant restores an entity whose integration hasn't set it up."""
    hass.states.async_remove(entity_id)
    hass.states.async_set(entity_id, "unavailable", {"restored": True})


async def break_it(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    broken: MockConfigEntry,
    entity_id: str,
) -> DeviceHealthEvaluator:
    """All fine at 12:00; at 12:01 the integration stops (its device unavailable)."""
    health = await device_health(hass)
    for coordinator in async_find_coordinators(hass):
        coordinator_status(hass, coordinator)
    health.evaluate(NOW)
    freezer.move_to(NOW + timedelta(minutes=1))
    broken.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(entity_id, "unavailable")
    return health


def counting(result: WatchResult, until: datetime) -> None:
    """Counting down to ZHA's line: says so (a grace), never "Nothing to check"."""
    assert result.ok is not False
    assert result.grace is not None
    assert (result.grace.name, result.grace.what) == ("ZHA", "offline")
    assert result.grace.until == until
    assert "Nothing to check" not in result.reason


async def test_zha_only_device_health_alone_counts_down(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """All it checks behind ZHA: "Checking ZHA — offline, waiting …", never a quiet "Not checked"."""
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    hass.states.async_set(lamp, "on")
    health = await break_it(hass, freezer, zha, lamp)
    for minutes in (2, 5, 14):
        result = health.evaluate(NOW + timedelta(minutes=minutes))
        assert result.ok is None
        counting(result, NOW + timedelta(minutes=15))
    result = health.evaluate(NOW + timedelta(minutes=16))
    assert result.ok is False
    assert result.grace is None
    assert result.reason.startswith("ZHA offline (since 12:00), devices unreachable: 1")
    health.stop()


async def test_zha_away_through_a_restart_mid_grace(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Restarted while counting down: still counting to the same minute, then ZHA's line."""
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    hass.states.async_set(lamp, "on")
    health = await break_it(hass, freezer, zha, lamp)
    counting(health.evaluate(NOW + timedelta(minutes=5)), NOW + timedelta(minutes=15))
    health.stop()
    assert health.memory.data["zha_down"]
    new_process(hass)
    freezer.move_to(NOW + timedelta(minutes=6))
    restored(hass, lamp)
    again = await device_health(hass, health)
    for minutes in (7, 12):
        counting(
            again.evaluate(NOW + timedelta(minutes=minutes)),
            NOW + timedelta(minutes=15),
        )
    for minutes in (16, 30, 600):
        result = again.evaluate(NOW + timedelta(minutes=minutes))
        assert result.ok is False
        assert result.reason.startswith(
            "ZHA offline (since 12:00), devices unreachable: 1"
        )
        assert MOVED not in result.reason
    again.stop()


async def test_zha_back_is_forgotten(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA back: Device health keeps no record of it (none for the next start)."""
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    hass.states.async_set(lamp, "on")
    health = await break_it(hass, freezer, zha, lamp)
    health.evaluate(NOW + timedelta(minutes=5))
    assert health.memory.data["zha_down"]
    freezer.move_to(NOW + timedelta(minutes=6))
    zha.mock_state(hass, ConfigEntryState.LOADED)
    hass.states.async_set(lamp, "on")
    assert health.evaluate(NOW + timedelta(minutes=6)).ok is True
    assert health.memory.data["zha_down"] == {}
    assert hass.data[ZHA_DOWN] == {}
    health.stop()
    # A record from an older version that can't be read: nothing kept.
    again = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    assert (
        again._clean_memory({"zha_down": {"zha:x": "nope", 3: "x"}})["zha_down"] == {}
    )
    assert hass.data[ZHA_DOWN] == {}


async def test_a_bridge_away_through_a_restart_mid_grace(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """The same for a Zigbee2MQTT bridge: its line comes at its own time, since it went."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "120")
    health = await device_health(hass)
    health.evaluate(NOW)
    freezer.move_to(NOW + timedelta(minutes=1))
    hass.states.async_set(BRIDGE_ENTITY, "off")
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "unavailable")
    health.evaluate(NOW + timedelta(minutes=5))
    health.stop()
    freezer.move_to(NOW + timedelta(minutes=6))
    hass.states.async_remove(BRIDGE_ENTITY)
    hass.states.async_set(BRIDGE_ENTITY, "off")
    again = await device_health(hass, health)
    for minutes in (7, 15):
        result = again.evaluate(NOW + timedelta(minutes=minutes))
        assert "Zigbee2MQTT Bridge offline" not in result.reason
    result = again.evaluate(NOW + timedelta(minutes=16))
    assert result.ok is False
    assert "Zigbee2MQTT Bridge offline (since 12:01), devices unreachable: 2" in (
        result.reason
    )
    again.stop()


@pytest.mark.parametrize("grace", [15, 5])
@pytest.mark.parametrize("domain", ["zha", "shelly"])
async def test_failing_before_a_restart_never_reads_ok_after_it(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    domain: str,
    grace: int,
) -> None:
    """Past its time before the restart: failing as soon as the start's hold ends, never OK in between."""
    broken = make_entry(domain)
    lamp = zha_sensor(hass, broken, "Hall lamp")
    hue = make_entry("hue")
    bulb = zha_sensor(hass, hue, "Hue lamp")
    hass.states.async_set(lamp, "on")
    hass.states.async_set(bulb, "on")
    health = await break_it(hass, freezer, broken, lamp)
    for minutes in (2, 16, 30):
        result = health.evaluate(NOW + timedelta(minutes=minutes))
    assert result.ok is False
    failing = health.memory.data["failing"][broken.entry_id]
    health.stop()
    new_process(hass)
    freezer.move_to(NOW + timedelta(minutes=40))
    restored(hass, lamp)
    hass.set_state(CoreState.starting)
    again = await device_health(hass, health, restart_grace_minutes=grace)
    hass.set_state(CoreState.running)
    verdicts = [
        again.evaluate(NOW + timedelta(minutes=minutes)) for minutes in range(41, 75)
    ]
    # Failing since before the restart, not since it.
    assert again.failing_since[broken.entry_id].isoformat() == failing
    assert all(r.ok is not True for r in verdicts)
    assert verdicts[-1].ok is False
    if domain == "zha":
        assert verdicts[-1].reason.startswith("ZHA offline (since 12:00)")
        assert MOVED not in verdicts[-1].reason
    else:
        assert verdicts[-1].reason.startswith("shelly isn't running")
    again.stop()


# --------------------------------------------------------------- whole entry


def statuses(ping: AsyncMock) -> list[str]:
    """Device health's offline check in every report sent."""
    return [
        c["status"]
        for body, _ in sent(ping)
        for c in json.loads(body)["checks"]
        if c["key"] == "devices_offline"
    ]


@pytest.mark.parametrize(
    ("domain", "beside", "slow"),
    [
        ("zha", False, False),
        ("zha", True, False),
        ("shelly", True, False),
        ("shelly", True, True),
    ],
)
async def test_a_restart_keeps_the_incident_open(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    domain: str,
    beside: bool,
    slow: bool,
) -> None:
    """Device health alone, its integration failing before a restart.

    Through the start's hold and after it WatchFor is never told "ok" (it
    closed the incident and opened it again a minute later). Round 5
    (``slow``): not tried yet at the start (a slow Pi), failing again three
    minutes on.
    """
    broken = make_entry(domain)
    lamp = zha_sensor(hass, broken, "Hall lamp")
    hass.states.async_set(lamp, "on")
    if beside:
        bulb = zha_sensor(hass, make_entry("hue"), "Hue lamp")
        hass.states.async_set(bulb, "on")
    entry = make_config_entry(
        data=home_entry_data(),
        options=entry_options(
            **{
                CONF_PRESETS: {
                    "alive": True,
                    "device_health": True,
                    "zigbee": False,
                },
                CONF_WATCHES: [],
            }
        ),
    )
    # The last run, as it saved what it kept.
    health = await break_it(hass, freezer, broken, lamp)
    for minutes in (2, 16, 30):
        result = health.evaluate(NOW + timedelta(minutes=minutes))
    assert result.ok is False
    health.stop()
    key = memory_key(entry.entry_id, "device_health")
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": json.loads(json.dumps(health.memory.data)),
    }
    new_process(hass)
    # The restart at 12:40, the lamp still away.
    boot = NOW + timedelta(minutes=40)
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(boot)
    restored(hass, lamp)
    if beside:
        restored(hass, bulb)
    if slow:
        broken.mock_state(hass, ConfigEntryState.NOT_LOADED)
    hass.set_state(CoreState.starting)
    await setup_entry(hass, entry)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = entry.runtime_data.heartbeats
    # WatchFor's incident is open from before.
    manager.home._tracks["devices_offline"] = _Track(
        status=STATUS_PROBLEM, since=NOW + timedelta(minutes=16)
    )
    if beside:
        # The other lamp reports again: the start's hold ends early.
        freezer.tick(timedelta(seconds=20))
        hass.states.async_set(bulb, "on")
    for minutes in range(1, 36):
        if slow and minutes == 3:
            broken.mock_state(hass, ConfigEntryState.SETUP_RETRY)
        await at(hass, freezer, boot + timedelta(minutes=minutes))
        if slow and minutes < 3:
            # Not tried yet: starting, never "isn't running … Moved them?".
            reason = shown(hass, entry, "device_health")["reason"]
            assert "isn't running" not in reason, reason
    told = statuses(home_ping)
    assert told
    assert "ok" not in told
    assert told[-1] == "problem"
    row = shown(hass, entry, "device_health")
    assert row["state"] == "failing"
    if domain == "zha":
        assert "ZHA offline (since 12:00)" in row["reason"]
        assert MOVED not in row["reason"]
    await hass.config_entries.async_unload(entry.entry_id)
