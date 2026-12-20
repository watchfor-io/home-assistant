"""0.7.2 review: the Zigbee hold ends honestly, speaks only on a real report, keeps true clocks.

- At the week's cap the hold ends: each sensor is judged as any that can't
  report, its coordinator named. A held alarm stands (never OK, single or
  mixed); one not in alarm can't report at once, since it went.
- Device health lets watches hold only for a coordinator it says: one of its
  devices behind it, not one of another device of the same integration.
- A hold let go for any reason but its coordinator coming back keeps the
  sensor's clock (never a fresh 15 minutes, never a wrong "since").
- ZHA is down since it was last seen running.
- Coordinators are told apart by key, never by name.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import (
    CONF_EXCLUDE_CONFIG_ENTRIES,
    CONF_EXCLUDE_DEVICES,
    CONF_SNOOZED_DEVICES,
)
from custom_components.watchfor.watches import (
    HELD_MAX,
    KIND_COORDINATOR,
    PENDING_ZIGBEE_AWAY,
    CustomEvaluator,
    DeviceHealthEvaluator,
    WatchSpec,
)
from custom_components.watchfor.zigbee import (
    ZHA_RAN,
    async_find_coordinators,
    coordinator_status,
    zha_ran,
)

from .conftest import NOW, MockClient
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at
from .test_v072_zha_hold import zha_sensor
from .test_v072_zigbee_hold import (
    KEYS,
    away,
    checks,
    hold_entry,
    online,
    row,
    sensors,
)
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

MOISTURE = {"device_class": "moisture"}


def other_leak(hass: HomeAssistant) -> str:
    """A leak sensor on Wi-Fi (no Zigbee coordinator), dry."""
    entity_id = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "fake",
            "kitchen_leak",
            original_device_class="moisture",
            suggested_object_id="kitchen_leak",
        )
        .entity_id
    )
    hass.states.async_set(entity_id, "off", MOISTURE)
    return entity_id


def leak_watch(*entity_ids: str) -> WatchSpec:
    """A leak watch of these sensors."""
    return WatchSpec.from_dict(
        {
            "id": "leaks",
            "name": "Leaks",
            "target": {"entity_id": list(entity_ids)},
            "condition": "state_is",
            "value": "on",
        }
    )


def fridge_watch(entity_id: str) -> WatchSpec:
    """A fridge too warm watch."""
    return WatchSpec.from_dict(
        {
            "id": "fridge1",
            "name": "Fridge",
            "target": {"entity_id": [entity_id]},
            "condition": "above",
            "value": "8",
        }
    )


async def watching(
    hass: HomeAssistant, spec: WatchSpec, *, reported: bool = True
) -> CustomEvaluator:
    """A started watch; the coordinator's outage reported (or not)."""
    evaluator = CustomEvaluator(hass, spec)
    evaluator.coordinator_reported = lambda _: reported
    await evaluator.async_start(lambda: None)
    return evaluator


def zha_seen(hass: HomeAssistant) -> None:
    """A watch that reports ZHA looks at it (each minute, in Home Assistant)."""
    for coordinator in async_find_coordinators(hass):
        coordinator_status(hass, coordinator)


# ---------------------------------------------------------------- the cap


