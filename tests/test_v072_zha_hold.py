"""0.7.2 review: ZHA not running holds what it hides, as a Zigbee2MQTT bridge away does.

With ZHA's radio away (ZHA retrying to start), Device health counted its
devices as an integration that can't reach them and each watch on its
sensors as "can't report", while the same outage behind a Zigbee2MQTT bridge
was held. Now both coordinators behave the same:

- a watch's ZHA sensors are not checked ("ZHA offline: sensor not checked"),
  the watch "zigbee_waiting" to WatchFor, never "sensors gone";
- Device health holds ZHA's devices while the Zigbee watch speaks for it
  ("While ZHA is offline, devices not checked: 1"), else after its time one
  line ("ZHA offline (since …), devices unreachable: 1");
- a ZHA with a repair runs: its sensors report as they are; a ZHA starting
  lets nothing go; a ZHA with no run seen within the week is a leftover in
  Device health (its nudge), never held.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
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

from custom_components.watchfor.watches import (
    PENDING_ZIGBEE,
    PENDING_ZIGBEE_AWAY,
    CustomEvaluator,
    DeviceHealthEvaluator,
    ZigbeeEvaluator,
    ZigbeeView,
    zigbee_hidden,
)
from custom_components.watchfor.zigbee import ZHA_DOWN, ZHA_RAN

from .conftest import NOW, MockClient
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at
from .test_v072_zigbee_hold import KEYS, checks, hold_entry, never_gone, row
from .test_zigbee import frozen, make_entry

__all__ = ["frozen", "make_entry"]

NOT_CHECKED = "ZHA offline: sensor not checked"


def zha_sensor(
    hass: HomeAssistant,
    zha: MockConfigEntry,
    name: str,
    *,
    domain: str = "sensor",
    device_class: str | None = None,
) -> str:
    """A device of the entry's integration (ZHA) with one sensor."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={(zha.domain, name)}, name=name
    )
    return (
        er.async_get(hass)
        .async_get_or_create(
            domain,
            zha.domain,
            name,
            device_id=device.id,
            config_entry=zha,
            original_device_class=device_class,
            suggested_object_id=name.lower().replace(" ", "_"),
        )
        .entity_id
    )


async def test_who_zha_hides(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """ZHA that stopped running hides its own sensors; never run, running, with a repair or starting, none."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    door = zha_sensor(hass, zha, "Front door", domain="binary_sensor")
    # A ZHA entity of no device (a group): ZHA's too.
    group = (
        er.async_get(hass)
        .async_get_or_create("light", "zha", "group_1", config_entry=zha)
        .entity_id
    )
    plain = (
        er.async_get(hass)
        .async_get_or_create("sensor", "fake", "plain", suggested_object_id="plain")
        .entity_id
    )
    key = f"zha:{zha.entry_id}"
    # Never seen running since Home Assistant started: a leftover, hiding nothing.
    assert zigbee_hidden(hass, [door, group, plain]) == ZigbeeView({})
    zha.mock_state(hass, ConfigEntryState.LOADED)
    assert zigbee_hidden(hass, [door, group]) == ZigbeeView(
        {}, running=frozenset({door, group})
    )
    ran = hass.data[ZHA_RAN][key]
    # Its radio away: ZHA retries to start; down since it was last seen running.
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    view = zigbee_hidden(hass, [door, group, plain, "sensor.nowhere"])
    assert view == ZigbeeView({door: (key, "ZHA", ran), group: (key, "ZHA", ran)})
    # A restart: not seen running since, so a leftover again.
    hass.data.pop(ZHA_RAN)
    assert zigbee_hidden(hass, [door]) == ZigbeeView({})

    zha.mock_state(hass, ConfigEntryState.LOADED)
    assert zigbee_hidden(hass, [door, group]).hidden == {}
    # Running with a repair (its radio's firmware, say): it still reports.
    ir.async_create_issue(
        hass,
        "zha",
        "radio_issue",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="radio_issue",
    )
    assert zigbee_hidden(hass, [door]) == ZigbeeView({}, running=frozenset({door}))
    ir.async_delete_issue(hass, "zha", "radio_issue")
    # Starting: nothing it hid is let go yet.
    zha.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    assert zigbee_hidden(hass, [door]) == ZigbeeView({}, starting=frozenset({door}))
    # Nothing asked: nothing looked up.
    assert zigbee_hidden(hass, []) == ZigbeeView({})


async def test_a_watch_on_zha_sensors_is_held(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA away 2 hours: not checked, never "sensors gone"; back: judged as they read."""
    zha = make_entry("zha")
    leak = zha_sensor(
        hass, zha, "Bathroom leak", domain="binary_sensor", device_class="moisture"
    )
    fridge = zha_sensor(hass, zha, "Fridge", device_class="temperature")

    def online() -> None:
        hass.states.async_set(leak, "off", {"device_class": "moisture"})
        hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})

    online()
    manager = await start(hass, freezer, hold_entry(mock_client, leak, fridge))
    entry = manager.entry
    (first,) = checks(home_ping)[-1:]
    assert {k: c["status"] for k, c in first.items()} == dict.fromkeys(KEYS, "ok")
    count = len(sent(home_ping))

    # The radio away: ZHA retries to start, its entities unavailable (the
    # Zigbee watch saw it running a minute before).
    await at(hass, freezer, NOW + timedelta(minutes=2))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(leak, "unavailable")
    hass.states.async_set(fridge, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=3))
    for key in KEYS:
        card = row(entry, key)
        assert (card["state"], card["pending"], card["reason"]) == (
            "unknown",
            PENDING_ZIGBEE,
            NOT_CHECKED,
        )
    for minutes in (5, 10, 22, 60, 122):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    away = checks(home_ping, count)
    never_gone(away)
    assert {
        k: (c["status"], c.get("pending")) for k, c in away[-1].items()
    } == dict.fromkeys(KEYS, ("unknown", "zigbee_waiting"))
    for key in KEYS:
        card = row(entry, key)
        assert (card["pending"], card["cant_check"], card["cant_report"]) == (
            PENDING_ZIGBEE_AWAY,
            [],
            [],
        )
        assert card["zigbee_held"] == [{"name": "ZHA", "count": 1, "unit": "sensors"}]

    # Back: judged as they read, never a new incident.
    freezer.move_to(NOW + timedelta(minutes=125))
    zha.mock_state(hass, ConfigEntryState.LOADED)
    online()
    await at(hass, freezer, NOW + timedelta(minutes=126))
    after = checks(home_ping, count)
    never_gone(after)
    assert {k: c["status"] for k, c in after[-1].items()} == dict.fromkeys(KEYS, "ok")
    assert "zigbee_held" not in row(entry, KEYS[0])
    evaluator = manager.runners["watch_leak1"].evaluator
    assert isinstance(evaluator, CustomEvaluator)
    assert evaluator.hidden_since == {}
    await hass.config_entries.async_unload(entry.entry_id)


