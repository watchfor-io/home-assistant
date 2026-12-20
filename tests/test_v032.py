"""0.3.2: "Ignore" on device health lines - snoozes, TVs and speakers, undo."""

from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.watches import DeviceHealthEvaluator, media_hint

from .conftest import MockClient, entry_options, make_config_entry, setup_entry


@pytest.fixture
def zha(hass: HomeAssistant) -> Generator[MockConfigEntry]:
    entry = MockConfigEntry(domain="zha")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    yield entry
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def _device(
    hass: HomeAssistant, entry: MockConfigEntry, name: str, **kw: Any
) -> dr.DeviceEntry:
    return dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("zha", name)}, name=name, **kw
    )


def _entity(
    hass: HomeAssistant, domain: str, uid: str, device: dr.DeviceEntry, **kw: Any
) -> str:
    return (
        er.async_get(hass)
        .async_get_or_create(
            domain, kw.pop("platform", "zha"), uid, device_id=device.id, **kw
        )
        .entity_id
    )


def _dev(**kw: Any) -> dr.DeviceEntry:
    return dr.DeviceEntry(config_entry_id="e", **kw)


def test_media_hint() -> None:
    """TVs, speakers and consoles by entities, model, maker, name or integration."""

    class Dev:
        def __init__(self, **kw: Any) -> None:
            self.name = kw.get("name")
            self.name_by_user = None
            self.model = kw.get("model")
            self.manufacturer = kw.get("manufacturer")

    # A child device has no model or maker: only its name counts.
    child = Dev(name="Living room", model="Bravia")
    assert media_hint(child, ["media_player.tv"], "dlna_dmr") is None  # type: ignore[arg-type]
    real = _dev(name="Samsung Q77AA 75 TV")
    assert media_hint(real, ["media_player.tv", "remote.tv"], "dlna_dmr") == "tv"
    assert (
        media_hint(
            _dev(name="Living room", model="Sonos Arc"),
            ["media_player.a", "number.bass"],
            "x",
        )
        == "speaker"
    )
    assert media_hint(_dev(name="X"), ["media_player.x"], "xbox") == "console"
    assert media_hint(_dev(name="X"), ["media_player.x"], "webostv") == "tv"
    # A media player alone says nothing; nor does a TV with a light.
    assert media_hint(_dev(name="Kitchen"), ["media_player.k"], "cast") is None
    assert media_hint(_dev(name="TV"), ["light.l", "media_player.t"], "x") is None
    assert media_hint(_dev(name="TV"), ["sensor.s"], "x") is None
    assert media_hint(None, ["media_player.t"], "samsungtv") == "tv"
    # A remote alone: an IR blaster's "TV remote" is not a TV; a TV's remote is.
    assert media_hint(_dev(name="TV remote"), ["remote.ir"], "broadlink") is None
    assert (
        media_hint(_dev(name="Living room"), ["remote.lr"], "androidtv_remote") == "tv"
    )
    assert media_hint(_dev(name="Kitchen"), ["remote.k"], "cast") is None


