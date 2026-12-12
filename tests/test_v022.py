"""0.2.2: device health's battery scope, the quick choice and the scope shown on the card."""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.watches import DeviceHealthEvaluator

from .conftest import NOW, MockClient, entry_options, make_config_entry, setup_entry


@pytest.fixture
def make_entry(hass: HomeAssistant) -> Generator[Callable[..., MockConfigEntry]]:
    """Config entries of other integrations (loaded unless asked)."""
    made: list[MockConfigEntry] = []

    def make(
        domain: str, state: ConfigEntryState = ConfigEntryState.LOADED
    ) -> MockConfigEntry:
        entry = MockConfigEntry(domain=domain, title=domain.upper())
        entry.add_to_hass(hass)
        entry.mock_state(hass, state)
        made.append(entry)
        return entry

    yield make
    for entry in made:
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
def home(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Callable[..., MockConfigEntry],
) -> dict[str, str]:
    """A Zigbee (ZHA) sensor, an MQTT sensor and a phone, all with low batteries."""
    batteries: dict[str, str] = {}
    for domain, name in (
        ("zha", "Bathroom TH"),
        ("mqtt", "Door"),
        ("mobile_app", "Phone"),
    ):
        entry = make_entry(domain)
        device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(domain, name)}, name=name
        )
        battery = entity_registry.async_get_or_create(
            "sensor",
            domain,
            f"{name}_battery",
            device_id=device.id,
            config_entry=entry,
            original_device_class="battery",
        ).entity_id
        hass.states.async_set(battery, "3")
        batteries[domain] = battery
    return batteries


async def _evaluate(
    hass: HomeAssistant, options: dict[str, Any]
) -> tuple[str, dict[str, int]]:
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {"battery_threshold": 20, **options}
    )
    result = evaluator.evaluate(NOW)
    return result.reason or "", evaluator.scope


@pytest.mark.usefixtures("home")
async def test_battery_scope(hass: HomeAssistant) -> None:
    """Existing setups: batteries follow the device list. New: phones left out."""
    reason, scope = await _evaluate(hass, {})
    assert "Phone" in reason
    assert "Bathroom TH" in reason
    assert scope == {"integrations": 3, "watched": 3, "batteries": 3}

    reason, scope = await _evaluate(
        hass, {"battery_integrations_excluded": ["mobile_app"]}
    )
    assert "Phone" not in reason
    assert "Bathroom TH" in reason
    assert scope == {"integrations": 3, "watched": 3, "batteries": 2}

    # The device list still wins: ZHA left out there means no ZHA batteries either.
    reason, scope = await _evaluate(
        hass,
        {
            "device_integrations_excluded": ["zha"],
            "battery_integrations_excluded": ["mobile_app"],
        },
    )
    assert reason == "Low batteries (1): Door 3 %"
    assert scope == {"integrations": 3, "watched": 2, "batteries": 1}


async def _open_devices(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "devices"}
    )


@pytest.mark.usefixtures("home")
@pytest.mark.parametrize(
    ("quick", "devices", "batteries"),
    [
        ("keep", ["mqtt", "zha", "mobile_app"], ["mqtt", "zha"]),
        ("only_mqtt", ["mobile_app", "zha"], ["mobile_app", "zha"]),
        ("none", ["mobile_app", "mqtt", "zha"], ["mobile_app", "mqtt", "zha"]),
        ("all", [], []),
    ],
)
async def test_options_quick_choice(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    quick: str,
    devices: list[str],
    batteries: list[str],
) -> None:
    """The quick choice replaces both lists; "keep" uses the ticks."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    result = await _open_devices(hass, entry)
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["scope_quick"].default() == "keep"
    # An entry from before 0.2.2: the battery list starts as the device list.
    assert sorted(schema["battery_integrations"].default()) == sorted(
        schema["device_integrations"].default()
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "scope_quick": quick,
            "device_integrations": ["mqtt", "zha", "mobile_app"],
            "battery_integrations": ["mqtt", "zha"],
            "ignore_orphaned": True,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    excluded = entry.options["device_integrations_excluded"]
    battery_excluded = entry.options["battery_integrations_excluded"]
    listed = {"mobile_app", "mqtt", "zha"}
    if quick == "keep":
        assert not listed & set(excluded)
        assert set(battery_excluded) & listed == {"mobile_app"}
    else:
        assert set(excluded) & listed == set(devices)
        assert set(battery_excluded) & listed == set(batteries)


async def test_card_shows_the_scope(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home: dict[str, str],
) -> None:
    """The device health watch tells the card how many integrations it covers."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(battery_integrations_excluded=["mobile_app"])
        ),
    )
    watches = entry.runtime_data.heartbeats.watches_payload()
    health = next(w for w in watches if w["id"] == "device_health")
    assert health["scope"]["batteries"] == health["scope"]["watched"] - 1
    assert all("scope" not in w for w in watches if w["id"] != "device_health")