async def test_device_health_holds_zha_devices_like_a_bridge(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """ZHA that ran lately and is away: held, said once; alone after its time, one line."""
    zha = make_entry("zha")
    shelly = make_entry("shelly")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    plug = zha_sensor(hass, shelly, "Shelly plug")
    hass.states.async_set(lamp, "on")
    hass.states.async_set(plug, "on")
    watched = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    alone = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    for evaluator in (watched, alone):
        await evaluator.async_start(MagicMock())
        assert evaluator.evaluate(NOW).ok is True

    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(lamp, "unavailable")
    # Held at once, said after the coordinator's grace.
    first = watched.evaluate(NOW + timedelta(minutes=1))
    assert first.ok is True
    assert "ZHA" not in first.reason
    assert watched.zigbee_held == ()
    note = "While ZHA is offline, devices not checked: 1"
    for minutes in (4, 60, 600):
        result = watched.evaluate(NOW + timedelta(minutes=minutes))
        assert result.ok is True
        assert result.reason.endswith(note)
        assert "Hall lamp" not in result.reason
        assert watched.zigbee_held == (("ZHA", 1),)
    # Without the Zigbee watch to speak for it: after its time, one line.
    assert alone.evaluate(NOW + timedelta(minutes=1)).ok is True
    result = alone.evaluate(NOW + timedelta(hours=1))
    assert result.ok is False
    # 0.7.2 review: since it was last seen running (its first count, 12:00).
    assert "ZHA offline (since 12:00), devices unreachable: 1" in result.reason
    assert "Hall lamp" not in result.reason

    # Back: judged as it reads.
    zha.mock_state(hass, ConfigEntryState.LOADED)
    hass.states.async_set(lamp, "on")
    for evaluator in (watched, alone):
        result = evaluator.evaluate(NOW + timedelta(hours=11))
        assert (result.ok, evaluator.zigbee_held) == (True, ())
        evaluator.stop()


async def test_a_zha_never_seen_running_is_never_held(
    hass: HomeAssistant, make_entry: Callable[..., MockConfigEntry]
) -> None:
    """A ZHA left behind (no run seen within the week): Device health's leftover, not held."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    lamp = zha_sensor(hass, zha, "Old lamp")
    hass.states.async_set(lamp, "unavailable")
    watched = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await watched.async_start(MagicMock())
    for minutes in (1, 4, 60):
        result = watched.evaluate(NOW + timedelta(minutes=minutes))
        assert "While ZHA is offline" not in result.reason
        assert watched.zigbee_held == ()
    watched.stop()


async def test_the_zigbee_watch_counts_zha_as_they_hold_it(
    hass: HomeAssistant,
    make_entry: Callable[..., MockConfigEntry],
    frozen: FrozenDateTimeFactory,
) -> None:
    """One record for all: a reload of the home keeps counting ZHA, a restart starts over."""
    zha = make_entry("zha")
    lamp = zha_sensor(hass, zha, "Hall lamp")
    hass.states.async_set(lamp, "on")
    zigbee = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await zigbee.async_start(MagicMock())
    assert zigbee.evaluate(NOW).reason == "Online: ZHA"
    zigbee.stop()
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(lamp, "unavailable")

    # A reload of this home: the new watch still counts it, Device health holds.
    zigbee = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await zigbee.async_start(MagicMock())
    health = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await health.async_start(MagicMock())
    zigbee.evaluate(NOW + timedelta(minutes=1))
    result = zigbee.evaluate(NOW + timedelta(minutes=4))
    assert (result.ok, result.reason) == (
        False,
        "ZHA isn't running — is the Zigbee radio plugged in? (since 12:00)",
    )
    health.evaluate(NOW + timedelta(minutes=1))
    assert health.evaluate(NOW + timedelta(minutes=4)).reason.endswith(
        "While ZHA is offline, devices not checked: 1"
    )
    zigbee.stop()
    health.stop()

    # A restart with the radio still away, the Zigbee watch's record of the
    # outage not kept: not seen running since, so neither counts it (a
    # leftover until it runs). With the record: test_v072_zha_restart.py.
    hass.data.pop(ZHA_RAN)
    hass.data.pop(ZHA_DOWN)
    zigbee = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await zigbee.async_start(MagicMock())
    health = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await health.async_start(MagicMock())
    assert zigbee.evaluate(NOW + timedelta(minutes=10)).ok is None
    assert (
        "While ZHA is offline"
        not in health.evaluate(NOW + timedelta(minutes=10)).reason
    )
    assert health.zigbee_held == ()
    zigbee.stop()
    health.stop()
