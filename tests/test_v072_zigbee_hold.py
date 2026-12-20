"""0.7.2 QA P2-B: watches on Zigbee sensors behind a bridge that's away are held.

QA on 9d3219c: with the Zigbee2MQTT bridge away, a watch on its sensors
opened a "sensors gone" incident after 15 minutes and led the hero as
"can't check". Now, as Device health does:

- the sensors it hides are not checked: the watch is "zigbee_waiting" to
  WatchFor (unknown: its rules keep their state), "Checking" on the card
  within the bridge's 2 minutes and "Not checked" after them, never "sensors
  gone", never "can't check", never "Choose sensors";
- the bridge is named as the cause ("Zigbee2MQTT Bridge offline: sensor not
  checked"), and the card is told what is held (its "not checked" line);
- a held alarm (wet before the bridge went) stands, for a week at most;
- a reload or a restart while it is away changes nothing (the clock is kept
  with the sensors' memory);
- the bridge back: judged as the sensors read, no new incident; one still
  unavailable that went with the bridge gets its own 15 minutes, one offline
  before the bridge went counts at once.
"""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    EVENT_HOMEASSISTANT_FINAL_WRITE,
    EVENT_HOMEASSISTANT_STARTED,
)
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_PRESETS, CONF_WATCHES
from custom_components.watchfor.watches import (
    HELD_MAX,
    PENDING_ZIGBEE,
    PENDING_ZIGBEE_AWAY,
    CustomEvaluator,
    WatchSpec,
    ZigbeeView,
    zigbee_hidden,
)

from .conftest import NOW, MockClient, entry_options, make_config_entry, make_home
from .home_contract import sender_issues
from .test_home import home_entry_data, home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import (
    PENDING,
    online as devices_online,
    start,
    zigbee_entry,
)
from .test_v071_restart import at
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

LEAK = "leak"
FRIDGE = "watch_fridge1"
KEYS = (LEAK, FRIDGE)
NOT_CHECKED = "Zigbee2MQTT Bridge offline: sensor not checked"


def sensors(hass: HomeAssistant, z2m: SimpleZ2M) -> tuple[str, str]:
    """A leak sensor on the front door's device, a fridge thermometer on the plug's."""
    registry = er.async_get(hass)
    leak = registry.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "front_door_leak",
        device_id=z2m.device_ids["Front door"],
        config_entry=z2m.mqtt,
        original_device_class="moisture",
        suggested_object_id="bathroom_leak",
    ).entity_id
    fridge = registry.async_get_or_create(
        "sensor",
        "mqtt",
        "kitchen_plug_temperature",
        device_id=z2m.device_ids["Kitchen plug"],
        config_entry=z2m.mqtt,
        original_device_class="temperature",
        suggested_object_id="fridge_temperature",
    ).entity_id
    return leak, fridge


def hold_entry(
    mock_client: MockClient,
    leak: str,
    fridge: str,
    presets: dict[str, bool] | None = None,
    **options: Any,
) -> MockConfigEntry:
    """A registered home: the Zigbee watch, a leak watch (a preset key), a watch of your own."""
    for answer in ("get_home", "create_home", "rename_home"):
        getattr(mock_client, answer).side_effect = None
        getattr(mock_client, answer).return_value = make_home(features=PENDING)
    return make_config_entry(
        data=home_entry_data(features=PENDING),
        options=entry_options(
            **{
                CONF_PRESETS: presets or {"alive": True, "zigbee": True},
                CONF_WATCHES: [
                    {
                        "id": "leak1",
                        "name": "Water leak",
                        "check_key": LEAK,
                        "target": {"entity_id": [leak]},
                        "condition": "state_is",
                        "value": "on",
                        "severity": "critical",
                    },
                    {
                        "id": "fridge1",
                        "name": "Fridge",
                        "target": {"entity_id": [fridge]},
                        "condition": "above",
                        "value": "8",
                        "for_minutes": 30,
                        "severity": "warning",
                    },
                ],
                **options,
            }
        ),
    )


