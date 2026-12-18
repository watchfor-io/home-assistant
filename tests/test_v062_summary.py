"""0.6.2: a watch's problem summary reads "Bathroom leak sensor: wet"."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import describe
from custom_components.watchfor.const import (
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_WATCHES,
)
from custom_components.watchfor.watches import CustomEvaluator, sensor_names

from .conftest import NOW, MockClient, entry_options, make_config_entry, setup_entry
from .home_contract import sender_issues
from .test_home import home_entry_data, home_ping, passes, sent, settle  # noqa: F401
from .test_watches import frozen, spec, started  # noqa: F401


def test_problems_join_within_the_budget() -> None:
    """Every sensor that fits, then "+N more"; the first one always."""
    items = [f"Leak sensor {n}: wet" for n in range(1, 13)]
    joined = describe.join_problems("en", items, budget=60)
    assert joined == (
        "Leak sensor 1: wet · Leak sensor 2: wet · Leak sensor 3: wet · +9 more"
    )
    assert describe.join_problems("en", items[:2]) == (
        "Leak sensor 1: wet · Leak sensor 2: wet"
    )
    long = "x" * 300
    assert describe.join_problems("en", [long, "B: wet"]) == f"{long} · +1 more"
    assert describe.join_problems("lt", items, budget=20).endswith(" · dar +11")
    # One more, several more: the language's plural (French "autre").
    assert describe.join_problems("fr", ["A : mouillé", "B : mouillé"], budget=5) == (
        "A : mouillé · +1 autre"
    )
    assert describe.join_problems("fr", items[:3], budget=5).endswith(" · +2 autres")


def test_a_state_reads_as_a_word() -> None:
    """Lowercase in a sentence; an abbreviation stays as it is."""
    assert describe.lower_state("Wet") == "wet"
    assert describe.lower_state("Not home") == "not home"
    assert describe.lower_state("UV") == "UV"
    assert describe.lower_state("") == ""


async def test_sensors_by_their_device_names(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """The device's name; the full name when that would be ambiguous or renamed."""
    owner = MockConfigEntry(domain="mqtt")
    owner.add_to_hass(hass)

    def sensor(device_name: str | None, object_id: str, full: str) -> str:
        device_id = None
        if device_name:
            device_id = device_registry.async_get_or_create(
                config_entry_id=owner.entry_id,
                identifiers={("mqtt", device_name)},
                name=device_name,
            ).id
        entity_id = entity_registry.async_get_or_create(
            "binary_sensor",
            "mqtt",
            object_id,
            device_id=device_id,
            config_entry=owner,
            suggested_object_id=object_id,
        ).entity_id
        hass.states.async_set(entity_id, "off", {"friendly_name": full})
        return entity_id

    bath = sensor("Bathroom leak sensor", "bath", "Bathroom leak sensor Water leak")
    kitchen = sensor("Kitchen leak sensor", "kitchen", "Kitchen leak sensor Water leak")
    multi_a = sensor("Multi sensor", "multi_a", "Multi sensor Water leak")
    multi_b = sensor("Multi sensor", "multi_b", "Multi sensor Tamper")
    loose = sensor(None, "loose", "Garage leak")
    renamed = sensor("Laundry leak sensor", "laundry", "Washer leak")
    entity_registry.async_update_entity(renamed, name="Washer leak")
    other = sensor("Attic sensor", "attic", "Leak in the attic")
    # Starts with the device's name, but not as a word of it.
    hallway = sensor("Hall", "hallway", "Hallway closet leak")
    names = sensor_names(
        hass, [bath, kitchen, multi_a, multi_b, loose, renamed, other, hallway]
    )
    assert names == {
        bath: "Bathroom leak sensor",
        kitchen: "Kitchen leak sensor",
        # Two on one device: their own names.
        multi_a: "Multi sensor Water leak",
        multi_b: "Multi sensor Tamper",
        # No device; renamed by the user; not named after its device.
        loose: "Garage leak",
        renamed: "Washer leak",
        other: "Leak in the attic",
        hallway: "Hallway closet leak",
    }