async def test_snoozes_and_media(
    hass: HomeAssistant,
    zha: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Snoozed devices and batteries re-arm on their own; TVs can be left out."""
    tv = _device(hass, zha, "Samsung Q77AA 75 TV")
    tv_player = _entity(hass, "media_player", "tv", tv)
    plug = _device(hass, zha, "Plug")
    plug_switch = _entity(hass, "switch", "plug", plug)
    lamp = _device(hass, zha, "Lamp")
    battery = _entity(hass, "sensor", "bat", lamp, original_device_class="battery")
    lamp_light = _entity(hass, "light", "lamp", lamp)
    for entity_id in (tv_player, plug_switch):
        hass.states.async_set(entity_id, "unavailable")
    hass.states.async_set(lamp_light, "on")
    hass.states.async_set(battery, "12")
    later = dt_util.utcnow() + timedelta(hours=1)

    # By default (0.3.3) the TV is listed but not counted.
    default = DeviceHealthEvaluator(hass, "device_health", "x", {})
    result = default.evaluate(later)
    assert result.problems == 2
    assert [k for _, _, k in default.media_left_out] == ["tv"]
    quiet = next(i for i in result.items if i.name == "Samsung Q77AA 75 TV")
    assert (quiet.ok, quiet.quiet, quiet.hint) == (True, True, "tv")
    plain = DeviceHealthEvaluator(
        hass, "device_health", "x", {"ignore_media_devices": False}
    )
    assert plain.integration_devices == {"zha": 3}
    result = plain.evaluate(later)
    assert result.problems == 3
    tv_item = next(i for i in result.items if i.name == "Samsung Q77AA 75 TV")
    assert tv_item.hint == "tv"
    assert tv_item.integration == "zha"
    assert plain.integration_devices == {"zha": 3}

    options = {
        "snoozed_devices": {plug.id: "until_online"},
        "snoozed_batteries": {battery: "until_replaced"},
        "ignore_media_devices": True,
    }
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", options)
    assert evaluator.evaluate(later).ok is True

    # Back, but not for 5 minutes yet; a battery only a little above 20 %.
    freezer.move_to(later)
    hass.states.async_set(plug_switch, "on")
    hass.states.async_set(battery, "25")
    assert evaluator.evaluate(later + timedelta(minutes=4)).ok is True
    assert evaluator.rearmed_devices == set()
    assert evaluator.rearmed_batteries == set()
    # Back for 5 minutes, and a new battery: checked again.
    hass.states.async_set(battery, "100")
    assert evaluator.evaluate(later + timedelta(minutes=5)).ok is True
    assert evaluator.rearmed_devices == {plug.id}
    assert evaluator.rearmed_batteries == {battery}
    hass.states.async_set(plug_switch, "unavailable")
    hass.states.async_set(battery, "10")
    result = evaluator.evaluate(later + timedelta(hours=1))
    assert result.problems == 2  # the plug and the battery; the TV stays left out

    # A binary battery is replaced once it no longer says "low".
    low = _entity(
        hass, "binary_sensor", "bat_bin", lamp, original_device_class="battery"
    )
    hass.states.async_set(low, "on")
    binary = DeviceHealthEvaluator(
        hass, "device_health", "x", {"snoozed_batteries": {low: "until_replaced"}}
    )
    binary.evaluate(later)
    assert binary.rearmed_batteries == set()
    hass.states.async_set(low, "off")
    binary.evaluate(later + timedelta(hours=1))
    assert binary.rearmed_batteries == set()  # not for 2 hours yet
    binary.evaluate(later + timedelta(hours=2))
    assert binary.rearmed_batteries == {low}
    # Not a number: still snoozed.
    hass.states.async_set(battery, "n/a")
    odd = DeviceHealthEvaluator(
        hass, "device_health", "x", {"snoozed_batteries": {battery: "until_replaced"}}
    )
    odd.evaluate(later)
    assert odd.rearmed_batteries == set()


async def test_rearm_updates_the_options_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    zha: MockConfigEntry,
) -> None:
    """Device health drops a met snooze from the options itself, without a reload."""
    plug = _device(hass, zha, "Plug")
    plug_switch = _entity(hass, "switch", "plug", plug)
    lamp = _device(hass, zha, "Lamp")
    other = _device(hass, zha, "Other")
    battery = _entity(hass, "sensor", "bat", lamp, original_device_class="battery")
    hass.states.async_set(plug_switch, "on")
    hass.states.async_set(battery, "90")
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                snoozed_devices={plug.id: "until_online", other.id: "until_online"},
                snoozed_batteries={battery: "until_replaced"},
            )
        ),
    )
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["device_health"]
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        await manager._evaluate(runner)  # states are fresh: nothing yet
        assert entry.options["snoozed_devices"] == {
            plug.id: "until_online",
            other.id: "until_online",
        }
        evaluator = runner.evaluator
        assert isinstance(evaluator, DeviceHealthEvaluator)
        evaluator.evaluate(dt_util.utcnow() + timedelta(minutes=6))
        manager._rearm(evaluator)
        reload.assert_not_called()
    assert entry.options["snoozed_devices"] == {other.id: "until_online"}
    assert "snoozed_batteries" not in entry.options
    assert manager._held is False
    # Nothing left to drop: no write.
    before = dict(entry.options)
    manager._rearm(evaluator)
    assert dict(entry.options) == before


@pytest.fixture
async def loaded(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    zha: MockConfigEntry,
) -> MockConfigEntry:
    mqtt = MockConfigEntry(domain="mqtt")
    mqtt.add_to_hass(hass)
    mqtt.mock_state(hass, ConfigEntryState.LOADED)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=mqtt.entry_id, identifiers={("mqtt", "m")}, name="M"
    )
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    yield entry  # type: ignore[misc]
    mqtt.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_ignore_through_settings_with_undo(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    zha: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Each Ignore choice is one settings change; the answer carries its undo."""
    tv = _device(hass, zha, "TV")
    battery = "sensor.lamp_battery"
    client = await hass_ws_client(hass)

    async def change(changes: dict[str, Any]) -> dict[str, Any]:
        with patch.object(hass.config_entries, "async_schedule_reload") as reload:
            await client.send_json_auto_id(
                {"type": "watchfor/settings/set", "changes": changes}
            )
            response = await client.receive_json()
        if response["success"] and response["result"]["changed"]:
            reload.assert_called_once()
        return response

    response = await change({"snooze_device": tv.id})
    assert loaded.options["snoozed_devices"] == {tv.id: "until_online"}
    undo = response["result"]["undo"]
    assert undo == {"unsnooze_device": tv.id}
    await change(undo)
    assert "snoozed_devices" not in loaded.options

    response = await change({"snooze_battery": battery})
    assert loaded.options["snoozed_batteries"] == {battery: "until_replaced"}
    assert response["result"]["undo"] == {"unsnooze_battery": battery}
    await change({"unsnooze_battery": battery})
    assert "snoozed_batteries" not in loaded.options
    await change({"snooze_device": tv.id})
    response = await change({"snooze_device": "nope"})
    assert response["error"]["code"] == "not_found"
    await change({"unsnooze_device": tv.id})
    assert "snoozed_devices" not in loaded.options
    other = _device(hass, zha, "Other")
    await change({"snooze_device": tv.id})
    await change({"snooze_device": other.id})
    await change({"unsnooze_device": tv.id})
    assert loaded.options["snoozed_devices"] == {other.id: "until_online"}
    await change({"unsnooze_device": other.id})

    # Undo is a delta: an older Undo leaves a later Ignore alone.
    first = (await change({"exclude_device": tv.id}))["result"]["undo"]
    assert first == {"include_device": tv.id}
    await change({"exclude_device": other.id})
    await change(first)
    assert loaded.options["exclude_devices"] == [other.id]
    # Already excluded: nothing to undo.
    assert (await change({"exclude_device": other.id}))["result"]["undo"] is None
    # Taken back in the settings meanwhile: an old Undo doesn't put it back.
    stale = (await change({"exclude_entity": battery}))["result"]["undo"]
    assert stale == {"include_entity": battery}
    await change({"include_device": other.id})
    await change({"exclude_device": other.id})
    old = {"include_device": tv.id}  # tv was already taken back above
    await change(old)
    assert loaded.options["exclude_devices"] == [other.id]
    await change(stale)
    assert battery not in loaded.options["exclude_entities"]

    # The case from the review: C excluded earlier, D ignored, C taken back
    # in the settings - D's Undo must not exclude C again.
    await change({"include_device": other.id})
    await change({"exclude_device": tv.id})  # C
    undo_d = (await change({"exclude_device": other.id}))["result"]["undo"]  # D
    await change({"include_device": tv.id})  # C back in the settings
    await change(undo_d)
    assert not loaded.options.get("exclude_devices")

    # Scalars: compare-and-swap.
    response = await change(
        {
            "battery_threshold": 10,
            "ignore_media_devices": True,
            "unavailable_minutes": 30,
        }
    )
    assert response["result"]["undo"] == {
        "restore_if": {
            "battery_threshold": {"expect": 10, "value": None},
            "ignore_media_devices": {"expect": True, "value": None},
            "unavailable_minutes": {"expect": 30, "value": None},
        }
    }
    below_10 = response["result"]["undo"]
    below_5 = (await change({"battery_threshold": 5}))["result"]["undo"]
    assert below_5 == {"restore_if": {"battery_threshold": {"expect": 5, "value": 10}}}
    # The first one's Undo: the threshold has changed since - it stays 5.
    response = await change(
        {
            "restore_if": {
                "battery_threshold": below_10["restore_if"]["battery_threshold"]
            }
        }
    )
    assert response["result"]["skipped"] == ["battery_threshold"]
    assert loaded.options["battery_threshold"] == 5
    await change(below_5)
    assert loaded.options["battery_threshold"] == 10
    await change({"restore_if": {"battery_threshold": {"expect": 10, "value": None}}})
    assert "battery_threshold" not in loaded.options
    assert loaded.options["unavailable_minutes"] == 30

    # "Stop checking all MQTT devices": unticked, its batteries with it; the
    # Undo ticks both again.
    response = await change({"exclude_device_integration": "mqtt"})
    assert "mqtt" in loaded.options["device_integrations_excluded"]
    assert "mqtt" in loaded.options["battery_integrations_excluded"]
    undo = response["result"]["undo"]
    assert undo == {
        "include_device_integration": "mqtt",
        "include_battery_integration": "mqtt",
    }
    await change(undo)
    assert "mqtt" not in (loaded.options.get("device_integrations_excluded") or [])
    assert "mqtt" not in (loaded.options.get("battery_integrations_excluded") or [])
    # Batteries already left out: the Undo ticks only the devices.
    await change(
        {"battery_integrations": ["zha"], "device_integrations": ["mqtt", "zha"]}
    )
    undo = (await change({"exclude_device_integration": "mqtt"}))["result"]["undo"]
    assert undo == {"include_device_integration": "mqtt"}
    await change(undo)
    assert "mqtt" not in (loaded.options.get("device_integrations_excluded") or [])
    assert "mqtt" in loaded.options["battery_integrations_excluded"]
    response = await change({"exclude_device_integration": "unknown_domain"})
    assert response["error"]["code"] == "invalid_format"

    # The settings dialog lists the snoozes with their names.
    await change({"snooze_device": tv.id, "snooze_battery": battery})
    await client.send_json_auto_id({"type": "watchfor/settings/get"})
    health = (await client.receive_json())["result"]["device_health"]
    assert health["snoozed"] == [
        {"kind": "device", "id": tv.id, "name": "TV", "until": "until_online"},
        {"kind": "battery", "id": battery, "name": battery, "until": "until_replaced"},
    ]
    assert health["ignore_media"] is True
    assert health["unavailable_minutes"] == 30


async def test_ignore_facts_in_the_payload(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    zha: MockConfigEntry,
) -> None:
    """Device health tells the card what Ignore can offer."""
    plug = _device(hass, zha, "Plug")
    plug_switch = _entity(hass, "switch", "plug", plug)
    lamp = _device(hass, zha, "Lamp")
    _entity(hass, "light", "lamp", lamp)
    hass.states.async_set(plug_switch, "unavailable")
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                exclude_devices=[_device(hass, zha, "Spare").id],
                exclude_entities=["sensor.b"],
                snoozed_batteries={"sensor.c": "until_replaced"},
                ignore_media_devices=True,
                unavailable_minutes=1,
            )
        ),
    )
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["device_health"]
    assert runner.evaluator is not None
    runner.result = runner.evaluator.evaluate(dt_util.utcnow() + timedelta(hours=1))
    watch = next(w for w in manager.watches_payload() if w["id"] == "device_health")
    # Left out by hand; the switch leaves nothing out here (0.4.5: apart).
    assert watch["ignored"] == 3
    assert watch["not_counted"] == 0
    assert watch["battery_threshold"] == 20
    assert watch["integrations"] == {"zha": {"name": "zha", "devices": 2}}
    item = watch["items"][0]
    assert item["integration"] == "zha"
    assert item["device_id"] == plug.id