def online(hass: HomeAssistant, z2m: SimpleZ2M, leak: str, fridge: str) -> None:
    """The bridge up, the sensors reporting (dry, 4 °C)."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "120")
    hass.states.async_set(z2m.battery, "80")
    hass.states.async_set(leak, "off", {"device_class": "moisture"})
    hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})


def away(hass: HomeAssistant, z2m: SimpleZ2M, leak: str, fridge: str) -> None:
    """The bridge away: Zigbee2MQTT marks every entity of it unavailable."""
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery, leak, fridge):
        hass.states.async_set(entity_id, "unavailable")


def checks(ping: AsyncMock, since: int = 0) -> list[dict[str, dict[str, Any]]]:
    """Each report's two watch checks (by key), each held to the contract."""
    docs = []
    for body, _ in sent(ping)[since:]:
        assert sender_issues(body) == []
        docs.append(
            {c["key"]: c for c in json.loads(body)["checks"] if c["key"] in KEYS}
        )
    return docs


def never_gone(docs: list[dict[str, dict[str, Any]]]) -> None:
    """No report says "sensors gone" or a problem for the watches."""
    for doc in docs:
        for check in doc.values():
            assert check.get("cause") != "sensors_gone", check
            assert check["status"] != "problem", check


# Each check's watch (the leak watch reports under the preset key).
RUNNERS = {LEAK: "watch_leak1", FRIDGE: "watch_fridge1"}


def row(entry: MockConfigEntry, key: str) -> dict[str, Any]:
    """The watch of a check, as the card gets it."""
    rows = entry.runtime_data.heartbeats.watches_payload()
    return next(r for r in rows if r["id"] == RUNNERS[key])


