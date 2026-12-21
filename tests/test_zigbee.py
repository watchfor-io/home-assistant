"""Tests for Zigbee coordinators and device health scope (Zigbee2MQTT, ZHA)."""

from __future__ import annotations

from collections.abc import Callable, Generator
from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.watches import (
    PENDING_ZHA_NOT_RUN,
    PENDING_ZIGBEE,
    DeviceHealthEvaluator,
    ZigbeeEvaluator,
    config_entry_usable,
    integration_device_counts,
    watch_icon,
)
from custom_components.watchfor.zigbee import (
    ZigbeeCoordinator,
    async_find_coordinators,
    coordinator_status,
    zha_ran,
)

from .conftest import NOW

BRIDGE_ENTITY = "binary_sensor.zigbee2mqtt_bridge_connection_state"


@pytest.fixture(autouse=True)
async def frozen(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> FrozenDateTimeFactory:
    """Fixed time, UTC."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    return freezer


@pytest.fixture
def make_entry(hass: HomeAssistant) -> Generator[Callable[..., MockConfigEntry]]:
    """Config entries in a given state (reset before teardown)."""
    made: list[MockConfigEntry] = []

    def make(
        domain: str, state: ConfigEntryState = ConfigEntryState.LOADED, **kw: Any
    ) -> MockConfigEntry:
        entry = MockConfigEntry(domain=domain, **kw)
        entry.add_to_hass(hass)
        entry.mock_state(hass, state)
        made.append(entry)
        return entry

    yield make
    for entry in made:
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
def z2m(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Callable[..., MockConfigEntry],
) -> SimpleZ2M:
    """A Zigbee2MQTT bridge with two devices and a battery."""
    mqtt = make_entry("mqtt")
    bridge = device_registry.async_get_or_create(
        config_entry_id=mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_bridge_0x1")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name="Zigbee2MQTT Bridge",
    )
    entity_registry.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "bridge_0x1_connection_state_zigbee2mqtt",
        device_id=bridge.id,
        config_entry=mqtt,
        original_device_class="connectivity",
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_object_id="zigbee2mqtt_bridge_connection_state",
    )
    devices: dict[str, str] = {}
    device_ids: dict[str, str] = {}
    for name in ("Front door", "Kitchen plug"):
        device = device_registry.async_get_or_create(
            config_entry_id=mqtt.entry_id,
            identifiers={("mqtt", f"zigbee2mqtt_{name}")},
            name=name,
            via_device_id=bridge.id,
        )
        entity_id = entity_registry.async_get_or_create(
            "sensor",
            "mqtt",
            f"{name}_linkquality",
            device_id=device.id,
            config_entry=mqtt,
        ).entity_id
        devices[name] = entity_id
        device_ids[name] = device.id
        hass.states.async_set(entity_id, "unavailable")
    battery = entity_registry.async_get_or_create(
        "sensor",
        "mqtt",
        "door_battery",
        device_id=device_ids["Front door"],
        config_entry=mqtt,
        original_device_class="battery",
    ).entity_id
    hass.states.async_set(battery, "5")
    hass.states.async_set(BRIDGE_ENTITY, "off")
    return SimpleZ2M(
        mqtt=mqtt,
        bridge=bridge,
        devices=devices,
        battery=battery,
        device_ids=device_ids,
    )


class SimpleZ2M:
    """Handles of the fake Zigbee2MQTT install."""

    def __init__(
        self,
        *,
        mqtt: MockConfigEntry,
        bridge: dr.DeviceEntry,
        devices: dict[str, str],
        battery: str,
        device_ids: dict[str, str],
    ) -> None:
        """Store the handles."""
        self.mqtt = mqtt
        self.bridge = bridge
        self.devices = devices
        self.battery = battery
        self.device_ids = device_ids


# ------------------------------------------------------------ discovery


async def test_find_coordinators(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    z2m: SimpleZ2M,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Bridges by manufacturer/model, ZHA by config entry."""
    zha = make_entry("zha")
    make_entry("zha", ConfigEntryState.NOT_LOADED, disabled_by=ConfigEntryDisabler.USER)
    bare = device_registry.async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_bridge_0x2")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name=None,
    )
    off = device_registry.async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_bridge_0x3")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name="Old bridge",
    )
    device_registry.async_update_device(off.id, disabled_by=dr.DeviceEntryDisabler.USER)
    found = {c.key: c for c in async_find_coordinators(hass)}
    assert found[f"z2m:{z2m.bridge.id}"] == ZigbeeCoordinator(
        key=f"z2m:{z2m.bridge.id}",
        kind="z2m",
        name="Zigbee2MQTT Bridge",
        device_id=z2m.bridge.id,
        entity_id=BRIDGE_ENTITY,
        config_entry_id=z2m.mqtt.entry_id,
    )
    assert found[f"z2m:{bare.id}"].entity_id is None
    # A nameless device shows its integration entry's title.
    assert found[f"z2m:{bare.id}"].name == "Mock Title"
    assert f"z2m:{off.id}" not in found
    assert found[f"zha:{zha.entry_id}"].name == "ZHA"
    assert len(found) == 3