async def test_memory_across_restarts(
    hass: HomeAssistant,
    zha: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    """Battery levels and when updates showed up survive a restart."""
    from pytest_homeassistant.common import async_fire_time_changed  # noqa: PLC0415

    from custom_components.watchfor.watches import (  # noqa: PLC0415
        Memory,
        SystemHealthEvaluator,
        async_remove_memory,
        memory_key,
    )

    lamp = _device(hass, zha, "Lamp")
    battery = _entity(hass, "sensor", "bat", lamp, original_device_class="battery")
    hass.states.async_set(battery, "12")
    hass.states.async_set("update.core", "on", {"latest_version": "2027.1.0"})
    key = memory_key("entry1", "device_health")
    before = DeviceHealthEvaluator(hass, "device_health", "x", {})
    before.memory = Memory(hass, key)
    await before.memory.async_load()
    start = dt_util.utcnow()
    assert before.evaluate(start).problems == 1
    system = SystemHealthEvaluator(hass, "system_health", "x", {})
    system.memory = Memory(hass, memory_key("entry1", "system_health"))
    await system.memory.async_load()
    system.evaluate(start)
    freezer.tick(61)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass_storage[key]["data"]["batteries"][battery][0] == 12.0

    # Restarted: the sensor hasn't reported yet, the update looks brand new.
    freezer.move_to(start + timedelta(days=15))
    hass.states.async_set(battery, "unknown")
    hass.states.async_set("update.core", "off")
    hass.states.async_set("update.core", "on", {"latest_version": "2027.1.0"})
    after = DeviceHealthEvaluator(hass, "device_health", "x", {})
    after.memory = Memory(hass, key)
    await after.memory.async_load()
    result = after.evaluate(start + timedelta(days=1))
    assert result.problems == 1
    assert "12" in result.reason
    # A week later the last known level is too old to stand in.
    assert after.evaluate(start + timedelta(days=8)).ok is True
    system_after = SystemHealthEvaluator(hass, "system_health", "x", {})
    system_after.memory = Memory(hass, memory_key("entry1", "system_health"))
    await system_after.memory.async_load()
    result = system_after.evaluate(start + timedelta(days=15))
    assert result.ok is False
    assert result.reason.startswith("Updates waiting for more than 14 days")
    # Installed: forgotten.
    hass.states.async_set("update.core", "off")
    system_after.evaluate(start + timedelta(days=15))
    assert system_after.memory.data["updates"] == {}

    await async_remove_memory(hass, "entry1")
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_memory_shapes_and_pruning(
    hass: HomeAssistant,
    zha: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    """A damaged memory file reads as nothing; stale levels are forgotten."""
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        Memory,
        SystemHealthEvaluator,
        memory_key,
    )

    now = dt_util.utcnow()
    iso = now.isoformat()
    lamp = _device(hass, zha, "Lamp")
    battery = _entity(
        hass, "sensor", "bat", lamp, original_device_class="battery", config_entry=zha
    )
    hass.states.async_set(battery, "60")
    health_key = memory_key("e2", "device_health")
    hass_storage[health_key] = {
        "version": 1,
        "key": health_key,
        "data": {
            "batteries": {
                battery: [55, iso],
                "sensor.gone": [10, iso],
                "sensor.text": "low",
                "sensor.flag": [True, iso],
                "sensor.when": [10, "yesterday"],
            },
            "loaded": {"old_entry": iso, "bad": 5, "when": "yesterday", 3: iso},
            # 0.6.5: since when an integration fails (the same shape).
            "failing": {"old_entry": iso, "bad": None},
            # 0.7.1 review: since when a Zigbee coordinator has been down.
            "down_since": {"zha:old": iso, "bad": 5, "when": "yesterday", 3: iso},
            # 0.7.2 review (round 4): a ZHA it reported down (the same shape).
            "zha_down": {"zha:gone": iso, "bad": 5, 3: iso},
            # 0.7.1 review: a binary battery's last state ("on" or "off").
            "binary": {
                "binary_sensor.low": ["on", iso],
                "binary_sensor.word": ["low", iso],
                "binary_sensor.when": ["off", "yesterday"],
                "binary_sensor.short": ["on"],
                "binary_sensor.text": "on",
                3: ["on", iso],
            },
        },
    }
    system_key = memory_key("e2", "system_health")
    hass_storage[system_key] = {
        "version": 1,
        "key": system_key,
        "data": ["not", "a", "dict"],
    }

    health = DeviceHealthEvaluator(hass, "device_health", "x", {})
    health.memory = Memory(hass, health_key)
    await health.async_start(lambda: None)
    assert health.memory.data == {
        "loaded": {"old_entry": iso},
        "failing": {"old_entry": iso},
        "batteries": {battery: [55.0, iso], "sensor.gone": [10.0, iso]},
        "down_since": {"zha:old": iso},
        "zha_down": {"zha:gone": iso},
        "binary": {"binary_sensor.low": ["on", iso]},
    }
    # Evaluated: the live level is remembered, a battery no longer watched goes;
    # so does an integration no longer watched, and ZHA (running) is stamped.
    health.evaluate(now)
    assert set(health.memory.data["batteries"]) == {battery}
    assert health.memory.data["binary"] == {}
    # ZHA runs; a coordinator no longer there is forgotten.
    assert health.memory.data["down_since"] == {}
    assert health.memory.data["zha_down"] == {}
    assert health.memory.data["batteries"][battery][0] == 60.0
    assert health.memory.data["loaded"] == {zha.entry_id: iso}
    assert health.memory.data["failing"] == {}
    health.stop()

    system = SystemHealthEvaluator(hass, "system_health", "x", {})
    system.memory = Memory(hass, system_key)
    await system.async_start(lambda: None)
    assert system.memory.data == {"updates": {}}
    hass_storage[system_key]["data"] = {
        "updates": {
            "update.a": {"version": "1", "since": iso},
            "update.b": {"version": 2, "since": iso},
            "update.c": "x",
        }
    }
    await system.memory.async_load()
    assert system._clean_memory(system.memory.data) == {
        "updates": {"update.a": {"version": "1", "since": iso}}
    }
    system.stop()

    # A level older than a week is forgotten even while the battery is watched.
    hass.states.async_set(battery, "unknown")
    old = DeviceHealthEvaluator(hass, "device_health", "x", {})
    old.memory.data = {"batteries": {battery: [5.0, iso]}}
    old.evaluate(now + timedelta(days=8))
    assert old.memory.data["batteries"] == {}