async def test_a_mixed_watch_keeps_a_wet_sensor_past_the_week(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """Wet behind the bridge, a dry Wi-Fi one beside it: never OK, a week on too, nor a new alarm when back."""
    leak, _ = sensors(hass, z2m)
    other = other_leak(hass)
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(leak, "off", MOISTURE)
    watch = await watching(hass, leak_watch(leak, other))
    assert watch.evaluate(NOW).reason == "2 watched, all OK"
    freezer.move_to(NOW + timedelta(minutes=1))
    hass.states.async_set(leak, "on", MOISTURE)
    wet = watch.evaluate(NOW + timedelta(minutes=2))
    assert (wet.ok, wet.reason) == (False, "Bathroom leak: on")
    began = watch.alarm[leak][0]

    freezer.move_to(NOW + timedelta(minutes=5))
    hass.states.async_set(BRIDGE_ENTITY, "off")
    hass.states.async_set(leak, "unavailable")
    held = watch.evaluate(NOW + timedelta(minutes=30))
    assert held.ok is False
    assert held.reason.endswith("Zigbee2MQTT Bridge offline: sensor not checked")

    for later in (HELD_MAX + timedelta(minutes=1), timedelta(days=30)):
        late = watch.evaluate(NOW + timedelta(minutes=5) + later)
        assert late.ok is False
        assert late.reason.startswith("Bathroom leak: on when last seen")
        assert late.reason.endswith("Zigbee2MQTT isn't running (1 can't report)")
        assert "not checked" not in late.reason
        assert watch.zigbee_held == ()

    freezer.move_to(NOW + timedelta(days=31))
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(leak, "on", MOISTURE)
    back = watch.evaluate(NOW + timedelta(days=31, minutes=1))
    assert (back.ok, back.reason) == (False, "Bathroom leak: on")
    # The same alarm, from when it began: never a new one.
    assert watch.alarm[leak][0] == began
    watch.stop()


async def test_a_dry_and_a_wet_sensor_behind_the_bridge_past_the_week(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """Both behind it: the wet one's alarm stands, the dry one can't report, said apart."""
    leak, _ = sensors(hass, z2m)
    devices = dr.async_get(hass)
    hall = devices.async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_0xhall")},
        name="Hall leak",
        via_device_id=z2m.bridge.id,
    )
    dry = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "mqtt",
            "0xhall_water_leak",
            device_id=hall.id,
            config_entry=z2m.mqtt,
            original_device_class="moisture",
            suggested_object_id="hall_leak",
        )
        .entity_id
    )
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(leak, "off", MOISTURE)
    hass.states.async_set(dry, "off", MOISTURE)
    watch = await watching(hass, leak_watch(leak, dry))
    assert watch.evaluate(NOW).ok is True
    freezer.move_to(NOW + timedelta(minutes=1))
    hass.states.async_set(leak, "on", MOISTURE)
    assert watch.evaluate(NOW + timedelta(minutes=2)).ok is False

    freezer.move_to(NOW + timedelta(minutes=5))
    hass.states.async_set(BRIDGE_ENTITY, "off")
    hass.states.async_set(leak, "unavailable")
    hass.states.async_set(dry, "unavailable")
    held = watch.evaluate(NOW + timedelta(hours=2))
    assert held.ok is False
    assert held.reason.endswith("Zigbee2MQTT Bridge offline: 2 sensors not checked")
    assert watch.hidden == [dry]

    late = watch.evaluate(NOW + timedelta(minutes=5) + HELD_MAX + timedelta(minutes=1))
    assert late.ok is False
    assert late.reason.startswith("Bathroom leak: on when last seen")
    assert "Hall leak: can't report (since" in late.reason
    assert late.reason.endswith("Zigbee2MQTT isn't running (2 can't report)")
    assert (watch.hidden, watch.held, watch.cant_report) == ([], [leak], [dry, leak])
    watch.stop()