async def test_a_bridge_away_holds_the_watches(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Away 20 minutes, then 2 hours: not checked, never "sensors gone"; back: OK."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(hass, freezer, hold_entry(mock_client, leak, fridge))
    entry = manager.entry
    (first,) = checks(home_ping)[-1:]
    assert {k: c["status"] for k, c in first.items()} == {LEAK: "ok", FRIDGE: "ok"}
    count = len(sent(home_ping))

    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    await at(hass, freezer, NOW + timedelta(minutes=3))
    # Within the bridge's grace: checking, the bridge named at once.
    for key in KEYS:
        card = row(entry, key)
        assert (card["state"], card["pending"], card["reason"]) == (
            "unknown",
            PENDING_ZIGBEE,
            NOT_CHECKED,
        )
        assert "zigbee_held" not in card
    for minutes in (5, 10, 22):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    twenty = checks(home_ping, count)
    assert twenty
    never_gone(twenty)
    assert {k: (c["status"], c.get("pending")) for k, c in twenty[-1].items()} == {
        LEAK: ("unknown", "zigbee_waiting"),
        FRIDGE: ("unknown", "zigbee_waiting"),
    }
    assert twenty[-1][LEAK]["summary"] == NOT_CHECKED
    for key in KEYS:
        card = row(entry, key)
        # Not checked on the card (never "can't check", never "Choose sensors").
        assert (card["state"], card["pending"], card["cant_check"]) == (
            "unknown",
            PENDING_ZIGBEE_AWAY,
            [],
        )
        assert card["zigbee_held"] == [
            {"name": "Zigbee2MQTT Bridge", "count": 1, "unit": "sensors"}
        ]
    for minutes in (30, 60, 122):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    never_gone(checks(home_ping, count))
    assert row(entry, LEAK)["pending"] == PENDING_ZIGBEE_AWAY

    # Back: judged as they read, OK, never a new incident.
    freezer.move_to(NOW + timedelta(minutes=125))
    online(hass, z2m, leak, fridge)
    await at(hass, freezer, NOW + timedelta(minutes=126))
    after = checks(home_ping, count)
    never_gone(after)
    assert {k: c["status"] for k, c in after[-1].items()} == {
        LEAK: "ok",
        FRIDGE: "ok",
    }
    assert "zigbee_held" not in row(entry, LEAK)
    runner = manager.runners["watch_leak1"]
    assert isinstance(runner.evaluator, CustomEvaluator)
    assert runner.evaluator.hidden_since == {}
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_wet_sensor_keeps_its_alarm_past_the_week(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Wet, then the bridge goes: the same alarm, the bridge named; a week on, still the alarm.

    0.7.2 review: the hold ends a week after the bridge went, and each sensor
    is judged as any that can't report: a held alarm stands (never OK, as a
    Wi-Fi leak sensor that drops off while wet); one not in alarm can't
    report at once, since it went. The bridge is named either way.
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(hass, freezer, hold_entry(mock_client, leak, fridge))
    entry = manager.entry
    freezer.move_to(NOW + timedelta(minutes=2))
    hass.states.async_set(leak, "on", {"device_class": "moisture"})
    await at(hass, freezer, NOW + timedelta(minutes=3))
    (wet,) = checks(home_ping)[-1:]
    assert wet[LEAK]["status"] == "problem"
    count = len(sent(home_ping))

    freezer.move_to(NOW + timedelta(minutes=5))
    away(hass, z2m, leak, fridge)
    for minutes in (6, 10, 30, 125):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    held = checks(home_ping, count)
    for doc in held:
        assert doc[LEAK]["status"] == "problem"
        assert doc[LEAK].get("cause") != "sensors_gone"
    assert held[-1][LEAK]["summary"].endswith(NOT_CHECKED)
    card = row(entry, LEAK)
    assert card["state"] == "failing"
    assert card["zigbee_held"] == [
        {"name": "Zigbee2MQTT Bridge", "count": 1, "unit": "sensors"}
    ]
    assert [a["entity_id"] for a in card["alarm_offline"]] == [leak]

    # A week after the bridge went: the same alarm, the bridge named; the
    # fridge (no alarm) can't report, since it went.
    count = len(sent(home_ping))
    await at(
        hass, freezer, NOW + timedelta(minutes=5) + HELD_MAX + timedelta(minutes=2)
    )
    (late,) = checks(home_ping, count)[-1:]
    assert late[LEAK]["status"] == "problem"
    assert late[LEAK].get("cause") != "sensors_gone"
    assert late[LEAK]["summary"].endswith("Zigbee2MQTT isn't running (1 can't report)")
    assert NOT_CHECKED not in late[LEAK]["summary"]
    assert (late[FRIDGE]["status"], late[FRIDGE].get("cause")) == (
        "problem",
        "sensors_gone",
    )
    assert late[FRIDGE]["summary"] == (
        "Kitchen plug offline. Zigbee2MQTT isn't running (1 can't report)"
    )
    # Its clock from when it went, never a fresh 15 minutes.
    fridge_watch = entry.runtime_data.heartbeats.runners[FRIDGE].evaluator
    assert isinstance(fridge_watch, CustomEvaluator)
    assert fridge_watch.unavailable_since[fridge] == NOW + timedelta(minutes=5)
    card = row(entry, LEAK)
    assert (card["state"], card.get("pending")) == ("failing", None)
    assert card.get("zigbee_held") in (None, [])
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_reload_while_away_holds_them_still(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """A reload 30 minutes in: still not checked, its clock kept; never "sensors gone"."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(hass, freezer, hold_entry(mock_client, leak, fridge))
    entry = manager.entry
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    await at(hass, freezer, NOW + timedelta(minutes=30))
    went = manager.runners["watch_fridge1"].evaluator.hidden_since[fridge]
    assert went == NOW + timedelta(minutes=2)
    # Shut down: what waits to be saved is written (as Home Assistant does).
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = entry.runtime_data.heartbeats
    evaluator = manager.runners["watch_fridge1"].evaluator
    assert isinstance(evaluator, CustomEvaluator)
    assert evaluator.hidden_since[fridge] == went
    for minutes in (32, 50, 90):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    docs = checks(home_ping, count)
    never_gone(docs)
    assert docs[-1][FRIDGE]["pending"] == "zigbee_waiting"
    assert row(entry, FRIDGE)["pending"] == PENDING_ZIGBEE_AWAY
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_restart_never_starts_the_week_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Restarted on day 6 while away (MQTT starting first): the week counts from when it went."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(hass, freezer, hold_entry(mock_client, leak, fridge))
    entry = manager.entry
    freezer.move_to(NOW + timedelta(minutes=2))
    hass.states.async_set(leak, "on", {"device_class": "moisture"})
    await at(hass, freezer, NOW + timedelta(minutes=3))
    went = NOW + timedelta(minutes=5)
    freezer.move_to(went)
    away(hass, z2m, leak, fridge)
    await at(hass, freezer, NOW + timedelta(minutes=10))
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    day6 = went + timedelta(days=6)
    freezer.move_to(day6)
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery, leak, fridge):
        hass.states.async_remove(entity_id)
        hass.states.async_set(entity_id, "unavailable")
    hass.set_state(CoreState.starting)
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    evaluator = entry.runtime_data.heartbeats.runners["watch_leak1"].evaluator
    assert isinstance(evaluator, CustomEvaluator)
    evaluator.evaluate(day6 + timedelta(seconds=30))
    # MQTT starting: what the bridge hid isn't let go.
    assert evaluator.hidden_since[leak] == went
    z2m.mqtt.mock_state(hass, ConfigEntryState.LOADED)
    hass.states.async_set(BRIDGE_ENTITY, "off")
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    await at(hass, freezer, day6 + timedelta(minutes=10))
    assert evaluator.hidden_since[leak] == went
    assert row(entry, LEAK)["state"] == "failing"
    # The fridge, not in alarm: still not checked on day 6.
    assert row(entry, FRIDGE)["pending"] == PENDING_ZIGBEE_AWAY
    count = len(sent(home_ping))
    await at(hass, freezer, went + HELD_MAX + timedelta(minutes=1))
    (late,) = checks(home_ping, count)[-1:]
    # A week after it went (not after the restart): the hold ends. The wet
    # sensor keeps its alarm; the fridge can't report.
    assert late[LEAK]["status"] == "problem"
    assert late[LEAK].get("cause") != "sensors_gone"
    assert (late[FRIDGE]["status"], late[FRIDGE].get("cause")) == (
        "problem",
        "sensors_gone",
    )
    await hass.config_entries.async_unload(entry.entry_id)


async def test_back_but_still_unavailable_gets_its_own_grace(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Back after 2 hours: one that went with the bridge has 15 minutes; one offline before counts at once."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(hass, freezer, hold_entry(mock_client, leak, fridge))
    entry = manager.entry
    # The fridge thermometer goes first (a flat battery), the bridge 10 minutes later.
    freezer.move_to(NOW + timedelta(minutes=2))
    hass.states.async_set(fridge, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=3))
    freezer.move_to(NOW + timedelta(minutes=12))
    away(hass, z2m, leak, fridge)
    for minutes in (13, 30, 120):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    count = len(sent(home_ping))
    never_gone(checks(home_ping))

    # Back: Zigbee2MQTT says both are still unavailable.
    back = NOW + timedelta(minutes=125)
    freezer.move_to(back)
    hass.states.async_set(BRIDGE_ENTITY, "on")
    for entity_id in (leak, fridge):
        hass.states.async_set(entity_id, "unknown")
        hass.states.async_set(entity_id, "unavailable")
    await at(hass, freezer, back + timedelta(minutes=1))
    (now,) = checks(home_ping, count)[-1:]
    # Offline before the bridge went: can't report, at once (its own clock).
    assert (now[FRIDGE]["status"], now[FRIDGE].get("cause")) == (
        "problem",
        "sensors_gone",
    )
    # Went with the bridge: a moment's doubt for now, its last verdict kept.
    assert now[LEAK]["status"] == "ok"
    assert row(entry, LEAK)["state"] == "ok"
    assert "zigbee_held" not in row(entry, LEAK)
    await at(hass, freezer, back + timedelta(minutes=10))
    assert checks(home_ping, count)[-1][LEAK]["status"] == "ok"
    await at(hass, freezer, back + timedelta(minutes=16))
    (late,) = checks(home_ping, count)[-1:]
    assert (late[LEAK]["status"], late[LEAK].get("cause")) == (
        "problem",
        "sensors_gone",
    )
    # It reports again: OK, and its own grace is spent.
    freezer.move_to(back + timedelta(minutes=17))
    hass.states.async_set(leak, "off", {"device_class": "moisture"})
    await at(hass, freezer, back + timedelta(minutes=18))
    assert checks(home_ping, count)[-1][LEAK]["status"] == "ok"
    evaluator = manager.runners["watch_leak1"].evaluator
    assert isinstance(evaluator, CustomEvaluator)
    assert evaluator.fresh_after == {}
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_watch_with_more_sensors_judges_the_rest(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """One sensor behind the bridge, one elsewhere: the other judged, the bridge named."""
    leak, _ = sensors(hass, z2m)
    other = (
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
    hass.states.async_set(other, "off", {"device_class": "moisture"})
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(leak, "off", {"device_class": "moisture"})
    spec = WatchSpec.from_dict(
        {
            "id": "both",
            "name": "Leaks",
            "target": {"entity_id": [leak, other]},
            "condition": "state_is",
            "value": "on",
        }
    )
    evaluator = CustomEvaluator(hass, spec)
    # The Zigbee watch reports the bridge (the manager says so).
    evaluator.coordinator_reported = lambda _: True
    await evaluator.async_start(lambda: None)
    assert evaluator.evaluate(NOW).ok is True
    freezer.move_to(NOW + timedelta(minutes=1))
    hass.states.async_set(BRIDGE_ENTITY, "off")
    hass.states.async_set(leak, "unavailable")
    within = evaluator.evaluate(NOW + timedelta(minutes=2))
    assert within.ok is True
    assert NOT_CHECKED not in within.reason
    assert evaluator.zigbee_held == ()
    past = evaluator.evaluate(NOW + timedelta(minutes=20))
    assert (past.ok, past.cant_only) == (True, False)
    assert past.reason.endswith(NOT_CHECKED)
    assert evaluator.hidden == [leak]
    assert evaluator.zigbee_held == (("Zigbee2MQTT Bridge", 1),)
    # The other one wet: the alarm, the bridge still named.
    hass.states.async_set(other, "on", {"device_class": "moisture"})
    wet = evaluator.evaluate(NOW + timedelta(minutes=21))
    assert wet.ok is False
    assert wet.reason.endswith(NOT_CHECKED)
    evaluator.stop()


async def test_who_hides_what(
    hass: HomeAssistant,
    z2m: SimpleZ2M,
    make_entry: Any,
) -> None:
    """A bridge offline hides what hangs off it; nothing else (a ZHA that never ran)."""
    leak, _ = sensors(hass, z2m)
    plain = (
        er.async_get(hass)
        .async_get_or_create("sensor", "fake", "plain", suggested_object_id="plain")
        .entity_id
    )
    view = zigbee_hidden(hass, [leak, plain, "sensor.nowhere"])
    assert (set(view.hidden), view.starting, view.running) == (
        {leak},
        frozenset(),
        frozenset(),
    )
    assert view.hidden[leak][:2] == (f"z2m:{z2m.bridge.id}", "Zigbee2MQTT Bridge")
    hass.states.async_set(BRIDGE_ENTITY, "on")
    assert zigbee_hidden(hass, [leak]) == ZigbeeView({}, running=frozenset({leak}))
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    assert zigbee_hidden(hass, [leak]) == ZigbeeView({}, starting=frozenset({leak}))
    z2m.mqtt.mock_state(hass, ConfigEntryState.LOADED)
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    zha_sensor = (
        er.async_get(hass)
        .async_get_or_create("binary_sensor", "zha", "door", config_entry=zha)
        .entity_id
    )
    hass.states.async_set(BRIDGE_ENTITY, "off")
    view = zigbee_hidden(hass, [zha_sensor, leak])
    # ZHA never seen running since the start: a leftover, hiding nothing (one
    # that stopped running hides its own: tests/test_v072_zha_hold.py).
    assert (set(view.hidden), view.starting, view.running) == (
        {leak},
        frozenset(),
        frozenset(),
    )
    # 0.7.2 review: one coordinator's integration starting holds back only
    # what is behind it (ZHA running here; the bridge's MQTT starting).
    zha.mock_state(hass, ConfigEntryState.LOADED)
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    assert zigbee_hidden(hass, [zha_sensor, leak]) == ZigbeeView(
        {}, starting=frozenset({leak}), running=frozenset({zha_sensor})
    )
    # Nothing it doesn't report hides anything.
    z2m.mqtt.mock_state(hass, ConfigEntryState.LOADED)
    assert zigbee_hidden(hass, [leak], lambda _: False) == ZigbeeView({})


async def test_device_health_tells_the_card_what_is_held(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Device health: past the bridge's grace, its devices held ("…: 2 devices not checked")."""

    devices_online(hass, z2m, "80")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry

    def health() -> dict[str, Any]:
        rows = entry.runtime_data.heartbeats.watches_payload()
        return next(r for r in rows if r["id"] == "device_health")

    assert "zigbee_held" not in health()
    freezer.move_to(NOW + timedelta(minutes=2))
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery):
        hass.states.async_set(entity_id, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=3))
    assert "zigbee_held" not in health()
    await at(hass, freezer, NOW + timedelta(minutes=5))
    assert health()["zigbee_held"] == [
        {"name": "Zigbee2MQTT Bridge", "count": 2, "unit": "devices"}
    ]
    # 0.7.2 QA: of how many in all (all of them here).
    assert health()["zigbee_total"] == 2
    await hass.config_entries.async_unload(entry.entry_id)


