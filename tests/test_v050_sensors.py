"""0.5.0: what Home Assistant knows about a watched sensor, and the three fixes."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_WATCHES
from custom_components.watchfor.fixes import (
    REMOVE,
    REPLACE,
    WAIT,
    Fix,
    apply_fixes,
    async_save,
    follow_renames,
)
from custom_components.watchfor.sensors import (
    DISABLED,
    GONE,
    PRESENT,
    UNAVAILABLE,
    SensorMemory,
    async_remove_shared_memory,
    candidates,
    display_name,
    hardware_ids,
    humanize,
    integration_down,
    renamed_to,
    safety_kind,
    sensor_status,
    shared_memory,
    snapshot,
)

ZHA_IEEE = "00:15:8d:00:01:23:45:67"
Z2M_HEX = "0x00158d0001234567"


def zha_leak(
    hass: HomeAssistant, ieee: str = ZHA_IEEE, name: str = "Water leak detector"
) -> str:
    """A ZHA leak sensor (unique id and device keyed by its IEEE address)."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", ieee)}, name=name
    )
    return (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "zha",
            f"{ieee}-1-1280",
            device_id=device.id,
            config_entry=zha,
            original_device_class="moisture",
            suggested_object_id=f"lumi_{ieee.replace(':', '')}_ias_zone",
        )
        .entity_id
    )


def z2m_leak(
    hass: HomeAssistant, hexid: str = Z2M_HEX, name: str = "Water leak 2", **kw: Any
) -> str:
    """The same device paired in Zigbee2MQTT (MQTT entities, 0x… address)."""
    mqtt = MockConfigEntry(domain="mqtt")
    mqtt.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mqtt.entry_id,
        identifiers={("mqtt", f"zigbee2mqtt_{hexid}")},
        name=name,
        **kw,
    )
    entity_id = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "mqtt",
            f"{hexid}_water_leak_zigbee2mqtt",
            device_id=device.id,
            original_device_class="moisture",
            suggested_object_id=f"{name.lower().replace(' ', '_')}_water_leak",
        )
        .entity_id
    )
    hass.states.async_set(entity_id, "off", {"device_class": "moisture"})
    return entity_id


async def test_hardware_ids_and_names(hass: HomeAssistant) -> None:
    """ZHA and Zigbee2MQTT spell the same IEEE address differently; MACs too."""
    assert hardware_ids(ZHA_IEEE + "-1-1280", None, "") == {"ieee:00158d0001234567"}
    assert hardware_ids(f"zigbee2mqtt_{Z2M_HEX}") == {"ieee:00158d0001234567"}
    assert hardware_ids("aa:bb:cc:dd:ee:ff") == {"mac:aabbccddeeff"}
    assert humanize("binary_sensor.lumi_lumi_sensor_wleak") == "Lumi lumi sensor wleak"
    assert humanize("weird") == "weird"
    assert safety_kind({"device_class": "moisture"}) == "leak"
    assert safety_kind({"device_class": "carbon_monoxide"}) == "smoke"
    assert safety_kind({"device_class": "door"}) is None
    assert safety_kind(None) is None
    # The name a person knows: live, remembered, device, then from the id.
    assert display_name(hass, "sensor.x_y", None) == "X y"
    assert display_name(hass, "sensor.x_y", {"name": "Kitchen"}) == "Kitchen"
    assert display_name(hass, "sensor.x_y", {"device_name": "Plug"}) == "Plug"
    hass.states.async_set("sensor.x_y", "1", {"friendly_name": "Live"})
    assert display_name(hass, "sensor.x_y", {"name": "Kitchen"}) == "Live"


