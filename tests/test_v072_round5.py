"""0.7.2 review (round 5) and QA final: what a start, a left-out ZHA and a watch turned off keep.

- An integration failing before a restart that Home Assistant hasn't tried
  to set up yet (a slow start) is starting, not failing: Device health never
  says "isn't running … Moved them to another integration?" for it inside
  the start's hold, and never OK either (WatchFor keeps its incident).
- ZHA left out of the Zigbee watch after a restart: Device health keeps its
  own record of the outage (never OK, then the wrong "Moved them …").
- A watch turned off forgets what it kept as down; one turned on starts from
  what it reads: never a coordinator's old "offline since 08:08" at once.
- A check removed (a watch turned off): the card reads WatchFor again soon.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers.storage import Store
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.const import CONF_PRESETS
from custom_components.watchfor.watches import (
    DeviceHealthEvaluator,
    ZigbeeEvaluator,
    memory_key,
)
from custom_components.watchfor.zigbee import ZHA_DOWN

from .conftest import NOW, MockClient
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at
from .test_v072_qa_reload import reload_with
from .test_v072_restart_alone import (
    MOVED,
    break_it,
    device_health,
    new_process,
    restored,
)
from .test_v072_zha_hold import zha_sensor
from .test_v072_zigbee_hold import hold_entry, online, sensors
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]


async def test_a_slow_start_is_starting_also_after_failing(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Failing 13 minutes before a restart; after it Shelly isn't set up yet (a slow Pi).

    Before: at +165 s "Shelly isn't running … Moved them to another
    integration?", though Shelly loaded at +200 s.
    """
    shelly = make_entry("shelly")
    plug = zha_sensor(hass, shelly, "Shelly plug")
    lamp = zha_sensor(hass, make_entry("hue"), "Hue lamp")
    hass.states.async_set(plug, "on")
    hass.states.async_set(lamp, "on")
    health = await break_it(hass, freezer, shelly, plug)
    for minutes in (2, 14):
        health.evaluate(NOW + timedelta(minutes=minutes))
    assert shelly.entry_id in health.memory.data["failing"]
    health.stop()
    boot = NOW + timedelta(minutes=14, seconds=30)
    freezer.move_to(boot)
    restored(hass, plug)
    shelly.mock_state(hass, ConfigEntryState.NOT_LOADED)
    hass.set_state(CoreState.starting)
    again = await device_health(hass, health)
    hass.set_state(CoreState.running)
    again.reported_after = boot
    for seconds in (45, 75, 105, 135, 165):
        result = again.evaluate(boot + timedelta(seconds=seconds))
        assert result.ok is None, (seconds, result)
        assert "isn't running" not in result.reason, result.reason
        assert MOVED not in result.reason
    # Shelly loads, its plug reports: back, fine.
    freezer.move_to(boot + timedelta(seconds=200))
    shelly.mock_state(hass, ConfigEntryState.LOADED)
    hass.states.async_set(plug, "on")
    hass.states.async_set(lamp, "on", {"again": True})
    result = again.evaluate(boot + timedelta(seconds=200))
    assert result.ok is True, result
    again.stop()