async def test_one_sensor_not_in_alarm_can_t_report_past_the_week(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """The fridge behind the bridge a week on: can't report at once, since it went."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    watch = await watching(hass, fridge_watch(fridge))
    assert watch.evaluate(NOW).ok is True
    went = NOW + timedelta(minutes=2)
    freezer.move_to(went)
    away(hass, z2m, leak, fridge)
    held = watch.evaluate(went + HELD_MAX)
    assert (held.ok, held.pending) == (None, PENDING_ZIGBEE_AWAY)
    late = watch.evaluate(went + HELD_MAX + timedelta(minutes=1))
    assert (late.ok, late.cant_only) == (False, True)
    assert late.reason == (
        "Fridge temperature offline. Zigbee2MQTT isn't running (1 can't report)"
    )
    assert watch.unavailable_since[fridge] == went
    # The bridge back, the sensor still away: its clock goes on (no fresh
    # 15 minutes after a week of not checking it).
    freezer.move_to(went + HELD_MAX + timedelta(hours=1))
    hass.states.async_set(BRIDGE_ENTITY, "on")
    back = watch.evaluate(went + HELD_MAX + timedelta(hours=1))
    assert (back.ok, back.cant_only) == (False, True)
    watch.stop()


# -------------------------------------------- a hold ends: the clock goes on


async def test_the_report_turned_off_mid_hold_counts_at_once(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """Held 2 hours; the Zigbee watch turned off (the reload): can't report now, since it went."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    watch = await watching(hass, fridge_watch(fridge))
    assert watch.evaluate(NOW).ok is True
    went = NOW + timedelta(minutes=2)
    freezer.move_to(went)
    away(hass, z2m, leak, fridge)
    for minutes in (3, 30, 120):
        held = watch.evaluate(NOW + timedelta(minutes=minutes))
    assert held.pending == PENDING_ZIGBEE_AWAY
    kept = dict(watch.hidden_since), dict(watch.unavailable_since)
    watch.stop()

    again = await watching(hass, fridge_watch(fridge), reported=False)
    again.hidden_since, again.unavailable_since = kept
    result = again.evaluate(NOW + timedelta(minutes=121))
    assert (result.ok, result.cant_only) == (False, True)
    assert result.reason.endswith("Zigbee2MQTT isn't running (1 can't report)")
    assert again.hidden_since == {}
    assert again.unavailable_since[fridge] == went
    again.stop()


async def test_device_health_turned_off_mid_hold_lets_the_watches_go(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Held on Device health's word; it's turned off: the watches can't report at once."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass,
        freezer,
        hold_entry(mock_client, leak, fridge, {"alive": True, "device_health": True}),
    )
    entry = manager.entry
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    for minutes in (3, 10, 40):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    assert {k: row(entry, k).get("pending") for k in KEYS} == dict.fromkeys(
        KEYS, PENDING_ZIGBEE_AWAY
    )
    count = len(sent(home_ping))
    options = dict(entry.options)
    options["presets"] = {"alive": True}
    hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    for minutes in (41, 42):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    last = checks(home_ping, count)[-1]
    for key in KEYS:
        assert (last[key]["status"], last[key].get("cause")) == (
            "problem",
            "sensors_gone",
        )
        assert last[key]["summary"].endswith(
            "Zigbee2MQTT isn't running (1 can't report)"
        )
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_restart_with_zha_still_away_counts_from_when_it_went(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Held for hours; Home Assistant restarts, ZHA not running since: can't report since 12:02."""
    zha = make_entry("zha")
    fridge = zha_sensor(hass, zha, "Fridge", device_class="temperature")
    hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})
    watch = await watching(hass, fridge_watch(fridge))
    zha_seen(hass)
    assert watch.evaluate(NOW).ok is True
    went = NOW + timedelta(minutes=2)
    freezer.move_to(went)
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(fridge, "unavailable")
    for minutes in (3, 30, 180):
        held = watch.evaluate(NOW + timedelta(minutes=minutes))
    assert held.pending == PENDING_ZIGBEE_AWAY
    # Down since ZHA was last seen running.
    assert watch.hidden_since == {fridge: NOW}
    kept = dict(watch.hidden_since), dict(watch.unavailable_since)
    watch.stop()

    # The restart: what ZHA ran is forgotten, its sensor restored unavailable.
    hass.data.pop(ZHA_RAN)
    freezer.move_to(NOW + timedelta(minutes=185))
    hass.states.async_remove(fridge)
    hass.states.async_set(fridge, "unavailable", {"restored": True})
    again = await watching(hass, fridge_watch(fridge))
    again.hidden_since, again.unavailable_since = kept
    result = again.evaluate(NOW + timedelta(minutes=186))
    assert (result.ok, result.cant_only) == (False, True)
    assert again.unavailable_since[fridge] == went
    report = next(i for i in result.items if not i.ok)
    assert report.since == went
    again.stop()


async def test_zha_seen_late_then_back_gives_its_own_grace(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """The sensor went at 12:02, the first look saw ZHA down at 12:03:30: back, still its own grace."""
    zha = make_entry("zha")
    fridge = zha_sensor(hass, zha, "Fridge", device_class="temperature")
    hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})
    watch = await watching(hass, fridge_watch(fridge))
    zha_seen(hass)
    assert watch.evaluate(NOW).ok is True
    freezer.move_to(NOW + timedelta(minutes=2))
    zha.mock_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS)
    hass.states.async_set(fridge, "unavailable")
    watch.evaluate(NOW + timedelta(minutes=2, seconds=3))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    freezer.move_to(NOW + timedelta(minutes=3, seconds=30))
    for minutes in (3.5, 30, 120):
        watch.evaluate(NOW + timedelta(minutes=minutes))
    # Hidden since ZHA was last seen running, not since the late look.
    assert watch.hidden_since == {fridge: NOW}
    freezer.move_to(NOW + timedelta(minutes=125))
    zha.mock_state(hass, ConfigEntryState.LOADED)
    back = watch.evaluate(NOW + timedelta(minutes=126))
    assert (back.ok, back.reason) == (None, "Can't report right now (1): Fridge")
    watch.stop()