async def test_status_and_snapshot(
    hass: HomeAssistant, area_registry: ar.AreaRegistry
) -> None:
    """Present, can't report, turned off, gone; a snapshot keeps what it was."""
    entity_id = zha_leak(hass)
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    assert entry is not None
    assert entry.device_id
    kitchen = area_registry.async_create("Kitchen")
    dr.async_get(hass).async_update_device(entry.device_id, area_id=kitchen.id)
    assert sensor_status(hass, entity_id) == UNAVAILABLE  # no state yet
    hass.states.async_set(entity_id, "off", {"friendly_name": "Bathroom leak"})
    assert sensor_status(hass, entity_id) == PRESENT
    snap = snapshot(hass, entity_id)
    assert snap is not None
    assert snap["name"] == "Bathroom leak"
    assert snap["device_name"] == "Water leak detector"
    assert snap["area"] == "Kitchen"
    assert snap["platform"] == "zha"
    assert snap["device_class"] == "moisture"
    assert snap["hardware"] == ["ieee:00158d0001234567"]
    hass.states.async_set(entity_id, "unavailable")
    assert sensor_status(hass, entity_id) == UNAVAILABLE
    registry.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    assert sensor_status(hass, entity_id) == DISABLED
    assert sensor_status(hass, "binary_sensor.never") == GONE
    assert snapshot(hass, "binary_sensor.never") is None
    # A state without a registry entry (YAML): only the basics.
    hass.states.async_set("sensor.yaml_one", "3")
    assert snapshot(hass, "sensor.yaml_one") == {"domain": "sensor"}


async def test_candidates_rank_the_same_device_first(hass: HomeAssistant) -> None:
    """ZHA → Zigbee2MQTT: the same IEEE wins; names, new and area count too."""
    old = zha_leak(hass)
    hass.states.async_set(old, "off", {"friendly_name": "Water leak detector"})
    snap = snapshot(hass, old)
    er.async_get(hass).async_remove(old)
    hass.states.async_remove(old)
    same = z2m_leak(hass)
    other = z2m_leak(hass, "0x00158d00099999999"[:18], name="Water leak detector")
    door = er.async_get(hass).async_get_or_create(
        "binary_sensor", "mqtt", "door1", original_device_class="door"
    )
    found = candidates(hass, snap, old)
    assert found[0].entity_id == same
    assert found[0].strong
    assert found[0].reason == "same_device"
    assert found[0].as_dict()["integration"] == "mqtt"
    assert {c.entity_id for c in found} == {same, other}
    assert door.entity_id not in {c.entity_id for c in found}
    assert next(c for c in found if c.entity_id == other).reason == "similar_name"
    # Unknown class: anything of the domain; nothing known: the new ones.
    loose = candidates(hass, {"domain": "binary_sensor"}, "binary_sensor.x")
    assert door.entity_id in {c.entity_id for c in loose}
    assert {c.reason for c in loose} <= {"new", "similar_name", "same_kind"}
    assert candidates(hass, None, "binary_sensor.x", exclude=[same, other], limit=1)


async def test_renamed_and_integration_down(hass: HomeAssistant) -> None:
    """Same platform + unique id under a new id; an integration not running."""
    entity_id = zha_leak(hass)
    snap = {
        "domain": "binary_sensor",
        "platform": "zha",
        "unique_id": f"{ZHA_IEEE}-1-1280",
    }
    assert renamed_to(hass, snap) == entity_id
    assert renamed_to(hass, {"domain": "binary_sensor"}) is None
    assert renamed_to(hass, None) is None
    # ZHA's entry isn't loaded: it's the one to blame.
    assert integration_down(hass, entity_id) == "zha"
    assert integration_down(hass, "binary_sensor.unknown") is None
    # Zigbee2MQTT: MQTT runs, the bridge is offline.
    mqtt = MockConfigEntry(domain="mqtt")
    mqtt.add_to_hass(hass)
    mqtt.mock_state(hass, ConfigEntryState.LOADED)
    devices = dr.async_get(hass)
    bridge = devices.async_get_or_create(
        config_entry_id=mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_bridge_0x00124b0012345678")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name="Zigbee2MQTT Bridge",
    )
    conn = er.async_get(hass).async_get_or_create(
        "binary_sensor",
        "mqtt",
        "bridge_0x00124b0012345678_connection_state_zigbee2mqtt",
        device_id=bridge.id,
        config_entry=mqtt,
        original_device_class="connectivity",
    )
    hass.states.async_set(conn.entity_id, "off")
    leak_device = devices.async_get_or_create(
        config_entry_id=mqtt.entry_id,
        identifiers={("mqtt", f"zigbee2mqtt_{Z2M_HEX}")},
        name="Leak",
        via_device_id=bridge.id,
    )
    leak = er.async_get(hass).async_get_or_create(
        "binary_sensor", "mqtt", "leak_z2m", device_id=leak_device.id, config_entry=mqtt
    )
    assert integration_down(hass, leak.entity_id) == "Zigbee2MQTT"
    hass.states.async_set(conn.entity_id, "on")
    assert integration_down(hass, leak.entity_id) is None
    plain = er.async_get(hass).async_get_or_create(
        "binary_sensor", "mqtt", "plain", config_entry=mqtt
    )
    assert integration_down(hass, plain.entity_id) is None
    lonely_device = devices.async_get_or_create(
        config_entry_id=mqtt.entry_id, identifiers={("mqtt", "lonely")}
    )
    lonely = er.async_get(hass).async_get_or_create(
        "binary_sensor", "mqtt", "lonely", device_id=lonely_device.id, config_entry=mqtt
    )
    assert integration_down(hass, lonely.entity_id) is None


