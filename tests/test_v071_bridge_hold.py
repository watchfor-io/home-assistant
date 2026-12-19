"""0.7.1 QA batch 10: a Zigbee bridge going away never closes an incident.

Reproduced on stage: the Zigbee2MQTT bridge went unavailable and Device
health read "OK · Nothing to check" at once (inside the bridge's 2-minute
grace, and green after it); the Low batteries incident resolved 15 s later
and a new one opened when the bridge came back. Now, while the bridge is
away, its devices keep their last verdict, in the report and on the card:

- a low battery behind it stays the same problem (never resolved, never
  reopened when the bridge is back);
- a check left with only the bridge's devices is "not checked" (unknown to
  WatchFor, "zigbee_waiting"), held, never OK; the card reads "Checking"
  within the bridge's grace ("zigbee_waiting") and grey "Not checked" after
  it ("zigbee_away", the card only);
- a mixed home keeps judging its other devices and keeps the held ones.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_PRESETS, CONF_WATCHES
from custom_components.watchfor.watches import DeviceHealthEvaluator

from .conftest import (
    NOW,
    MockClient,
    entry_options,
    make_config_entry,
    make_home,
    setup_entry,
)
from .home_contract import sender_issues
from .test_home import home_entry_data, home_ping, sent  # noqa: F401
from .test_v071_restart import at, shown
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

DEVICE_CHECKS = ("devices_offline", "batteries_low", "batteries_critical")
PENDING = ["check_pending"]
NOTE = "While Zigbee2MQTT Bridge is offline, devices not checked: 2"


def zigbee_entry(mock_client: MockClient) -> MockConfigEntry:
    """A registered home with Device health and the Zigbee watch.

    Its server takes why a check is unknown (README §7.1).
    """
    for answer in ("get_home", "create_home", "rename_home"):
        getattr(mock_client, answer).side_effect = None
        getattr(mock_client, answer).return_value = make_home(features=PENDING)
    return make_config_entry(
        data=home_entry_data(features=PENDING),
        options=entry_options(
            **{
                CONF_PRESETS: {"alive": True, "device_health": True, "zigbee": True},
                CONF_WATCHES: [],
            }
        ),
    )


def online(hass: HomeAssistant, z2m: SimpleZ2M, battery: str) -> None:
    """The bridge up, its devices reporting."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "120")
    hass.states.async_set(z2m.battery, battery)


def away(hass: HomeAssistant, z2m: SimpleZ2M) -> None:
    """The bridge away: Zigbee2MQTT marks every entity of it unavailable."""
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery):
        hass.states.async_set(entity_id, "unavailable")


def reports(ping: AsyncMock, since: int = 0) -> list[dict[str, dict[str, Any]]]:
    """Every report's device checks (by key), each checked against the contract."""
    docs = []
    for body, _ in sent(ping)[since:]:
        assert sender_issues(body) == []
        docs.append(
            {
                c["key"]: c
                for c in json.loads(body)["checks"]
                if c["key"] in DEVICE_CHECKS
            }
        )
    return docs