async def test_a_zha_with_a_repair_counts_as_running(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """Seen only with a repair since the start: it ran, so its outage holds."""
    zha = make_entry("zha")
    ir.async_create_issue(
        hass,
        "zha",
        "radio_issue",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="radio_issue",
    )
    (coordinator,) = async_find_coordinators(hass)
    assert coordinator_status(hass, coordinator).detail == "repair"
    assert zha_ran(hass, coordinator)
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    status = coordinator_status(hass, coordinator)
    assert (status.online, status.since) == (False, NOW)


# ------------------------------------------- Device health's word, by device


async def test_device_health_watching_another_mqtt_device_says_nothing_of_the_bridge(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """The bridge's devices left out, an MQTT plug in: no hold, the watches can't report."""
    leak, fridge = sensors(hass, z2m)
    plug_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "tasmota_plug")},
        name="Tasmota plug",
    )
    plug = (
        er.async_get(hass)
        .async_get_or_create(
            "switch",
            "mqtt",
            "tasmota_plug",
            device_id=plug_device.id,
            config_entry=z2m.mqtt,
        )
        .entity_id
    )
    hass.states.async_set(plug, "on")
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass,
        freezer,
        hold_entry(
            mock_client,
            leak,
            fridge,
            {"alive": True, "device_health": True},
            **{CONF_EXCLUDE_DEVICES: sorted(z2m.device_ids.values())},
        ),
    )
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    for minutes in (3, 10, 22, 600):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    last = checks(home_ping, count)[-1]
    for key in KEYS:
        assert (last[key]["status"], last[key].get("pending")) == ("problem", None)
        assert last[key]["summary"].endswith(
            "Zigbee2MQTT isn't running (1 can't report)"
        )
    await hass.config_entries.async_unload(manager.entry.entry_id)