async def test_a_leak_watch_names_its_sensors(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """ "Bathroom leak sensor: wet · Kitchen leak sensor: wet" (HA's word for on)."""
    assert await async_setup_component(hass, "binary_sensor", {})
    owner = MockConfigEntry(domain="mqtt")
    owner.add_to_hass(hass)
    ids = []
    for name in ("Bathroom leak sensor", "Kitchen leak sensor"):
        device = device_registry.async_get_or_create(
            config_entry_id=owner.entry_id, identifiers={("mqtt", name)}, name=name
        )
        entity_id = entity_registry.async_get_or_create(
            "binary_sensor",
            "mqtt",
            name,
            device_id=device.id,
            config_entry=owner,
            original_device_class="moisture",
        ).entity_id
        hass.states.async_set(
            entity_id,
            "on",
            {"friendly_name": f"{name} Water leak", "device_class": "moisture"},
        )
        ids.append(entity_id)
    leak = spec(target={"entity_id": ids}, condition="state_is", value="on")
    evaluator, _, _ = await started(CustomEvaluator(hass, leak))
    result = evaluator.evaluate(NOW)
    assert result.reason == "Bathroom leak sensor: wet · Kitchen leak sensor: wet"
    assert [i.name for i in result.items] == [
        "Bathroom leak sensor",
        "Kitchen leak sensor",
    ]
    evaluator.stop()


def test_french_has_one_kind_of_space_before_a_colon() -> None:
    """A plain space before ":" in every French text (never a no-break one)."""
    texts = describe._TEXTS["fr"]
    assert not [k for k, v in texts.items() if "\u00a0:" in v or "\u202f:" in v]


# --------------------------------------------------- reviewer's probe (#30)


FREEZER = {
    "id": "fffffffffff1",
    "name": "Freezer",
    "target": {"entity_id": ["sensor.chest_freezer_temperature"]},
    "condition": "above",
    "value": -15,
    "severity": "warning",
}
LEAK_WATCH = {
    "id": "aaaaaaaaaaa1",
    "name": "Leak",
    "target": {
        "entity_id": [
            "binary_sensor.bathroom_leak_sensor_water_leak",
            "binary_sensor.odd",
        ]
    },
    "condition": "state_is",
    "value": "on",
    "severity": "critical",
    "group": "safety",
}


async def _home_with_sensors(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, *, private: bool = False
) -> MockConfigEntry:
    owner = MockConfigEntry(domain="fake")
    owner.add_to_hass(hass)
    owner.mock_state(hass, ConfigEntryState.LOADED)
    devices, entities = dr.async_get(hass), er.async_get(hass)
    leak = devices.async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("fake", "leak")},
        name="Bathroom leak sensor",
    )
    entities.async_get_or_create(
        "binary_sensor",
        "fake",
        "leak",
        device_id=leak.id,
        config_entry=owner,
        original_device_class="moisture",
        suggested_object_id="bathroom_leak_sensor_water_leak",
        has_entity_name=True,
        original_name="Water leak",
    )
    hall = devices.async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("fake", "odd")}, name="Hall"
    )
    entities.async_get_or_create(
        "binary_sensor",
        "fake",
        "odd",
        device_id=hall.id,
        config_entry=owner,
        original_device_class="moisture",
        suggested_object_id="odd",
        original_name="Hallway closet leak",
    )
    chest = devices.async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("fake", "fz")},
        name="Chest freezer",
    )
    entities.async_get_or_create(
        "sensor",
        "fake",
        "fz",
        device_id=chest.id,
        config_entry=owner,
        suggested_object_id="chest_freezer_temperature",
        has_entity_name=True,
        original_name="Temperature",
    )
    hass.states.async_set(
        "binary_sensor.bathroom_leak_sensor_water_leak",
        "off",
        {
            "friendly_name": "Bathroom leak sensor Water leak",
            "device_class": "moisture",
        },
    )
    hass.states.async_set(
        "binary_sensor.odd",
        "off",
        {"friendly_name": "Hallway closet leak", "device_class": "moisture"},
    )
    hass.states.async_set(
        "sensor.chest_freezer_temperature",
        "-20",
        {"friendly_name": "Chest freezer Temperature", "unit_of_measurement": "°C"},
    )
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [LEAK_WATCH, FREEZER]}
    )
    if private:
        options[CONF_PRIVATE_MODE] = True
    await setup_entry(
        hass,
        make_config_entry(data=home_entry_data(private_sent=private), options=options),
    )
    await settle(hass, freezer, 3)
    await settle(hass, freezer, 10)
    await passes(hass, freezer, 6)
    return owner


async def test_the_home_report_names_sensors_like_a_sentence(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The home's leak check: "Bathroom leak sensor: wet · Hallway closet leak: wet"."""
    owner = await _home_with_sensors(hass, freezer)
    for entity_id, name in (
        (
            "binary_sensor.bathroom_leak_sensor_water_leak",
            "Bathroom leak sensor Water leak",
        ),
        ("binary_sensor.odd", "Hallway closet leak"),
    ):
        hass.states.async_set(
            entity_id, "on", {"friendly_name": name, "device_class": "moisture"}
        )
    await passes(hass, freezer, 6)
    body, _ = sent(home_ping)[-1]
    assert sender_issues(body) == []
    leak = next(c for c in json.loads(body)["checks"] if c["group"] == "safety")
    assert leak["summary"] == "Bathroom leak sensor: wet · Hallway closet leak: wet"
    assert [i["name"] for i in leak["items"]] == [
        "Bathroom leak sensor",
        "Hallway closet leak",
    ]
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_private_reports_name_no_sensor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Private mode: no sensor or device name in any report (counts only)."""
    owner = await _home_with_sensors(hass, freezer, private=True)
    hass.states.async_set(
        "binary_sensor.bathroom_leak_sensor_water_leak",
        "on",
        {
            "friendly_name": "Bathroom leak sensor Water leak",
            "device_class": "moisture",
        },
    )
    await passes(hass, freezer, 6)
    bodies = [body for body, _ in sent(home_ping)]
    assert all(sender_issues(body) == [] for body in bodies)
    names = ("Bathroom", "Hallway", "Hall", "Chest", "freezer", "Freezer")
    assert not [n for body in bodies for n in names if n in body]
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)