async def start(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MockConfigEntry
) -> Any:
    """Set the entry up at NOW (Home Assistant running), its first report sent."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    await setup_entry(hass, entry)
    await at(hass, freezer, NOW + timedelta(minutes=1))
    return entry.runtime_data.heartbeats


async def test_a_bridge_away_never_closes_low_batteries(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """The stage case: an open Low batteries problem, the bridge away and back."""
    online(hass, z2m, "15")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry
    home = manager.home
    (first,) = reports(home_ping)[-1:]
    assert first["batteries_low"]["status"] == "problem"
    assert first["batteries_low"]["summary"] == "Front door: 15 %"
    episode = home._tracks["batteries_low"].problem_since
    assert episode is not None
    count = len(sent(home_ping))

    away(hass, z2m)
    # Inside the bridge's grace and well after it.
    for later in (
        timedelta(minutes=1, seconds=30),
        timedelta(minutes=2, seconds=30),
        timedelta(minutes=10),
        timedelta(minutes=30),
    ):
        await at(hass, freezer, NOW + later)
        card = shown(hass, entry, "device_health")
        # Its last verdict on the card too: the low battery, never "OK".
        assert card["state"] == "failing", later
        assert [i["name"] for i in card["items"]] == ["Front door"]
        assert card["reason"].startswith("Front door: 15 %")
    away_reports = reports(home_ping, count)
    assert away_reports
    for doc in away_reports:
        low = doc["batteries_low"]
        assert low["status"] == "problem"
        assert low["summary"] == "Front door: 15 %"
        assert [i["name"] for i in low["items"] if not i["ok"]] == ["Front door"]
        # Nothing else checkable: not checked, never OK.
        for key in ("devices_offline", "batteries_critical"):
            assert (doc[key]["status"], doc[key]["pending"]) == (
                "unknown",
                "zigbee_waiting",
            )
    assert away_reports[-1]["devices_offline"]["summary"] == NOTE
    count = len(sent(home_ping))

    # Back, the battery as it was: the same problem, never a new one.
    online(hass, z2m, "15")
    await at(hass, freezer, NOW + timedelta(minutes=31))
    await at(hass, freezer, NOW + timedelta(minutes=32))
    back = reports(home_ping, count)
    assert back
    assert all(doc["batteries_low"]["status"] == "problem" for doc in back)
    assert back[-1]["devices_offline"]["status"] == "ok"
    assert home._tracks["batteries_low"].problem_since == episode
    assert home._tracks["batteries_low"].last is None
    assert shown(hass, entry, "device_health")["state"] == "failing"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_nothing_left_to_check_is_held_grey(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Only the bridge's devices, all fine: "not checked" while it's away, never OK."""
    online(hass, z2m, "80")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry
    assert {k: c["status"] for k, c in reports(home_ping)[-1].items()} == dict.fromkeys(
        DEVICE_CHECKS, "ok"
    )
    count = len(sent(home_ping))

    away(hass, z2m)
    # Away from NOW + 1 min, its grace 2 min.
    for later, pending in (
        # Within the bridge's grace: "Checking" (a blip, Zigbee2MQTT restarting).
        (timedelta(minutes=1, seconds=30), "zigbee_waiting"),
        (timedelta(minutes=2, seconds=50), "zigbee_waiting"),
        # After it (from the next minute's check): "Not checked" (the card
        # only; WatchFor reads its own code).
        (timedelta(minutes=4, seconds=10), "zigbee_away"),
        (timedelta(minutes=10), "zigbee_away"),
    ):
        await at(hass, freezer, NOW + later)
        card = shown(hass, entry, "device_health")
        # Grey with what isn't checked (at once, also inside the grace).
        assert (card["state"], card["pending"], card["reason"]) == (
            "unknown",
            pending,
            NOTE,
        ), later
    away_reports = reports(home_ping, count)
    assert away_reports
    for doc in away_reports:
        for key in DEVICE_CHECKS:
            assert (doc[key]["status"], doc[key]["pending"], doc[key]["summary"]) == (
                "unknown",
                "zigbee_waiting",
                NOTE,
            )

    # Back: judged again.
    count = len(sent(home_ping))
    online(hass, z2m, "80")
    await at(hass, freezer, NOW + timedelta(minutes=11))
    card = shown(hass, entry, "device_health")
    assert (card["state"], card.get("pending")) == ("ok", None)
    assert {k: c["status"] for k, c in reports(home_ping, count)[-1].items()} == (
        dict.fromkeys(DEVICE_CHECKS, "ok")
    )
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_mixed_home_keeps_judging_the_others(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Any,
    z2m: SimpleZ2M,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Other devices still count; the bridge's problems are kept, never dropped."""
    hue = make_entry("hue")
    lamp = device_registry.async_get_or_create(
        config_entry_id=hue.entry_id, identifiers={("hue", "lamp")}, name="Lamp"
    )
    lamp_entity = entity_registry.async_get_or_create(
        "light", "hue", "lamp", device_id=lamp.id, config_entry=hue
    ).entity_id
    remote = device_registry.async_get_or_create(
        config_entry_id=hue.entry_id, identifiers={("hue", "remote")}, name="Remote"
    )
    remote_battery = entity_registry.async_get_or_create(
        "sensor",
        "hue",
        "remote_battery",
        device_id=remote.id,
        config_entry=hue,
        original_device_class="battery",
    ).entity_id
    hass.states.async_set(lamp_entity, "on")
    hass.states.async_set(remote_battery, "90")
    # The bridge up: its door battery low, the plug offline for a while.
    hass.states.async_set(BRIDGE_ENTITY, "on")
    front, plug = z2m.devices["Front door"], z2m.devices["Kitchen plug"]
    hass.states.async_set(front, "120")
    hass.states.async_set(plug, "unavailable")
    hass.states.async_set(z2m.battery, "15")
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await evaluator.async_start(MagicMock())
    later = NOW + timedelta(hours=1)
    before = evaluator.evaluate(later)
    assert before.reason == "Kitchen plug: offline. Front door: 15 %"
    plug_since = next(i for i in before.items if i.name == "Kitchen plug").since

    # Away: the plug and the battery keep their last verdict; the others
    # are judged as ever (the remote's battery runs low now).
    away(hass, z2m)
    hass.states.async_set(remote_battery, "12")
    result = evaluator.evaluate(later + timedelta(minutes=5))
    assert result.ok is False
    assert result.reason == (
        f"Kitchen plug: offline. Front door: 15 % · Remote: 12 %. {NOTE}"
    )
    split = evaluator.split
    assert split.low == ("Front door: 15 %", "Remote: 12 %")
    assert split.offline == ("Kitchen plug: offline",)
    assert (split.devices, split.devices_held, split.batteries_held) == (
        2,
        False,
        False,
    )
    # The lamp goes offline (judged), and comes back.
    hass.states.async_set(lamp_entity, "unavailable")
    result = evaluator.evaluate(later + timedelta(minutes=30))
    assert result.reason.startswith("Kitchen plug: offline · Lamp: offline")
    hass.states.async_set(lamp_entity, "on")
    hass.states.async_set(remote_battery, "90")
    result = evaluator.evaluate(later + timedelta(minutes=35))
    # The others fine again: only the held problems are left (never "OK").
    assert result.reason == f"Kitchen plug: offline. Front door: 15 %. {NOTE}"

    # Back, the plug still offline (its state written anew): the same
    # problem at once, never "offline, waiting" (which would close it).
    freezer.move_to(later + timedelta(minutes=39))
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(plug, "unknown")
    hass.states.async_set(plug, "unavailable")
    hass.states.async_set(front, "120")
    hass.states.async_set(z2m.battery, "15")
    result = evaluator.evaluate(later + timedelta(minutes=40))
    assert result.reason == "Kitchen plug: offline. Front door: 15 %"
    item = next(i for i in result.items if i.name == "Kitchen plug")
    assert item.since == plug_since
    evaluator.stop()


async def test_a_low_binary_battery_is_kept_while_the_bridge_is_away(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    z2m: SimpleZ2M,
) -> None:
    """No level to remember ("low" or not): its last verdict holds, until replaced."""
    low = entity_registry.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "plug_battery_low",
        device_id=z2m.device_ids["Kitchen plug"],
        config_entry=z2m.mqtt,
        original_device_class="battery",
    ).entity_id
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(low, "on")
    hass.states.async_set(z2m.battery, "80")
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await evaluator.async_start(MagicMock())
    later: datetime = NOW + timedelta(hours=1)
    assert evaluator.evaluate(later).reason.endswith("Kitchen plug: battery low")
    away(hass, z2m)
    hass.states.async_set(low, "unavailable")
    result = evaluator.evaluate(later + timedelta(minutes=5))
    assert result.ok is False
    assert evaluator.split.low == ("Kitchen plug: battery low",)
    # Ignored until replaced meanwhile: no longer held as a problem (and the
    # bridge away past its grace: "Not checked" on the card).
    evaluator.snoozed_batteries.add(low)
    result = evaluator.evaluate(later + timedelta(minutes=6))
    assert (result.ok, result.pending, result.reason) == (
        None,
        "zigbee_away",
        NOTE,
    )
    evaluator.stop()


async def test_placeholders_after_a_start_keep_the_last_level(
    hass: HomeAssistant,
    z2m: SimpleZ2M,
) -> None:
    """Zigbee2MQTT away at a start: its restored placeholders, at their last level."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(z2m.battery, "15")
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await evaluator.async_start(MagicMock())
    later = NOW + timedelta(hours=1)
    assert evaluator.evaluate(later).ok is False
    # A new run (a restart): only the level remembered, no verdict yet.
    evaluator.stop()
    restored = {"restored": True}
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery):
        hass.states.async_set(entity_id, "unavailable", restored)
    again = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    again.memory = evaluator.memory
    await again.async_start(MagicMock())
    result = again.evaluate(later + timedelta(minutes=5))
    assert result.ok is False
    assert again.split.low == ("Front door: 15 %",)
    again.stop()