async def test_device_health_still_saying_the_bridge_lets_watches_hold(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """MQTT ignored for good there, its devices still counted behind the bridge: held."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass,
        freezer,
        hold_entry(
            mock_client,
            leak,
            fridge,
            {"alive": True, "device_health": True},
            **{CONF_EXCLUDE_CONFIG_ENTRIES: [z2m.mqtt.entry_id]},
        ),
    )
    entry = manager.entry
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    for minutes in (3, 10, 22, 40):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    last = checks(home_ping, count)[-1]
    assert {
        k: (c["status"], c.get("pending")) for k, c in last.items()
    } == dict.fromkeys(KEYS, ("unknown", "zigbee_waiting"))
    rows = entry.runtime_data.heartbeats.watches_payload()
    health = next(r for r in rows if r["id"] == "device_health")
    assert (
        "Zigbee2MQTT Bridge offline (since 12:02), devices unreachable: 2"
        in health["reason"]
    )
    await hass.config_entries.async_unload(entry.entry_id)


async def _zha_left_out(
    hass: HomeAssistant,
    mock_client: MockClient,
    ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
    options: Callable[[MockConfigEntry, list[str]], dict[str, Any]],
) -> None:
    """ZHA left out of Device health one way or another, the Zigbee watch off: no hold."""
    zha = make_entry("zha")
    leak = zha_sensor(
        hass, zha, "Bathroom leak", domain="binary_sensor", device_class="moisture"
    )
    fridge = zha_sensor(hass, zha, "Fridge", device_class="temperature")
    hass.states.async_set(leak, "off", MOISTURE)
    hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})
    registry = er.async_get(hass)
    device_ids = [str(registry.async_get(e).device_id) for e in (leak, fridge)]  # type: ignore[union-attr]
    manager = await start(
        hass,
        freezer,
        hold_entry(
            mock_client,
            leak,
            fridge,
            {"alive": True, "device_health": True},
            **options(zha, device_ids),
        ),
    )
    entry = manager.entry
    count = len(sent(ping))
    await at(hass, freezer, NOW + timedelta(minutes=2))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(leak, "unavailable")
    hass.states.async_set(fridge, "unavailable")
    for minutes in (3, 10, 22, 600):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    last = checks(ping, count)[-1]
    for key in KEYS:
        assert (last[key]["status"], last[key].get("pending")) == ("problem", None)
    rows = entry.runtime_data.heartbeats.watches_payload()
    health = next(r for r in rows if r["id"] == "device_health")
    assert "ZHA" not in health["reason"]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_zha_ignored_in_device_health_never_holds(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA ignored for good in Device health ("Nothing to check"): the watches can't report."""
    await _zha_left_out(
        hass,
        mock_client,
        home_ping,
        freezer,
        make_entry,
        lambda zha, _: {CONF_EXCLUDE_CONFIG_ENTRIES: [zha.entry_id]},
    )


async def test_zha_devices_snoozed_in_device_health_never_hold(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA's devices muted until they're back: Device health says nothing, so no hold."""
    await _zha_left_out(
        hass,
        mock_client,
        home_ping,
        freezer,
        make_entry,
        lambda _, devices: {CONF_SNOOZED_DEVICES: dict.fromkeys(devices)},
    )


async def test_device_health_speaks_for_a_zha_it_counts(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """Its ZHA devices counted (also when it counts leftovers): it speaks for ZHA; never for a bridge without its devices."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    zha_sensor(hass, zha, "Hall lamp")
    shelly = make_entry("shelly")
    zha_sensor(hass, shelly, "Shelly plug")
    (coordinator,) = async_find_coordinators(hass)
    health = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    assert health.speaks_for(coordinator) is True
    every = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {"ignore_orphaned": False}
    )
    assert every.speaks_for(coordinator) is True
    snoozed = DeviceHealthEvaluator(
        hass,
        "device_health",
        "Device health",
        {CONF_EXCLUDE_CONFIG_ENTRIES: [zha.entry_id]},
    )
    assert snoozed.speaks_for(coordinator) is False


# ---------------------------------------------------- coordinators by key


async def test_two_bridges_of_one_name_are_told_apart(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """Two default-named bridges, the second left out of the Zigbee watch: the first is its own."""
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    second = devices.async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_bridge_0x2")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name="Zigbee2MQTT Bridge",
    )
    entities.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "bridge_0x2_connection_state_z2m2",
        device_id=second.id,
        config_entry=z2m.mqtt,
        original_device_class="connectivity",
        suggested_object_id="bridge2_connection_state",
    )
    garage = devices.async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_0xgarage")},
        name="Garage door",
        via_device_id=second.id,
    )
    garage_door = entities.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "0xgarage_contact",
        device_id=garage.id,
        config_entry=z2m.mqtt,
        suggested_object_id="garage_door",
    ).entity_id
    health = DeviceHealthEvaluator(
        hass,
        "device_health",
        "Device health",
        {"coordinators_excluded": [f"z2m:{second.id}"]},
        coordinator_watched=True,
    )
    await health.async_start(MagicMock())
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set("binary_sensor.bridge2_connection_state", "on")
    hass.states.async_set(garage_door, "off")
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "120")
    health.evaluate(NOW)

    # The first (the Zigbee watch's) away: a note, never Device health's line.
    hass.states.async_set(BRIDGE_ENTITY, "off")
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "unavailable")
    result = health.evaluate(NOW + timedelta(minutes=30))
    assert "devices unreachable" not in result.reason
    assert "While Zigbee2MQTT Bridge is offline, devices not checked: 2" in (
        result.reason
    )
    assert not [i for i in result.items if i.kind == KIND_COORDINATOR]

    # The second (left out) away too: its own line, the first still a note.
    # (Its devices: the bridge itself, here in Device health's scope, and
    # the garage door.)
    freezer.move_to(NOW + timedelta(minutes=31))
    hass.states.async_set("binary_sensor.bridge2_connection_state", "off")
    hass.states.async_set(garage_door, "unavailable")
    health.evaluate(NOW + timedelta(minutes=31))
    result = health.evaluate(NOW + timedelta(hours=2))
    assert result.reason.count("devices unreachable") == 1
    assert "Zigbee2MQTT Bridge offline (since 12:31), devices unreachable: 2" in (
        result.reason
    )
    assert "While Zigbee2MQTT Bridge is offline, devices not checked: 2" in (
        result.reason
    )
    assert len([i for i in result.items if i.kind == KIND_COORDINATOR]) == 1
    assert health.zigbee_held == (("Zigbee2MQTT Bridge", 2),) * 2
    health.stop()