async def test_device_health_partly_held_says_the_rest_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
    make_entry: Any,
) -> None:
    """0.7.2 QA final: OK on a device outside Zigbee, the rest held: the card gets what it checked alone.

    Its status says "Not checked: 2 of 3 (Zigbee2MQTT Bridge offline)"; the
    reason without that part ("reason_checked") keeps the dialog from saying
    it three times.
    """
    shelly = make_entry("shelly")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=shelly.entry_id,
        identifiers={("shelly", "plug")},
        name="Shelly plug",
    )
    plug = (
        er.async_get(hass)
        .async_get_or_create(
            "switch", "shelly", "plug", device_id=device.id, config_entry=shelly
        )
        .entity_id
    )
    hass.states.async_set(plug, "on")
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "shelly",
            "plug_battery",
            device_id=device.id,
            config_entry=shelly,
            original_device_class="battery",
        )
        .entity_id
    )
    hass.states.async_set(
        battery, "90", {"device_class": "battery", "unit_of_measurement": "%"}
    )
    devices_online(hass, z2m, "80")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry

    def health() -> dict[str, Any]:
        rows = entry.runtime_data.heartbeats.watches_payload()
        return next(r for r in rows if r["id"] == "device_health")

    assert "reason_checked" not in health()
    freezer.move_to(NOW + timedelta(minutes=2))
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery):
        hass.states.async_set(entity_id, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=5))
    row = health()
    assert (row["state"], row["zigbee_total"]) == ("ok", 3)
    assert row["reason_checked"] == "1 device online, no low batteries"
    assert row["reason"] == (
        "1 device online, no low batteries. "
        "While Zigbee2MQTT Bridge is offline, devices not checked: 2"
    )
    # The plug offline too: failing, its problems said; not this.
    hass.states.async_set(plug, "unavailable")
    hass.states.async_set(battery, "unavailable")
    for minutes in (30, 90, 150):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    assert health()["state"] == "failing"
    assert "reason_checked" not in health()
    await hass.config_entries.async_unload(entry.entry_id)


