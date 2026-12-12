"""Tests for plain-language texts and smart discovery."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    label_registry as lr,
)
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import describe
from custom_components.watchfor.discovery import async_discover, battery_count


@pytest.fixture(autouse=True)
async def utc(hass: HomeAssistant) -> None:
    """Texts show local time; use UTC to keep them predictable."""
    await hass.config.async_set_time_zone("UTC")


# ------------------------------------------------------------------ texts


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        ("en", "en"),
        ("en-GB", "en"),
        ("lt", "lt"),
        ("lt-LT", "lt"),
        ("de", "de"),
        ("de-CH", "de"),
        ("nl", "nl"),
        ("fr", "fr"),
        ("pl", "pl"),
        ("es", "es"),
        ("es-419", "es"),
        ("pt", "pt"),
        ("pt-BR", "pt-BR"),
        ("ru", "en"),
        ("", "en"),
    ],
)
async def test_language(hass: HomeAssistant, configured: str, expected: str) -> None:
    """The system language when the integration speaks it, English otherwise."""
    hass.config.language = configured
    assert describe.language(hass) == expected


def test_text_fallbacks() -> None:
    """Unknown languages fall back to English."""
    assert describe.text("en", "since", time="10:00") == "since 10:00"
    assert describe.text("lt", "since", time="10:00") == "nuo 10:00"
    assert describe.text("ru", "since", time="10:00") == "since 10:00"


def test_kind_name() -> None:
    """Known device classes have a human name in both languages."""
    assert describe.kind_name("en", None) is None
    assert describe.kind_name("en", "moisture") == "leak sensor"
    assert describe.kind_name("lt", "moisture") == "bet kuris nuotėkio jutiklis"
    assert describe.kind_name("lt", "battery") == "bet kuri baterija"
    assert describe.kind_name("lt", "door") == "bet kurios durys"
    assert describe.kind_name("en", "unknown_class") is None


def test_format_time_and_numbers() -> None:
    """Today shows the time only, other days the date too."""
    now = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)
    assert describe.format_time(None) == "?"
    assert (
        describe.format_time(datetime(2026, 12, 11, 9, 5, tzinfo=UTC), now) == "09:05"
    )
    assert (
        describe.format_time(datetime(2026, 12, 9, 9, 5, tzinfo=UTC), now)
        == "2026-12-09 09:05"
    )
    assert describe.format_number(20.0) == "20"
    assert describe.format_number(0.25) == "0.25"


def test_join_items() -> None:
    """More than five items are summarized."""
    items = [str(n) for n in range(7)]
    assert describe.join_items("en", items[:2]) == "0, 1"
    assert describe.join_items("en", items) == "0, 1, 2, 3, 4 and 2 more"
    assert describe.join_items("lt", items, limit=3) == "0, 1, 2 ir dar 4"


async def test_describe_target(
    hass: HomeAssistant,
    area_registry: ar.AreaRegistry,
    floor_registry: fr.FloorRegistry,
    label_registry: lr.LabelRegistry,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """One entity by name; several by kind and place."""
    garage = area_registry.async_create("Garage")
    ground = floor_registry.async_create("Ground floor")
    label = label_registry.async_create("Critical")
    entry = MockConfigEntry(domain="zha")
    entry.add_to_hass(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("zha", "d")}, name="Hub"
    )
    nameless = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("zha", "n")}
    )
    hass.states.async_set("binary_sensor.a", "off", {"device_class": "moisture"})
    entity_registry.async_get_or_create(
        "binary_sensor", "zha", "b", original_device_class="moisture"
    )
    hass.states.async_set("sensor.x", "1", {"friendly_name": "X"})

    target = {
        "area_id": [garage.id, "missing"],
        "floor_id": ground.floor_id,
        "label_id": [label.label_id],
        "device_id": [device.id, nameless.id, "gone"],
    }
    assert describe.describe_target(hass, "en", target, ["sensor.x"]) == "X"
    assert describe.describe_target(
        hass, "en", target, ["binary_sensor.a", "binary_sensor.zha_b"]
    ) == (
        # A device without a name of its own is named after its config entry.
        "any leak sensor in Garage, Ground floor, Critical, Hub, Mock Title"
    )
    assert (
        describe.describe_target(
            hass, "en", {}, ["binary_sensor.a", "sensor.x"], integration="zha"
        )
        == "any of 2 entities in zha"
    )
    assert describe.describe_target(hass, "en", {}, ["sensor.u", "sensor.v"]) == (
        "any of 2 entities"
    )
    assert describe.describe_target(hass, "lt", {}, []) == (
        "pasirinkti subjektai (kol kas nė vieno)"
    )


async def test_entity_name(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Friendly name, then registry name, then the entity id."""
    hass.states.async_set("sensor.a", "1", {"friendly_name": "Alpha"})
    hass.states.async_set("sensor.b", "1")
    gamma = entity_registry.async_get_or_create(
        "sensor", "zha", "c", original_name="Gamma"
    ).entity_id
    assert describe.entity_name(hass, "sensor.a") == "Alpha"
    assert describe.entity_name(hass, "sensor.b") == "sensor.b"
    assert describe.entity_name(hass, gamma) == "Gamma"
    assert describe.entity_name(hass, "sensor.none") == "sensor.none"


