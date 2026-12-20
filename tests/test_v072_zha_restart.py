"""0.7.2 review (round 2): ZHA still away after a restart still counts.

Also: Device health says whether it reports a coordinator once a round.

A ZHA counts once seen running since Home Assistant started (one that never
runs is a leftover). After a restart with the radio still unplugged it
hadn't run yet, so a home with a Zigbee2MQTT bridge too read "Online:
Zigbee2MQTT Bridge" and WatchFor closed the ZHA incident while ZHA was still
down; a ZHA-only home sat at "Checking" with no end. Now the Zigbee watch's
record of the outage (kept across the restart) counts too, in the Zigbee
watch, in Device health and in the watches alike, since when it went.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from unittest.mock import MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.watches import (
    DeviceHealthEvaluator,
    ZigbeeEvaluator,
    zigbee_hidden,
)
from custom_components.watchfor.zigbee import (
    ZHA_DOWN,
    ZHA_RAN,
    ZigbeeCoordinator,
    async_find_coordinators,
)

from .conftest import NOW
from .test_v072_zha_hold import zha_sensor
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]


async def zigbee_watch(
    hass: HomeAssistant, before: ZigbeeEvaluator | None = None
) -> ZigbeeEvaluator:
    """The Zigbee coordinator watch, started (with what it kept before a restart)."""
    watch = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    if before is not None:
        watch.memory = before.memory
    await watch.async_start(MagicMock())
    return watch


async def zha_away_then_restart(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, zha: MockConfigEntry
) -> ZigbeeEvaluator:
    """ZHA runs, its radio goes at 12:01; Home Assistant restarts at 12:40, the radio still away."""
    watch = await zigbee_watch(hass)
    assert watch.evaluate(NOW).ok is True
    freezer.move_to(NOW + timedelta(minutes=1))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    for minutes in (1, 30):
        down = watch.evaluate(NOW + timedelta(minutes=minutes))
    assert down.ok is False
    watch.stop()
    # The restart: nothing in memory but what was saved.
    hass.data.pop(ZHA_RAN, None)
    hass.data.pop(ZHA_DOWN, None)
    freezer.move_to(NOW + timedelta(minutes=40))
    return await zigbee_watch(hass, watch)


async def test_zha_still_away_beside_a_bridge_after_a_restart(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """A Zigbee2MQTT bridge and ZHA, ZHA away through a restart: still "ZHA isn't running", never "Online"."""
    zha = make_entry("zha")
    hass.states.async_set(BRIDGE_ENTITY, "on")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    hass.states.async_set(lamp, "on")
    watch = await zha_away_then_restart(hass, freezer, zha)
    result = watch.evaluate(NOW + timedelta(minutes=41))
    assert result.ok is False
    assert "isn't running" in result.reason
    # Since it went, never since the restart.
    (item,) = (i for i in result.items if not i.ok)
    assert item.since == NOW
    # Back: "Online", its record let go.
    zha.mock_state(hass, ConfigEntryState.LOADED)
    assert watch.evaluate(NOW + timedelta(minutes=42)).ok is True
    assert hass.data[ZHA_DOWN] == {}
    watch.stop()


async def test_zha_only_still_away_after_a_restart(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Only ZHA, away through a restart: a problem at once, never "Checking" with no end."""
    zha = make_entry("zha")
    watch = await zha_away_then_restart(hass, freezer, zha)
    for minutes in (41, 120):
        result = watch.evaluate(NOW + timedelta(minutes=minutes))
        assert result.ok is False, result
        assert result.pending == ""
    watch.stop()


async def test_the_watches_hold_on_the_same_rule(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """After the restart a sensor behind ZHA is still hidden, since ZHA went; never without the record."""
    zha = make_entry("zha")
    fridge = zha_sensor(hass, zha, "Fridge", device_class="temperature")
    hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})
    watch = await zha_away_then_restart(hass, freezer, zha)
    hass.states.async_set(fridge, "unavailable")
    view = zigbee_hidden(hass, [fridge])
    assert {e: (since) for e, (_, _, since) in view.hidden.items()} == {fridge: NOW}
    watch.stop()
    # No record (the Zigbee watch off before the restart): a leftover, not held.
    hass.data.pop(ZHA_DOWN)
    assert zigbee_hidden(hass, [fridge]).hidden == {}