async def test_a_watch_names_two_bridges_of_one_name_apart(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """Sensors behind two same-named bridges: one line each, never one merged count."""
    leak, fridge = sensors(hass, z2m)
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    second = devices.async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_bridge_0x2")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name="Zigbee2MQTT Bridge",
    )
    entities.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "bridge_0x2_connection_state_z2m2",
        device_id=second.id,
        config_entry=z2m.mqtt,
        original_device_class="connectivity",
        suggested_object_id="bridge2_connection_state",
    )
    hall = devices.async_get_or_create(
        config_entry_id=z2m.mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_0xhall")},
        name="Hall leak",
        via_device_id=second.id,
    )
    hall_leak = entities.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "0xhall_water_leak",
        device_id=hall.id,
        config_entry=z2m.mqtt,
        original_device_class="moisture",
        suggested_object_id="hall_leak",
    ).entity_id
    online(hass, z2m, leak, fridge)
    hass.states.async_set("binary_sensor.bridge2_connection_state", "on")
    hass.states.async_set(hall_leak, "off", MOISTURE)
    watch = await watching(hass, leak_watch(leak, hall_leak))
    assert watch.evaluate(NOW).ok is True
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    hass.states.async_set("binary_sensor.bridge2_connection_state", "off")
    hass.states.async_set(hall_leak, "unavailable")
    result = watch.evaluate(NOW + timedelta(minutes=10))
    assert result.reason == (
        "Zigbee2MQTT Bridge offline: sensor not checked. "
        "Zigbee2MQTT Bridge offline: sensor not checked"
    )
    assert watch.zigbee_held == (("Zigbee2MQTT Bridge", 1), ("Zigbee2MQTT Bridge", 1))
    watch.stop()


# ------------------------------------------------------ "1 of 2 watched"


async def test_a_mixed_watch_says_how_many_of_all_it_judges(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, z2m: SimpleZ2M
) -> None:
    """Can't report, behind the bridge, back still offline: "1 of 2 watched, all OK"."""
    leak, _ = sensors(hass, z2m)
    other = other_leak(hass)
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(leak, "off", MOISTURE)
    watch = await watching(hass, leak_watch(leak, other))
    assert watch.evaluate(NOW).reason == "2 watched, all OK"
    freezer.move_to(NOW + timedelta(minutes=1))
    hass.states.async_set(leak, "unavailable")
    quiet = watch.evaluate(NOW + timedelta(minutes=5))
    assert quiet.reason.startswith("1 of 2 watched, all OK")
    cant = watch.evaluate(NOW + timedelta(minutes=20))
    assert (cant.ok, cant.reason) == (
        True,
        "1 of 2 watched, all OK. Bathroom leak offline",
    )
    freezer.move_to(NOW + timedelta(minutes=30))
    hass.states.async_set(BRIDGE_ENTITY, "off")
    hidden = watch.evaluate(NOW + timedelta(minutes=40))
    assert (hidden.ok, hidden.reason) == (
        True,
        "1 of 2 watched, all OK. Zigbee2MQTT Bridge offline: sensor not checked",
    )
    freezer.move_to(NOW + timedelta(minutes=90))
    hass.states.async_set(BRIDGE_ENTITY, "on")
    back = watch.evaluate(NOW + timedelta(minutes=91))
    # Offline before the bridge went: its clock goes on, counted at once.
    assert (back.ok, back.reason) == (
        True,
        "1 of 2 watched, all OK. Bathroom leak offline",
    )
    watch.stop()


async def test_device_health_keeps_a_zha_device_offline_past_the_week(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Offline before ZHA went: still offline a week on, never OK."""
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    plug = zha_sensor(hass, zha, "Porch plug")
    hass.states.async_set(lamp, "on")
    hass.states.async_set(plug, "unavailable")
    health = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await health.async_start(MagicMock())
    assert health.evaluate(NOW + timedelta(hours=1)).reason.startswith(
        "Porch plug: offline"
    )
    freezer.move_to(NOW + timedelta(hours=2))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(lamp, "unavailable")
    for later in (timedelta(hours=3), HELD_MAX + timedelta(hours=3)):
        result = health.evaluate(NOW + later)
        assert result.ok is False
        assert health.split.offline == ("Porch plug: offline",)
    health.stop()
