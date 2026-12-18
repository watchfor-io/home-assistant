"""0.6.2: a watch's problem summary reads "Bathroom leak sensor: wet"."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import describe
from custom_components.watchfor.watches import CustomEvaluator, sensor_names

from .conftest import NOW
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
    assert describe.join_problems("lt", items, budget=20).endswith(" · + dar 11")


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
    names = sensor_names(hass, [bath, kitchen, multi_a, multi_b, loose, renamed, other])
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
