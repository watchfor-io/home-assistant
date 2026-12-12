"""People, phones and places never leave the house by accident."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.watches import (
    CustomEvaluator,
    WatchSpec,
    explicit_entities,
    is_sensitive,
    resolve_entities,
    watch_has_sensitive,
)


def _spec(**kwargs: Any) -> WatchSpec:
    return WatchSpec.from_dict({"id": "p1", "name": "P", **kwargs})


async def test_is_sensitive(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """People, trackers, zones and location sensors are sensitive."""
    assert is_sensitive(hass, "person.anna")
    assert is_sensitive(hass, "device_tracker.phone")
    assert is_sensitive(hass, "zone.work")
    assert is_sensitive(hass, "sensor.phone_geocoded_location")
    assert is_sensitive(hass, "sensor.car_location")
    entry = entity_registry.async_get_or_create(
        "sensor", "mobile_app", "abc_geocoded_location", suggested_object_id="where"
    )
    assert is_sensitive(hass, entry.entity_id)
    hass.states.async_set("sensor.tracker_gps", "3", {"latitude": 1, "longitude": 2})
    assert is_sensitive(hass, "sensor.tracker_gps")
    hass.states.async_set("sensor.temperature", "21")
    assert not is_sensitive(hass, "sensor.temperature")
    assert not is_sensitive(hass, "sensor.unknown_entity")
    assert not is_sensitive(hass, "binary_sensor.door")
    assert explicit_entities({"entity_id": "person.anna"}) == {"person.anna"}
    assert explicit_entities({}) == set()


async def test_area_expansion_skips_people_and_places(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    area_registry: ar.AreaRegistry,
) -> None:
    """An area never pulls in people, phones or location sensors."""
    hall = area_registry.async_create("Hall")
    ids = {}
    for domain, unique in (
        ("sensor", "temp"),
        ("person", "anna"),
        ("device_tracker", "phone"),
        ("sensor", "phone_geocoded_location"),
    ):
        entry = entity_registry.async_get_or_create(domain, "demo", unique)
        entity_registry.async_update_entity(entry.entity_id, area_id=hall.id)
        ids[unique] = entry.entity_id
    assert resolve_entities(hass, {"area_id": [hall.id]}) == {ids["temp"]}
    # Integration-only targets skip them too.
    assert resolve_entities(hass, {}, "demo") == {ids["temp"]}
    # Picked one by one: included.
    picked = resolve_entities(hass, {"area_id": [hall.id], "entity_id": [ids["anna"]]})
    assert picked == {ids["temp"], ids["anna"]}

    # The live tracker applies the same rule.
    evaluator = CustomEvaluator(
        hass, _spec(target={"area_id": [hall.id]}, condition="unavailable")
    )
    await evaluator.async_start(MagicMock(), MagicMock())
    assert evaluator.entity_ids == {ids["temp"]}
    evaluator.stop()


async def test_private_reasons_hide_values(hass: HomeAssistant) -> None:
    """Explicitly picked people and places: only 'matches the rule' is sent."""
    hass.states.async_set("person.anna", "work_office_42", {"friendly_name": "Anna"})
    hass.states.async_set(
        "sensor.car_gps",
        "57",
        {"friendly_name": "Car", "latitude": 54.7, "longitude": 25.3},
    )
    hass.states.async_set("sensor.box", "x", {"friendly_name": "Box", "latitude": "1"})
    cases = [
        (
            _spec(
                target={"entity_id": ["person.anna"]},
                condition="state_not",
                value="home",
            ),
            "Anna",
        ),
        (
            _spec(
                target={"entity_id": ["person.anna"]},
                condition="state_is",
                value="work_office_42",
            ),
            "Anna",
        ),
        (
            _spec(
                target={"entity_id": ["sensor.car_gps"]}, condition="above", value="1"
            ),
            "Car",
        ),
        (
            _spec(
                target={"entity_id": ["sensor.box"]},
                condition="attribute_is",
                attribute="latitude",
                value="1",
            ),
            "Box",
        ),
    ]
    for spec, name in cases:
        evaluator = CustomEvaluator(hass, spec)
        evaluator.entity_ids = set(explicit_entities(spec.target))
        result = evaluator.evaluate(dt_util.utcnow())
        assert result.ok is False
        assert result.reason == f"Problems (1): {name}: matches the rule"
        assert "work_office_42" not in result.reason
        assert "54.7" not in result.reason
    assert watch_has_sensitive(hass, cases[0][0])
    assert watch_has_sensitive(hass, _spec(target={}, attribute="Latitude"))
    assert not watch_has_sensitive(hass, _spec(target={"entity_id": ["sensor.x"]}))


async def test_flow_blocks_location_attributes_and_notes_privacy(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Location attributes are refused; a person gets a privacy note."""
    hass.states.async_set("person.anna", "home", {"friendly_name": "Anna"})
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_watch"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "name": "Anna away",
            "target": {"entity_id": ["person.anna"]},
            "condition": "attribute_is",
        },
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "attribute": "latitude",
            "value": "1",
            "for_minutes": 0,
            "severity": "warning",
        },
    )
    assert result["errors"] == {"attribute": "attribute_private"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "attribute": "source",
            "value": "gps",
            "for_minutes": 0,
            "severity": "warning",
        },
    )
    # The private variant of the confirm step carries the 🔒 note (translated).
    assert result["step_id"] == "watch_confirm_private"
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert init_integration.options["watches"][-1]["attribute"] == "source"