def reported(ping: AsyncMock) -> dict[str, str]:
    """Each check's status in the last report."""
    body, _ = sent(ping)[-1]
    return {c["key"]: c["status"] for c in json.loads(body)["checks"]}


async def test_device_health_alone_counts_down_then_reports(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
    make_entry: Any,
) -> None:
    """0.7.2 QA final: no Zigbee watch, Device health the only one to report the bridge away.

    Past the bridge's 2 minutes it counts down to its own line ("Checking
    Zigbee2MQTT Bridge — offline, waiting …" on the card, never a quiet
    "Not checked" beside "All good"); at its offline time it reports
    "Zigbee2MQTT Bridge offline (since …), devices unreachable" to WatchFor.
    """
    shelly = make_entry("shelly")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=shelly.entry_id,
        identifiers={("shelly", "plug")},
        name="Shelly plug",
    )
    registry = er.async_get(hass)
    plug = registry.async_get_or_create(
        "switch", "shelly", "plug", device_id=device.id, config_entry=shelly
    ).entity_id
    battery = registry.async_get_or_create(
        "sensor",
        "shelly",
        "plug_battery",
        device_id=device.id,
        config_entry=shelly,
        original_device_class="battery",
    ).entity_id
    hass.states.async_set(plug, "on")
    hass.states.async_set(
        battery, "90", {"device_class": "battery", "unit_of_measurement": "%"}
    )
    devices_online(hass, z2m, "80")
    entry = zigbee_entry(mock_client)
    # The Zigbee watch off: Device health alone speaks for the bridge.
    entry = MockConfigEntry(
        domain=entry.domain,
        data=entry.data,
        options={
            **entry.options,
            CONF_PRESETS: {"alive": True, "device_health": True, "zigbee": False},
        },
        unique_id=entry.unique_id,
        title=entry.title,
    )
    manager = await start(hass, freezer, entry)

    def health() -> dict[str, Any]:
        rows = manager.watches_payload()
        return next(r for r in rows if r["id"] == "device_health")

    freezer.move_to(NOW + timedelta(minutes=2))
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery):
        hass.states.async_set(entity_id, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=5))
    row = health()
    assert (row["state"], row["pending"]) == ("unknown", "grace")
    assert (row["grace_name"], row["grace_what"]) == ("Zigbee2MQTT Bridge", "offline")
    assert row["grace_until"] == (NOW + timedelta(minutes=17)).isoformat()
    assert row["zigbee_held"][0]["count"] == 2
    assert "reason_checked" not in row
    # WatchFor is told nothing is wrong yet, as for any device offline less long.
    assert reported(home_ping)["devices_offline"] == "ok"
    for minutes in (17, 18):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    row = health()
    assert row["state"] == "failing"
    assert (
        "Zigbee2MQTT Bridge offline (since 12:02), devices unreachable: 2"
        in (row["reason"])
    )
    assert reported(home_ping)["devices_offline"] == "problem"
    await hass.config_entries.async_unload(entry.entry_id)