async def test_state_and_value_labels(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """States are translated like in the UI; failures fall back to raw."""
    assert await async_setup_component(hass, "binary_sensor", {})
    entity_registry.async_get_or_create("binary_sensor", "zha", "leak")
    leak = State("binary_sensor.zha_leak", "on", {"device_class": "moisture"})
    assert describe.state_label(hass, leak) == "Wet"
    assert describe.state_label(hass, State("binary_sensor.x", "off")) == "Off"
    with patch(
        "custom_components.watchfor.describe.async_translate_state",
        side_effect=KeyError("not loaded"),
    ):
        assert describe.state_label(hass, leak) == "on"

    hass.states.async_set("binary_sensor.a", "off", {"device_class": "moisture"})
    hass.states.async_set("binary_sensor.b", "off", {"device_class": "door"})
    assert describe.value_label(hass, [], "on") == "on"
    assert describe.value_label(hass, ["binary_sensor.a"], "on, off,") == "Wet, Dry"
    assert describe.value_label(hass, ["binary_sensor.a", "sensor.none"], "on") == (
        "Wet"
    )
    # Different labels for different entities: keep the raw value.
    assert describe.value_label(hass, ["binary_sensor.a", "binary_sensor.b"], "on") == (
        "on"
    )
    assert describe.value_label(hass, ["binary_sensor.a"], " , ") == " , "
    assert describe.value_label(hass, ["binary_sensor.a"], "on,on") == "Wet"


# -------------------------------------------------------------- discovery


async def test_discover_nothing(hass: HomeAssistant) -> None:
    """An empty home suggests nothing."""
    assert async_discover(hass) == []
    assert battery_count(hass) == 0


async def test_discover_suggestions(
    hass: HomeAssistant,
    area_registry: ar.AreaRegistry,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Leak, smoke, freezer, fridge, doors, garage and problem sensors."""
    entry = MockConfigEntry(domain="zha")
    entry.add_to_hass(hass)
    kitchen = area_registry.async_create("Kitchen freezer corner")
    basement = area_registry.async_create("Basement")
    freezer_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("zha", "fz")}, name="Chest"
    )
    fridge_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={("zha", "fr")},
        name="Probe",
        suggested_area="Basement",
    )
    device_registry.async_update_device(fridge_device.id, name_by_user="Fridge probe")
    plain_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("zha", "pl")}, name="Thermo"
    )

    def add(domain: str, uid: str, device_class: str | None, **kw: object) -> str:
        return entity_registry.async_get_or_create(
            domain,
            kw.pop("platform", "zha"),  # type: ignore[arg-type]
            uid,
            original_device_class=device_class,
            **kw,  # type: ignore[arg-type]
        ).entity_id

    add("binary_sensor", "leak1", "moisture")
    add("binary_sensor", "leak2", "moisture")
    add("binary_sensor", "smoke", "smoke")
    add("binary_sensor", "co", "carbon_monoxide")
    add("binary_sensor", "door", "door")
    add("binary_sensor", "window", "window")
    add("binary_sensor", "garage_bs", "garage_door")
    add("cover", "garage_cover", "garage")
    add("binary_sensor", "washer", "problem")
    add("binary_sensor", "motion", "motion")
    add("cover", "blind", "blind")
    freezer_by_area = add("sensor", "t1", "temperature")
    entity_registry.async_update_entity(freezer_by_area, area_id=kitchen.id)
    add("sensor", "t2", "temperature", device_id=freezer_device.id)
    add("sensor", "t3", "temperature", device_id=fridge_device.id)
    named = add("sensor", "t4", "temperature")
    hass.states.async_set(named, "4", {"friendly_name": "Šaldytuvas"})
    add("sensor", "t5", "temperature", device_id=plain_device.id)
    add("sensor", "t6", "temperature")
    # Not suggested: disabled, other platforms, diagnostic entities.
    off = add("binary_sensor", "leak_off", "moisture")
    entity_registry.async_update_entity(off, disabled_by=er.RegistryEntryDisabler.USER)
    add("binary_sensor", "leak_group", "moisture", platform="group")
    # A template binary sensor is often a home's only leak/door sensor.
    add("binary_sensor", "leak_tmpl", "moisture", platform="template")
    add(
        "binary_sensor",
        "leak_diag",
        "moisture",
        entity_category=EntityCategory.DIAGNOSTIC,
    )
    add("sensor", "battery", "battery", device_id=plain_device.id)
    add("sensor", "battery2", "battery", device_id=plain_device.id)

    suggestions = {s.key: s for s in async_discover(hass)}
    assert list(suggestions) == [
        "leak",
        "smoke",
        "freezer",
        "fridge",
        "doors",
        "garage",
        "problem",
    ]
    leak = suggestions["leak"]
    assert leak.label == "Water leak"
    assert leak.found == "leak sensors: 3"
    assert leak.count == 3
    # Translations of binary_sensor are not loaded here: the raw state shows.
    assert leak.preview == "Alert me if any leak sensor is on"
    assert leak.spec["condition"] == "state_is"
    assert leak.spec["severity"] == "critical"
    assert leak.spec["target"] == {
        "entity_id": [
            "binary_sensor.template_leak_tmpl",
            "binary_sensor.zha_leak1",
            "binary_sensor.zha_leak2",
        ]
    }
    assert suggestions["smoke"].count == 2
    assert suggestions["freezer"].count == 2
    assert suggestions["freezer"].spec["value"] == "-12"
    assert suggestions["fridge"].count == 2
    assert suggestions["doors"].count == 2
    assert suggestions["garage"].count == 2
    assert suggestions["garage"].spec["value"] == "on,open"
    assert suggestions["problem"].count == 1
    assert basement.name == "Basement"
    assert battery_count(hass) == 1

    hass.config.language = "lt"
    lithuanian = {s.key: s for s in async_discover(hass)}
    assert lithuanian["leak"].label == "Vandens nuotėkis"
    assert lithuanian["leak"].found == "nuotėkio jutiklių: 3"


@pytest.mark.parametrize(
    ("domain", "device_class", "value"),
    [("cover", "garage", "open"), ("binary_sensor", "garage_door", "on")],
)
async def test_discover_garage_value(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    domain: str,
    device_class: str,
    value: str,
) -> None:
    """A garage watch asks for the state its entities really use."""
    entity_registry.async_get_or_create(
        domain, "zha", "garage", original_device_class=device_class
    )
    (garage,) = async_discover(hass)
    assert garage.key == "garage"
    assert garage.spec["value"] == value


@pytest.mark.parametrize(
    ("lang", "key", "n", "text"),
    [
        ("en", "entity", 1, "1 entity"),
        ("en", "entity", 0, "0 entities"),
        ("en", "device", 21, "21 devices"),
        ("en", "battery_device", 1, "1 battery-powered device"),
        ("lt", "entity", 1, "1 subjektas"),
        ("lt", "entity", 21, "21 subjektas"),
        ("lt", "entity", 3, "3 subjektai"),
        ("lt", "entity", 22, "22 subjektai"),
        ("lt", "entity", 11, "11 subjektų"),
        ("lt", "entity", 15, "15 subjektų"),
        ("lt", "entity", 10, "10 subjektų"),
        ("lt", "device", 0, "0 prietaisų"),
        ("lt", "battery_device", 2, "2 prietaisai su baterijomis"),
        ("xx", "entity", 2, "2 entities"),
        ("en", "day", 1, "1 day"),
        ("en", "day", 7, "7 days"),
        ("lt", "day", 1, "1 dieną"),
        ("lt", "day", 12, "12 dienų"),
    ],
)
def test_plural(lang: str, key: str, n: int, text: str) -> None:
    """English one/other and Lithuanian one/few/other forms."""
    assert describe.plural(lang, key, n) == text


@pytest.mark.parametrize(
    ("lang", "rule", "monitor", "title"),
    [
        (
            "en",
            "Run Failed",
            "Home · Device health",
            "Home · Device health: Problem reported",
        ),
        (
            "lt",
            "Run Failed",
            "Namai · Nuotėkis",
            "Namai · Nuotėkis: Pranešta apie problemą",
        ),
        ("en", "Missed Schedule", None, "Missed Schedule"),
        ("en", None, "Shop", "Shop: HTTP 500"),
    ],
)
def test_incident_title(
    lang: str, rule: str | None, monitor: str | None, title: str
) -> None:
    """WatchFor's cron wording "Run Failed" reads as "Problem reported"."""
    from custom_components.watchfor.api import Incident  # noqa: PLC0415

    incident = Incident.from_api(
        {
            "id": 1,
            "message": "HTTP 500",
            "rule": {"name": rule} if rule else {},
            "monitor": {"id": "m", "name": monitor} if monitor else {},
        }
    )
    assert describe.incident_title(lang, incident) == title


@pytest.mark.parametrize(
    ("domain", "value", "stored"),
    [
        ("binary_sensor", " Open ", "on"),
        ("binary_sensor", "closed", "off"),
        ("binary_sensor", "wet", "on"),
        ("binary_sensor", "custom", "custom"),
        ("cover", " open", "open"),
    ],
)
def test_normalize_state_value(domain: str, value: str, stored: str) -> None:
    """A binary sensor stores on/off whatever word the UI shows."""
    assert describe.normalize_state_value(domain, value) == stored