async def test_bridge_status(
    hass: HomeAssistant, z2m: SimpleZ2M, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """Online, offline, no status, MQTT down."""
    bridge = next(c for c in async_find_coordinators(hass) if c.kind == "z2m")
    assert coordinator_status(hass, bridge).detail == "offline"
    hass.states.async_set(BRIDGE_ENTITY, "on")
    status = coordinator_status(hass, bridge)
    assert (status.online, status.detail) == (True, "online")
    hass.states.async_set(BRIDGE_ENTITY, "unavailable")
    assert coordinator_status(hass, bridge).detail == "unavailable"
    hass.states.async_remove(BRIDGE_ENTITY)
    assert coordinator_status(hass, bridge).detail == "unavailable"
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    assert coordinator_status(hass, bridge).detail == "mqtt_not_loaded"
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    assert coordinator_status(hass, bridge).online is None
    no_entity = ZigbeeCoordinator("z2m:x", "z2m", "B", device_id="x")
    assert coordinator_status(hass, no_entity).detail == "no_entity"


async def test_zha_status(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA: running, repair, not loaded, starting, gone."""
    entry = make_entry("zha")
    zha = ZigbeeCoordinator(
        f"zha:{entry.entry_id}", "zha", "ZHA", None, None, entry.entry_id
    )
    assert coordinator_status(hass, zha).online is True
    ir.async_create_issue(
        hass,
        "zha",
        "wrong_firmware",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="wrong_firmware",
    )
    assert coordinator_status(hass, zha).detail == "repair"
    ir.async_delete_issue(hass, "zha", "wrong_firmware")
    entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    assert coordinator_status(hass, zha).online is None
    entry.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    assert coordinator_status(hass, zha).detail == "not_loaded"
    gone = ZigbeeCoordinator("zha:gone", "zha", "ZHA", config_entry_id="gone")
    assert coordinator_status(hass, gone).online is None


# ------------------------------------------------------- Zigbee watch


async def test_zigbee_watch_bridge(
    hass: HomeAssistant, z2m: SimpleZ2M, frozen: FrozenDateTimeFactory
) -> None:
    """Two minutes offline → one clear alert; back online → OK."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    changed = MagicMock()
    await evaluator.async_start(changed)
    assert evaluator.evaluate(NOW).reason == "Online: Zigbee2MQTT Bridge"

    hass.states.async_set(BRIDGE_ENTITY, "off")
    await hass.async_block_till_done()
    changed.assert_called()
    # Within the grace time it still counts as running.
    assert evaluator.evaluate(NOW + timedelta(seconds=60)).ok is True
    result = evaluator.evaluate(NOW + timedelta(minutes=3))
    assert result.ok is False
    assert result.reason == "Zigbee2MQTT Bridge offline (since 12:00)"

    hass.states.async_set(BRIDGE_ENTITY, "on")
    assert evaluator.evaluate(NOW + timedelta(minutes=4)).ok is True
    evaluator.stop()
    evaluator.stop()


async def test_zigbee_watch_reasons(
    hass: HomeAssistant, z2m: SimpleZ2M, frozen: FrozenDateTimeFactory
) -> None:
    """MQTT down and no status read clearly (also in Lithuanian)."""
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    hass.states.async_set(BRIDGE_ENTITY, "unavailable")
    later = NOW + timedelta(minutes=5)
    assert evaluator.evaluate(later).reason.startswith(
        "Zigbee2MQTT Bridge: no status from Zigbee2MQTT"
    )
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_ERROR)
    assert (
        evaluator.evaluate(later).reason
        == "Zigbee2MQTT Bridge: the MQTT integration isn't running"
    )
    hass.config.language = "lt"
    assert (
        evaluator.evaluate(later).reason
        == "Zigbee2MQTT Bridge: neveikia MQTT integracija"
    )
    hass.config.language = "en"
    evaluator.stop()


async def test_zigbee_watch_two_zha_not_run(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """0.7.3 review: two ZHA entries (one an old leftover): its name once."""
    make_entry("zha", ConfigEntryState.SETUP_RETRY)
    make_entry("zha", ConfigEntryState.NOT_LOADED)
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    assert len(evaluator.coordinators) == 2
    assert evaluator.evaluate(NOW).reason == (
        "ZHA hasn't run since Home Assistant started"
    )
    evaluator.stop()


async def test_zigbee_watch_zha(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    make_entry: Callable[..., MockConfigEntry],
    frozen: FrozenDateTimeFactory,
) -> None:
    """A ZHA that never ran is a leftover; one that stops alerts."""
    leftover = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    # Within the start's hold: waiting for it.
    evaluator.booted_at = NOW
    evaluator.hold_until = NOW + timedelta(minutes=10)
    result = evaluator.evaluate(NOW)
    assert (result.ok, result.reason, result.pending) == (
        None,
        "Waiting for the Zigbee coordinator to start",
        PENDING_ZIGBEE,
    )
    # 0.7.3: after it (or with Home Assistant already running), said as
    # that, never "Waiting…" for ever; still no verdict (a leftover reads
    # the same), so no alert.
    result = evaluator.evaluate(NOW + timedelta(minutes=10))
    assert (result.ok, result.reason, result.pending) == (
        None,
        "ZHA hasn't run since Home Assistant started",
        PENDING_ZHA_NOT_RUN,
    )
    evaluator.booted_at = evaluator.hold_until = None
    hass.config.language = "lt"
    assert evaluator.evaluate(NOW).reason == "ZHA neveikė nuo Home Assistant paleidimo"
    hass.config.language = "en"

    leftover.mock_state(hass, ConfigEntryState.LOADED)
    assert evaluator.evaluate(NOW).reason == "Online: ZHA"
    ir.async_create_issue(
        hass,
        "zha",
        "radio",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="radio",
    )
    assert (
        evaluator.evaluate(NOW).reason == "ZHA reports a problem (Settings › Repairs)"
    )
    ir.async_delete_issue(hass, "zha", "radio")
    leftover.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    assert evaluator.evaluate(NOW + timedelta(minutes=1)).ok is True
    result = evaluator.evaluate(NOW + timedelta(minutes=3))
    # 0.7.2 review: since it was last seen running, not since first seen down.
    assert result.reason == (
        "ZHA isn't running — is the Zigbee radio plugged in? (since 12:00)"
    )
    evaluator.stop()


async def test_zigbee_watch_zha_ran_before_a_restart(
    hass: HomeAssistant,
    make_entry: Callable[..., MockConfigEntry],
    frozen: FrozenDateTimeFactory,
) -> None:
    """A ZHA seen running on this install that doesn't come back is down (0.7.3 review).

    A radio lost in an OS update reads like a leftover after the restart
    (nothing in this run saw it run): kept across restarts, it counts from the
    start (the shared record, for Device health and the watches) and is down
    once the start's hold is over, as 0.7.2's ZHA down, since the start.
    """
    lost = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    key = f"zha:{lost.entry_id}"
    coordinator = ZigbeeCoordinator(key, "zha", "ZHA")
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    evaluator.memory.data = {"down_since": {}, "zha_ran": [key, 7]}
    evaluator.booted_at = NOW
    evaluator.hold_until = NOW + timedelta(minutes=10)
    await evaluator.async_start(MagicMock())
    assert evaluator.memory.data["zha_ran"] == [key]
    # Counted from the start, before anything is judged (the shared record,
    # for Device health); within the start's hold it may still be starting:
    # it waits, never "Online", never down 2 min after the start (stage QA).
    assert zha_ran(hass, coordinator)
    for minutes in (0, 3, 9):
        result = evaluator.evaluate(NOW + timedelta(minutes=minutes))
        assert (result.ok, result.pending) == (None, PENDING_ZIGBEE), minutes
        assert result.grace is None
    # The hold over: down since the start, so past its grace at once.
    result = evaluator.evaluate(NOW + timedelta(minutes=10))
    assert (result.ok, result.reason, result.pending) == (
        False,
        "ZHA isn't running — is the Zigbee radio plugged in? (since 12:00)",
        "",
    )
    # Turned off: it forgets which ZHA it saw running.
    evaluator.forget_down()
    assert "zha_ran" not in evaluator.memory.data
    evaluator.stop()


async def test_zigbee_watch_zha_ran_before_back_within_the_hold(
    hass: HomeAssistant,
    make_entry: Callable[..., MockConfigEntry],
    frozen: FrozenDateTimeFactory,
) -> None:
    """A slow ZHA back within the start's hold is online, never alerted (0.7.3 stage QA).

    Once it ran in this start, it is judged as any coordinator again: down
    later within the hold, it gets its 2 minutes' grace, then it is down.
    """
    slow = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    key = f"zha:{slow.entry_id}"
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    evaluator.memory.data = {"down_since": {}, "zha_ran": [key]}
    evaluator.booted_at = NOW
    evaluator.hold_until = NOW + timedelta(minutes=15)
    await evaluator.async_start(MagicMock())
    assert evaluator.evaluate(NOW + timedelta(minutes=4)).pending == PENDING_ZIGBEE
    # Up after 5 minutes (a big mesh): online, off the shared record.
    frozen.move_to(NOW + timedelta(minutes=5))
    slow.mock_state(hass, ConfigEntryState.LOADED)
    result = evaluator.evaluate(NOW + timedelta(minutes=5))
    assert (result.ok, result.reason) == (True, "Online: ZHA")
    # Down again within the hold: its grace, then down (it ran in this start).
    slow.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    result = evaluator.evaluate(NOW + timedelta(minutes=6))
    assert (result.ok, result.grace is not None) == (True, True)
    result = evaluator.evaluate(NOW + timedelta(minutes=9))
    assert result.ok is False
    evaluator.stop()


async def test_zigbee_watch_zha_ran_and_device_health_at_the_hold_end(
    hass: HomeAssistant,
    make_entry: Callable[..., MockConfigEntry],
    frozen: FrozenDateTimeFactory,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Device health, judged first in a tick, never calls a lost ZHA a leftover (review round 2).

    The Zigbee watch tells WatchFor ZHA is down; Device health holds its
    devices behind it, never "ZHA isn't running (3 devices can't report) …
    disable or delete it" (a second incident) at the end of the start's hold.
    """
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    for n in range(3):
        device = device_registry.async_get_or_create(
            config_entry_id=zha.entry_id,
            identifiers={("zha", f"d{n}")},
            name=f"Plug {n}",
        )
        entity = entity_registry.async_get_or_create(
            "switch", "zha", f"p{n}", device_id=device.id, config_entry=zha
        )
        hass.states.async_set(entity.entity_id, "unavailable", {"restored": True})
    key = f"zha:{zha.entry_id}"
    health = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    health.memory.data = {
        "loaded": {zha.entry_id: (NOW - timedelta(hours=1)).isoformat()}
    }
    health.booted_at = NOW
    zigbee = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    zigbee.memory.data = {"down_since": {}, "zha_ran": [key]}
    zigbee.booted_at = NOW
    zigbee.hold_until = NOW + timedelta(minutes=15)
    await health.async_start(MagicMock())
    await zigbee.async_start(MagicMock())
    for minutes in (15.3, 16.3, 17.3):
        at = NOW + timedelta(minutes=minutes)
        frozen.move_to(at)
        judged = health.evaluate(at)  # first, as in the manager's tick
        assert judged.ok is not False, judged.reason
        assert zigbee.evaluate(at).ok is False
    health.stop()
    zigbee.stop()


async def test_zigbee_watch_zha_ran_kept_and_upgrade(
    hass: HomeAssistant,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Nothing saved (an earlier version): never ran, no alert; seen running: saved."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    evaluator.memory.data = {"down_since": {}}
    await evaluator.async_start(MagicMock())
    assert "zha_ran" not in evaluator.memory.data
    result = evaluator.evaluate(NOW)
    assert (result.ok, result.pending) == (None, PENDING_ZHA_NOT_RUN)
    assert "zha_ran" not in evaluator.memory.data
    zha.mock_state(hass, ConfigEntryState.LOADED)
    assert evaluator.evaluate(NOW).ok is True
    assert evaluator.memory.data["zha_ran"] == [f"zha:{zha.entry_id}"]
    evaluator.stop()


async def test_zigbee_watch_none_and_excluded(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    z2m: SimpleZ2M,
) -> None:
    """Excluded coordinators don't count; every one left out is no problem (0.7.2 QA).

    "No Zigbee coordinator selected in this watch": settled, silent (WatchFor
    hears all is well), never "No Zigbee coordinator found" and a failing
    incident. None at all in Home Assistant is still a problem.
    """
    evaluator = ZigbeeEvaluator(
        hass,
        "zigbee",
        "Zigbee coordinator",
        {"coordinators_excluded": [f"z2m:{z2m.bridge.id}"]},
    )
    await evaluator.async_start(MagicMock())
    result = evaluator.evaluate(NOW)
    assert (result.ok, result.reason, result.silent, result.pending) == (
        None,
        "No Zigbee coordinator selected in this watch",
        True,
        "none_selected",
    )
    # A registry change re-reads the coordinators.
    evaluator.excluded = set()
    device_registry.async_update_device(z2m.bridge.id, name_by_user="Bridge")
    await hass.async_block_till_done()
    assert evaluator.coordinators[0].name == "Bridge"
    evaluator.stop()


async def test_zigbee_watch_with_no_coordinator_at_all(hass: HomeAssistant) -> None:
    """None in Home Assistant at all: a problem ("No Zigbee coordinator found")."""
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    result = evaluator.evaluate(NOW)
    assert (result.ok, result.reason, result.pending) == (
        False,
        "No Zigbee coordinator found in Home Assistant",
        "",
    )
    evaluator.stop()


# ------------------------------------------------------ device health


async def test_device_health_skips_devices_of_offline_bridge(
    hass: HomeAssistant, z2m: SimpleZ2M, frozen: FrozenDateTimeFactory
) -> None:
    """Bridge down + Zigbee watch on: no list of every Zigbee device.

    0.7.1 QA batch 10: its low battery isn't dropped (its last reading holds).
    """
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await evaluator.async_start(MagicMock())
    later = NOW + timedelta(hours=1)
    result = evaluator.evaluate(later)
    assert result.ok is False
    # Never "0 devices online" (QA final): only what is said about them.
    assert result.reason == (
        "Front door: 5 %. While Zigbee2MQTT Bridge is offline, devices not checked: 2"
    )

    # Bridge back, devices still gone: they count (and the low battery).
    hass.states.async_set(BRIDGE_ENTITY, "on")
    result = evaluator.evaluate(later)
    assert result.ok is False
    # The door still reports its battery, so only the plug is gone.
    assert result.reason == "Kitchen plug: offline. Front door: 5 %"
    evaluator.stop()


async def test_device_health_reports_bridge_once(
    hass: HomeAssistant, z2m: SimpleZ2M, frozen: FrozenDateTimeFactory
) -> None:
    """Zigbee watch off: the bridge is one problem, after the usual 15 min.

    Before that nothing is left to check: held (0.7.1 QA batch 10).
    """
    hass.states.async_set(z2m.battery, "80")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    await evaluator.async_start(MagicMock())
    assert evaluator.evaluate(NOW + timedelta(minutes=5)).ok is None
    result = evaluator.evaluate(NOW + timedelta(minutes=20))
    assert result.ok is False
    assert result.problems == 1
    assert result.reason == (
        "Zigbee2MQTT Bridge offline (since 12:00), devices unreachable: 2"
    )
    hass.config.language = "lt"
    assert evaluator.evaluate(NOW + timedelta(minutes=20)).reason == (
        "Zigbee2MQTT Bridge neveikia (nuo 12:00), nepasiekiami prietaisai: 2"
    )
    hass.config.language = "en"
    evaluator.stop()


async def test_device_health_child_devices_follow_their_hub(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    z2m: SimpleZ2M,
) -> None:
    """A child device of a Zigbee device is skipped with its parent."""
    child = device_registry.async_get_or_create_child(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_Kitchen plug_l2")},
        name="Kitchen plug L2",
        parent_device_id=z2m.device_ids["Kitchen plug"],
    )
    entity_id = entity_registry.async_get_or_create(
        "switch", "mqtt", "plug_l2", device_id=child.id, config_entry=z2m.mqtt
    ).entity_id
    hass.states.async_set(entity_id, "unavailable")
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await evaluator.async_start(MagicMock())
    assert evaluator.evaluate(NOW + timedelta(hours=1)).reason.endswith(
        "devices not checked: 3"
    )
    evaluator.stop()


async def test_device_health_leftovers_and_scope(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Integrations that don't run are leftovers; excluded ones aren't watched."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    shelly = make_entry("shelly")
    removed = make_entry("old_integration")

    def device(entry: MockConfigEntry, name: str, platform: str) -> str:
        dev = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(platform, name)}, name=name
        )
        entity_id = entity_registry.async_get_or_create(
            "sensor", platform, name, device_id=dev.id, config_entry=entry
        ).entity_id
        hass.states.async_set(entity_id, "unavailable")
        return entity_id

    device(zha, "Old ZHA lamp", "zha")
    device(shelly, "Shelly plug", "shelly")
    restored = device(removed, "Restored", "old_integration")
    hass.states.async_set(restored, "unavailable", {"restored": True})
    later = NOW + timedelta(hours=1)

    default = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    await default.async_start(MagicMock())
    # ZHA never seen running (lately): a leftover, ignored.
    assert default.evaluate(later).reason == "Shelly plug: offline"
    default.stop()

    scoped = DeviceHealthEvaluator(
        hass,
        "device_health",
        "Device health",
        {"device_integrations_excluded": ["shelly"]},
    )
    await scoped.async_start(MagicMock())
    assert scoped.evaluate(later).ok is True
    assert scoped.watched_count == 2
    scoped.stop()

    # Asked to count leftovers too: ZHA is down, so its devices are one line.
    everything = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {"ignore_orphaned": False}
    )
    await everything.async_start(MagicMock())
    # Skipped at once, mentioned after the coordinator grace time.
    assert "ZHA" not in everything.evaluate(NOW).reason
    assert everything.evaluate(NOW + timedelta(minutes=3)).reason.endswith(
        "While ZHA is offline, devices not checked: 1"
    )
    reason = everything.evaluate(later).reason
    assert "ZHA offline (since 12:00), devices unreachable: 1" in reason
    assert "Restored: offline" in reason
    everything.stop()


async def test_config_entry_usable(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """Running entries only; entities without an entry always count."""
    assert config_entry_usable(hass, None)
    assert not config_entry_usable(hass, "missing")
    assert config_entry_usable(hass, make_entry("shelly").entry_id)
    assert not config_entry_usable(
        hass, make_entry("zha", ConfigEntryState.SETUP_ERROR).entry_id
    )


async def test_integration_device_counts(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    z2m: SimpleZ2M,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Most devices first; state of each integration."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    off = make_entry(
        "hue", ConfigEntryState.NOT_LOADED, disabled_by=ConfigEntryDisabler.USER
    )
    backup = make_entry("backup")
    for entry, name in ((zha, "a"), (zha, "b"), (off, "c"), (backup, "d")):
        device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(entry.domain, name)}
        )
    gone = device_registry.async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", "off")}
    )
    device_registry.async_update_device(
        gone.id, disabled_by=dr.DeviceEntryDisabler.USER
    )
    counts = [(c.domain, c.devices, c.state) for c in integration_device_counts(hass)]
    assert counts == [
        ("mqtt", 3, "loaded"),
        ("zha", 2, "not_loaded"),
    ]


async def test_watch_icons(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Icon hints for the card."""
    from custom_components.watchfor.watches import WatchSpec  # noqa: PLC0415

    leak = entity_registry.async_get_or_create(
        "binary_sensor", "mqtt", "leak", original_device_class="moisture"
    ).entity_id
    hass.states.async_set("binary_sensor.door", "off", {"device_class": "door"})
    hass.states.async_set("sensor.plain", "1")
    assert watch_icon(hass, "zigbee", None) == "zigbee"
    assert watch_icon(hass, "nope", None) == "custom"

    def spec(ids: list[str], **kw: Any) -> WatchSpec:
        return WatchSpec.from_dict(
            {"id": "x", "name": "x", "target": {"entity_id": ids}, **kw}
        )

    assert watch_icon(hass, "watch_x", spec([leak])) == "leak"
    assert watch_icon(hass, "watch_x", spec(["binary_sensor.door"])) == "door"
    assert watch_icon(hass, "watch_x", spec(["sensor.plain"])) == "custom"
    assert (
        watch_icon(hass, "watch_x", spec([leak], condition="happens_by")) == "schedule"
    )


async def test_zigbee_watch_follows_registry_and_mqtt_start(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    z2m: SimpleZ2M,
) -> None:
    """Re-subscribes on registry changes; MQTT still starting isn't a problem."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    changed = MagicMock()
    await evaluator.async_start(changed)
    device_registry.async_update_device(z2m.bridge.id, name_by_user="Coordinator")
    await hass.async_block_till_done()
    assert evaluator.evaluate(NOW).reason == "Online: Coordinator"
    hass.states.async_set(BRIDGE_ENTITY, "off")
    await hass.async_block_till_done()
    changed.assert_called()
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    result = evaluator.evaluate(NOW + timedelta(minutes=10))
    assert result.ok is None
    evaluator.stop()


async def test_device_health_skips_batteries_of_leftovers(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """A low battery of an integration that doesn't run isn't reported."""
    entry = make_entry("old", ConfigEntryState.SETUP_ERROR)
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("old", "remote")}, name="R"
    )
    battery = entity_registry.async_get_or_create(
        "sensor",
        "old",
        "remote_battery",
        device_id=device.id,
        config_entry=entry,
        original_device_class="battery",
    ).entity_id
    hass.states.async_set(battery, "3")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    await evaluator.async_start(MagicMock())
    assert evaluator.evaluate(NOW).ok is True
    evaluator.stop()


async def test_zigbee_since_is_the_problem_watchfor_has(
    hass: HomeAssistant, z2m: SimpleZ2M, frozen: FrozenDateTimeFactory
) -> None:
    """QA final: down since 01:56, Home Assistant restarted at 07:05.

    The bridge's state changed at the restart; the reason (sent to WatchFor)
    and the card's item say the problem's own since, as WatchFor has it.
    """
    hass.states.async_set(BRIDGE_ENTITY, "off")
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    kept = NOW - timedelta(hours=5, minutes=4)
    evaluator.problem_since = lambda: kept
    await evaluator.async_start(MagicMock())
    result = evaluator.evaluate(NOW + timedelta(minutes=3))
    assert result.ok is False
    assert result.reason == "Zigbee2MQTT Bridge offline (since 06:56)"
    assert result.items[0].since == kept
    # A later record (a new problem): the state's own time stands.
    other = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    other.problem_since = lambda: NOW + timedelta(hours=1)
    await other.async_start(MagicMock())
    assert other.evaluate(NOW + timedelta(minutes=3)).items[0].since == NOW
    evaluator.stop()
    other.stop()