async def test_memory_survives_and_forgets(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Snapshots and clocks are kept; damage reads as nothing; removal deletes."""
    memory = SensorMemory(hass, "e1")
    await memory.async_load()
    hass.states.async_set("sensor.t", "1", {"friendly_name": "T"})
    memory.remember(hass, ["sensor.t", "sensor.gone"])
    memory.remember(hass, ["sensor.t"])  # unchanged: no save
    now = dt_util.utcnow()
    memory.set_gone_clock("watch_a", {"sensor.gone": now})
    memory.set_gone_clock("watch_a", {"sensor.gone": now})
    memory.notified = {"watch_a|sensor.gone", "watch_b|x"}
    memory.rules = {"watch_a": "warning", "watch_b": "critical"}
    assert memory.gone_clock("watch_a") == {"sensor.gone": now}
    memory.forget(["sensor.t"], ["watch_a"])
    assert set(memory.snapshots) == {"sensor.t"}
    assert memory.notified == {"watch_a|sensor.gone"}
    assert memory.rules == {"watch_a": "warning"}
    memory.forget(["sensor.t"], ["watch_a"])  # nothing to drop
    memory.set_gone_clock("watch_a", {})
    assert memory.gone_clock("watch_a") == {}
    await hass.async_block_till_done()
    hass_storage["watchfor.e2.sensors"] = {
        "version": 1,
        "key": "watchfor.e2.sensors",
        "data": {
            "snapshots": {"sensor.a": {"name": "A"}, "bad": 3},
            "gone": {"watch_a": {"sensor.a": "2026-12-13T10:00:00+00:00", "x": "?"}},
            "notified": ["watch_a|sensor.a"],
            "rules": {"watch_a": "warning"},
        },
    }
    loaded = SensorMemory(hass, "e2")
    await loaded.async_load()
    await loaded.async_load()  # once
    assert loaded.snapshots == {"sensor.a": {"name": "A"}}
    assert list(loaded.gone_clock("watch_a")) == ["sensor.a"]
    assert loaded.notified == {"watch_a|sensor.a"}
    hass_storage["watchfor.e3.sensors"] = {
        "version": 1,
        "key": "watchfor.e3.sensors",
        "data": "junk",
    }
    junk = SensorMemory(hass, "e3")
    await junk.async_load()
    assert junk.snapshots == {}
    # Memory only (no entry): never saved.
    SensorMemory(hass, None).save()
    await SensorMemory(hass, None).async_load()
    await SensorMemory(hass, None).async_remove()
    # One per entry while Home Assistant runs; removal deletes it.
    assert shared_memory(hass, "e4") is shared_memory(hass, "e4")
    await async_remove_shared_memory(hass, "e4")
    await async_remove_shared_memory(hass, "e5")
    assert "watchfor.e4.sensors" not in hass_storage


def _options(*watches: dict[str, Any]) -> dict[str, Any]:
    return {"other": 1, CONF_WATCHES: list(watches)}


async def test_apply_fixes() -> None:
    """Replace, remove, wait; a watch left with nothing waits for a sensor."""
    base = {
        "id": "a",
        "name": "Leak",
        "target": {"entity_id": ["binary_sensor.old", "binary_sensor.other"]},
    }
    other = {"id": "b", "name": "Door", "target": {"entity_id": "binary_sensor.door"}}
    options, done = apply_fixes(
        _options(base, other),
        [Fix("watch_a", "binary_sensor.old", REPLACE, "binary_sensor.new")],
    )
    watch = options[CONF_WATCHES][0]
    assert watch["target"]["entity_id"] == ["binary_sensor.new", "binary_sensor.other"]
    assert watch["waiting"] is False
    assert "waiting_since" not in watch
    assert options[CONF_WATCHES][1] == other
    assert done == ["Leak: binary_sensor.old → binary_sensor.new"]
    # Replacing two gone sensors with the same one: once.
    options, _ = apply_fixes(
        _options(base),
        [
            Fix("watch_a", "binary_sensor.old", REPLACE, "binary_sensor.other"),
            Fix("watch_a", "binary_sensor.waited", REPLACE, "binary_sensor.extra"),
        ],
    )
    assert options[CONF_WATCHES][0]["target"]["entity_id"] == [
        "binary_sensor.other",
        "binary_sensor.extra",
    ]
    options, done = apply_fixes(
        _options(base),
        [
            Fix("watch_a", "binary_sensor.old", REMOVE),
            Fix("watch_a", "binary_sensor.other", WAIT, snapshot={"name": "Other"}),
        ],
    )
    watch = options[CONF_WATCHES][0]
    assert "entity_id" not in watch["target"]
    assert watch["waiting"] is True
    assert watch["waiting_since"]
    assert watch["waiting_for"] == [
        {"name": "Other", "entity_id": "binary_sensor.other"}
    ]
    assert done[0].endswith("removed")
    assert "waits for a sensor" in done[1]
    # A device target is still something to watch: not waiting.
    with_device = {
        **base,
        "target": {"entity_id": ["binary_sensor.old"], "device_id": ["d"]},
    }
    options, _ = apply_fixes(
        _options(with_device), [Fix("watch_a", "binary_sensor.old", REMOVE)]
    )
    assert options[CONF_WATCHES][0]["waiting"] is False
    # Picking a sensor for a waiting watch: it checks again.
    waiting = {
        "id": "a",
        "name": "Leak",
        "target": {},
        "waiting": True,
        "waiting_since": "x",
        "waiting_for": [{"entity_id": "binary_sensor.old"}],
    }
    options, _ = apply_fixes(
        _options(waiting),
        [Fix("watch_a", "binary_sensor.old", REPLACE, "binary_sensor.new")],
    )
    watch = options[CONF_WATCHES][0]
    assert watch["target"] == {"entity_id": ["binary_sensor.new"]}
    assert watch["waiting"] is False
    assert "waiting_for" not in watch
    assert "waiting_since" not in watch
    # Still waiting stays waiting since when it started.
    options, _ = apply_fixes(
        _options(waiting), [Fix("watch_a", "binary_sensor.x", REMOVE)]
    )
    assert options[CONF_WATCHES][0]["waiting_since"] == "x"


async def test_follow_renames_and_save(hass: HomeAssistant) -> None:
    """Renamed ids are followed in every watch; saving reloads only on change."""
    options, done = follow_renames(
        _options(
            {"id": "a", "name": "Leak", "target": {"entity_id": ["b.old", "b.keep"]}},
            {"id": "b", "name": "Door", "target": {}},
        ),
        {"b.old": "b.new"},
    )
    assert options[CONF_WATCHES][0]["target"]["entity_id"] == ["b.new", "b.keep"]
    assert done == ["Leak: b.old → b.new"]
    entry = MockConfigEntry(domain="watchfor", options={"x": 1})
    entry.add_to_hass(hass)
    assert not async_save(hass, entry, {"x": 1}, [], who="t")
    assert not async_save(hass, entry, {"x": 1}, ["x"], who="t")
    assert async_save(hass, entry, {"x": 2}, ["x"], who="t")
    assert entry.options == {"x": 2}
    await hass.async_block_till_done()


async def test_gone_since_is_kept_across_restarts_of_the_clock() -> None:
    """A clock older than the grace counts at once (a restart doesn't restart it)."""
    assert (
        timedelta(minutes=15)
        == __import__(
            "custom_components.watchfor.sensors", fromlist=["GONE_GRACE"]
        ).GONE_GRACE
    )