async def test_a_slow_start_that_never_comes_is_failing_after_the_hold(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Not set up all through the start's hold: failing as before, never OK on the way."""
    shelly = make_entry("shelly")
    plug = zha_sensor(hass, shelly, "Shelly plug")
    hass.states.async_set(plug, "on")
    health = await break_it(hass, freezer, shelly, plug)
    for minutes in (2, 16, 30):
        result = health.evaluate(NOW + timedelta(minutes=minutes))
    assert result.ok is False
    health.stop()
    boot = NOW + timedelta(minutes=40)
    freezer.move_to(boot)
    restored(hass, plug)
    shelly.mock_state(hass, ConfigEntryState.NOT_LOADED)
    hass.set_state(CoreState.starting)
    again = await device_health(hass, health)
    hass.set_state(CoreState.running)
    again.reported_after = boot
    verdicts = [
        again.evaluate(boot + timedelta(minutes=minutes)).ok for minutes in range(1, 40)
    ]
    assert True not in verdicts
    assert verdicts[-1] is False
    again.stop()


async def test_zha_left_out_after_a_restart_keeps_device_health_s_line(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA away through a restart, then left out of the Zigbee watch.

    Before: Device health read OK at +46 and +50, then "zha isn't running …
    Moved them to another integration?" at +62.
    """
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    plug = zha_sensor(hass, make_entry("shelly"), "Shelly plug")
    hass.states.async_set(lamp, "on")
    hass.states.async_set(plug, "on")
    key = f"zha:{zha.entry_id}"

    async def both(
        options: dict[str, Any], before: tuple[Any, Any] | None = None
    ) -> tuple[DeviceHealthEvaluator, ZigbeeEvaluator]:
        health = DeviceHealthEvaluator(
            hass, "device_health", "Device health", options, coordinator_watched=True
        )
        zigbee = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", options)
        if before is not None:
            health.memory, zigbee.memory = before[0].memory, before[1].memory
        await health.async_start(MagicMock())
        await zigbee.async_start(MagicMock())
        return health, zigbee

    health, zigbee = await both({})
    health.evaluate(NOW)
    zigbee.evaluate(NOW)
    freezer.move_to(NOW + timedelta(minutes=1))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(lamp, "unavailable")
    for minutes in (1, 30):
        health.evaluate(NOW + timedelta(minutes=minutes))
        zigbee.evaluate(NOW + timedelta(minutes=minutes))
    assert set(health.memory.data["zha_down"]) == {key}
    health.stop()
    zigbee.stop()
    # A restart, ZHA still away.
    new_process(hass)
    freezer.move_to(NOW + timedelta(minutes=40))
    health, zigbee = await both({}, (health, zigbee))
    assert set(hass.data[ZHA_DOWN]) == {key}
    health.evaluate(NOW + timedelta(minutes=41))
    zigbee.evaluate(NOW + timedelta(minutes=41))
    health.stop()
    zigbee.stop()
    # ZHA left out of the Zigbee watch (a reload: Device health first).
    freezer.move_to(NOW + timedelta(minutes=45))
    health, zigbee = await both({"coordinators_excluded": [key]}, (health, zigbee))
    assert set(hass.data[ZHA_DOWN]) == {key}
    assert zigbee.memory.data["down_since"] == {}
    for minutes in (46, 50, 62, 90):
        result = health.evaluate(NOW + timedelta(minutes=minutes))
        zigbee.evaluate(NOW + timedelta(minutes=minutes))
        assert result.ok is False, (minutes, result)
        assert "ZHA offline (since 12:00)" in result.reason, result.reason
        assert MOVED not in result.reason
    assert set(health.memory.data["zha_down"]) == {key}
    health.stop()
    zigbee.stop()


async def test_turned_off_forgets_what_was_down(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Off: the Zigbee watch's and Device health's own records go.

    Round 7: but a ZHA still down stays (after a restart nothing else
    remembers that it ran); once it runs again, it goes too.
    """
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    hass.states.async_set(lamp, "on")
    key = f"zha:{zha.entry_id}"
    health = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    zigbee = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    for watch in (health, zigbee):
        await watch.async_start(MagicMock())
        watch.evaluate(NOW)
    freezer.move_to(NOW + timedelta(minutes=1))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(lamp, "unavailable")
    for minutes in (1, 30):
        for watch in (health, zigbee):
            watch.evaluate(NOW + timedelta(minutes=minutes))
    assert set(zigbee.memory.data["down_since"]) == {key}
    assert set(health.memory.data["zha_down"]) == {key}
    assert zigbee.forget_down() == {key}
    assert set(zigbee.memory.data["down_since"]) == {key}
    assert health.forget_down() == {key}
    assert set(health.memory.data["down_since"]) == {key}
    assert set(health.memory.data["zha_down"]) == {key}
    assert set(health.memory.data["failing"]) == {zha.entry_id}
    for record in ("offline", "held"):
        assert not health.memory.data.get(record), record
    zha.mock_state(hass, ConfigEntryState.LOADED)
    assert zigbee.forget_down() == {key}
    assert zigbee.memory.data["down_since"] == {}
    assert health.forget_down() == {key}
    for record in ("down_since", "zha_down", "failing", "offline", "held"):
        assert not health.memory.data.get(record), record
    health.stop()
    zigbee.stop()


def zigbee_said(ping: AsyncMock, since: int = 0) -> list[dict[str, Any]]:
    """The Zigbee watch's check in each report from the ``since``-th on."""
    return [
        c
        for body, _ in sent(ping)[since:]
        for c in json.loads(body)["checks"]
        if c["key"] == "zigbee"
    ]


async def zigbee_memory(hass: HomeAssistant, key: str, data: dict[str, Any]) -> None:
    """Write a watch's memory as an older version left it."""
    await Store[dict[str, Any]](hass, 1, key).async_save(data)


async def test_turned_on_with_an_old_record_judges_what_it_reads(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """QA final: the bridge online, an old record of it down, the watches turned on.

    The first report says OK, never a problem; and the bridge's state
    flapping as they are turned on is its own short outage (a grace from
    now), never "offline since 08:08" from the old record.
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    entry = hold_entry(
        mock_client,
        leak,
        fridge,
        {"alive": True, "zigbee": False, "device_health": False},
    )
    bridge = f"z2m:{z2m.bridge.id}"
    old = (NOW - timedelta(hours=4)).isoformat()
    for watch, data in (
        ("zigbee", {"down_since": {bridge: old}}),
        ("device_health", {"down_since": {bridge: old}, "zha_down": {}}),
    ):
        key = memory_key(entry.entry_id, watch)
        hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": data}
    await start(hass, freezer, entry)
    count = len(sent(home_ping))
    await reload_with(
        hass,
        entry,
        **{CONF_PRESETS: {"alive": True, "zigbee": True, "device_health": True}},
    )
    for seconds in (20, 60, 120, 240):
        await at(hass, freezer, NOW + timedelta(minutes=1, seconds=seconds))
    said = zigbee_said(home_ping, count)
    assert said
    assert said[0]["status"] == "ok", said[0]
    assert {c["status"] for c in said} == {"ok"}
    zigbee = entry.runtime_data.heartbeats.runners["zigbee"].evaluator
    assert isinstance(zigbee, ZigbeeEvaluator)
    assert zigbee.memory.data["down_since"] == {}
    # Off again with the old record written back, and on while the bridge's
    # state flaps: its own short outage, never the old time.
    await reload_with(hass, entry, **{CONF_PRESETS: {"alive": True, "zigbee": False}})
    key = memory_key(entry.entry_id, "zigbee")
    await zigbee_memory(hass, key, {"down_since": {bridge: old}})
    count = len(sent(home_ping))
    later = NOW + timedelta(minutes=10)
    freezer.move_to(later)
    hass.states.async_set(BRIDGE_ENTITY, "unavailable")
    await reload_with(hass, entry, **{CONF_PRESETS: {"alive": True, "zigbee": True}})
    await at(hass, freezer, later + timedelta(seconds=20))
    hass.states.async_set(BRIDGE_ENTITY, "on")
    for seconds in (40, 60, 120, 240):
        await at(hass, freezer, later + timedelta(seconds=seconds))
    said = zigbee_said(home_ping, count)
    assert said
    assert "problem" not in {c["status"] for c in said}, said
    assert not any("since 08:" in (c.get("summary") or "") for c in said), said
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_check_removed_reads_watchfor_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """QA nit: a watch turned off closes its incident; the card reads WatchFor again soon.

    An option saved that removes no check: no extra read.
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    entry = hold_entry(mock_client, leak, fridge, {"alive": True, "zigbee": True})
    await start(hass, freezer, entry)

    async def reads_after(**changes: Any) -> int:
        await reload_with(hass, entry, **changes)
        refresh = AsyncMock()
        entry.runtime_data.coordinator.async_request_refresh = refresh
        delay = entry.runtime_data.heartbeats.catch_up.delay
        freezer.tick(timedelta(seconds=delay + 1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        return refresh.await_count

    assert await reads_after(show_hosts=False) == 0
    assert await reads_after(**{CONF_PRESETS: {"alive": True, "zigbee": False}}) == 1
    await hass.config_entries.async_unload(entry.entry_id)