async def test_a_zha_sensor_without_its_entry_goes_with_the_only_zha(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """A ZHA entity whose entry isn't known (an older registry): the only ZHA hides it; with two, none."""
    zha = make_entry("zha")
    lone = (
        er.async_get(hass)
        .async_get_or_create("sensor", "zha", "lone", suggested_object_id="lone")
        .entity_id
    )
    hass.states.async_set(lone, "unavailable")
    hass.data[ZHA_RAN] = {f"zha:{zha.entry_id}": NOW}
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    view = zigbee_hidden(hass, [lone])
    assert list(view.hidden) == [lone]
    other = make_entry("zha")
    hass.data[ZHA_RAN][f"zha:{other.entry_id}"] = NOW
    other.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    assert zigbee_hidden(hass, [lone]).hidden == {}


async def test_device_health_says_it_once_a_round(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """``speaks_for`` looks once per round (every watch asks it each minute), again after it."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    lamp = zha_sensor(hass, zha, "Hall lamp")
    (coordinator,) = async_find_coordinators(hass)
    health = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    looks: list[str] = []
    says = health._says

    def counted(c: ZigbeeCoordinator) -> bool:
        looks.append(c.key)
        return says(c)

    health._says = counted  # type: ignore[method-assign]
    assert [health.speaks_for(coordinator) for _ in range(3)] == [True] * 3
    assert looks == [coordinator.key]
    health.evaluate(NOW)
    assert health.speaks_for(coordinator) is True
    assert len(looks) == 2
    # A device taken out of Home Assistant: looked at again at once.
    er.async_get(hass).async_remove(lamp)
    health._dirty = True
    assert health.speaks_for(coordinator) is False
    assert len(looks) == 3


async def test_zha_left_out_while_away_is_let_go(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Round 3: ZHA away, then left out of the Zigbee watch: its record goes, also across restarts.

    Before, the record stayed: every restart counted ZHA again, and weeks
    later one retry at boot gave Device health "ZHA offline (since <weeks
    ago>)" at once, with no grace. Round 5: the watch's own record goes; the
    shared one of this run stays (ZHA is still down and it did run: Device
    health says its outage now, see test_v072_round5).
    """
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    hass.states.async_set(lamp, "on")
    key = f"zha:{zha.entry_id}"
    watch = await zigbee_watch(hass)
    watch.evaluate(NOW)
    freezer.move_to(NOW + timedelta(minutes=1))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(lamp, "unavailable")
    watch.evaluate(NOW + timedelta(minutes=1))
    assert watch.evaluate(NOW + timedelta(minutes=30)).ok is False
    assert set(hass.data[ZHA_DOWN]) == {key}
    watch.stop()
    # Left out of the watch (a reload): the record goes from what it keeps.
    left = ZigbeeEvaluator(
        hass, "zigbee", "Zigbee coordinator", {"coordinators_excluded": [key]}
    )
    left.memory = watch.memory
    await left.async_start(MagicMock())
    assert left.evaluate(NOW + timedelta(minutes=31)).pending == "none_selected"
    assert set(hass.data[ZHA_DOWN]) == {key}
    assert left.memory.data["down_since"] == {}
    left.stop()
    # Weeks later, a restart: ZHA retries once at boot. Device health gives it
    # its grace, as any ZHA not seen running ("can't report" only later).
    hass.data.pop(ZHA_RAN, None)
    hass.data.pop(ZHA_DOWN, None)
    later = NOW + timedelta(days=20)
    freezer.move_to(later)
    again = ZigbeeEvaluator(
        hass, "zigbee", "Zigbee coordinator", {"coordinators_excluded": [key]}
    )
    again.memory = left.memory
    await again.async_start(MagicMock())
    assert ZHA_DOWN not in hass.data or hass.data[ZHA_DOWN] == {}
    health = DeviceHealthEvaluator(
        hass,
        "device_health",
        "Device health",
        {"coordinators_excluded": [key]},
        coordinator_watched=True,
    )
    await health.async_start(MagicMock())
    health.evaluate(later + timedelta(seconds=30))
    result = health.evaluate(later + timedelta(minutes=1))
    assert "2026-12-11" not in result.reason, result.reason
    again.stop()
    health.stop()


async def test_a_coordinator_no_longer_there_is_let_go(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Round 3: ZHA removed while away: its record goes at the next look."""
    zha = make_entry("zha")
    key = f"zha:{zha.entry_id}"
    watch = await zigbee_watch(hass)
    watch.evaluate(NOW)
    freezer.move_to(NOW + timedelta(minutes=1))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    watch.evaluate(NOW + timedelta(minutes=30))
    assert set(hass.data[ZHA_DOWN]) == {key}
    # Removed: no longer among the coordinators found.
    monkeypatch.setattr(
        "custom_components.watchfor.watches.async_find_coordinators", lambda _: []
    )
    watch._dirty = True
    watch.evaluate(NOW + timedelta(minutes=31))
    assert hass.data[ZHA_DOWN] == {}
    assert watch.memory.data["down_since"] == {}
    watch.stop()
