"""Settings the dashboard changes in place: admin only, options-flow rules, reload."""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
import pytest
from pytest_homeassistant.common import MockConfigEntry, MockUser
from pytest_homeassistant.typing import WebSocketGenerator

from .conftest import MockClient, entry_options, make_config_entry, setup_entry


@pytest.fixture
def others(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry
) -> Generator[Callable[[str], str]]:
    """Other integrations with one device each; returns the device id."""
    made: list[MockConfigEntry] = []

    def make(domain: str) -> str:
        entry = MockConfigEntry(domain=domain, title=domain.upper())
        entry.add_to_hass(hass)
        entry.mock_state(hass, ConfigEntryState.LOADED)
        made.append(entry)
        return device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(domain, "x")},
            name=f"{domain} thing",
        ).id

    yield make
    for entry in made:
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
async def loaded(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    others: Callable[[str], str],
) -> MockConfigEntry:
    for domain in ("zha", "mqtt", "mobile_app"):
        others(domain)
    return await setup_entry(
        hass, make_config_entry(options=entry_options(exclude_devices=["gone-device"]))
    )


async def _ws(client: Any, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def test_get(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Current values: scope, threshold, exclusions, monitors shown."""
    client = await hass_ws_client(hass)
    result = (await _ws(client, {"type": "watchfor/settings/get"}))["result"]
    assert result["entry_id"] == loaded.entry_id
    health = result["device_health"]
    assert {i["domain"] for i in health["integrations"]} >= {
        "zha",
        "mqtt",
        "mobile_app",
    }
    assert set(health["devices"]) >= {"zha", "mqtt", "mobile_app"}
    assert health["batteries"] == health["devices"]
    assert health["battery_threshold"] == 20
    # 0.5.0: a device deleted from Home Assistant leaves the list by itself.
    assert health["excluded_devices"] == []
    assert result["monitors"] == {
        "scope": "all",
        "tags": ["home-assistant"],
        "show_hosts": True,
    }

    response = await _ws(client, {"type": "watchfor/settings/get", "entry_id": "nope"})
    assert response["error"]["code"] == "not_found"


async def test_set_scope_threshold_monitors(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Same rules as the options flow; the entry reloads once; changes are logged."""
    client = await hass_ws_client(hass)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        response = await _ws(
            client,
            {
                "type": "watchfor/settings/set",
                "changes": {
                    "device_integrations": ["mqtt", "zha"],
                    "battery_integrations": ["mqtt"],
                    "battery_threshold": 15,
                    "monitor_scope": "tags",
                    "monitor_tags": [" Prod ", ""],
                    "show_hosts": False,
                },
            },
        )
    assert response["success"] is True
    reload.assert_called_once_with(loaded.entry_id)
    options = loaded.options
    assert "mobile_app" in options["device_integrations_excluded"]
    assert {"mobile_app", "zha"} <= set(options["battery_integrations_excluded"])
    assert options["battery_threshold"] == 15
    assert options["monitor_scope"] == "tags"
    assert options["monitor_tags"] == ["prod"]
    assert options["show_hosts"] is False
    assert options["show_monitors"] is True
    assert "battery_threshold" in response["result"]["changed"]

    # Nothing different: nothing written, no reload.
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        response = await _ws(
            client,
            {"type": "watchfor/settings/set", "changes": {"battery_threshold": 15}},
        )
    assert response["result"] == {"changed": [], "undo": None, "skipped": []}
    reload.assert_not_called()

    # The quick choice, and monitors hidden.
    with patch.object(hass.config_entries, "async_schedule_reload"):
        await _ws(
            client,
            {
                "type": "watchfor/settings/set",
                "changes": {"quick": "only_mqtt", "monitor_scope": "none"},
            },
        )
    assert "zha" in loaded.options["device_integrations_excluded"]
    assert "mqtt" not in loaded.options["device_integrations_excluded"]
    assert loaded.options["show_monitors"] is False
    result = (await _ws(client, {"type": "watchfor/settings/get"}))["result"]
    assert result["monitors"]["scope"] == "none"


async def test_exclude_and_include(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    device_registry: dr.DeviceRegistry,
) -> None:
    """A device or an entity out of device health, and back in."""
    device = next(d for d in device_registry.devices if d.name == "zha thing")
    client = await hass_ws_client(hass)
    with patch.object(hass.config_entries, "async_schedule_reload"):
        for changes in (
            {"exclude_device": device.id, "exclude_entity": "sensor.leak"},
            {"exclude_device": device.id},
        ):
            await _ws(client, {"type": "watchfor/settings/set", "changes": changes})
        assert loaded.options["exclude_devices"] == [device.id]
        assert loaded.options["exclude_entities"] == ["sensor.leak"]
        await _ws(
            client,
            {
                "type": "watchfor/settings/set",
                "changes": {
                    "include_device": device.id,
                    "include_entity": "sensor.leak",
                },
            },
        )
    assert loaded.options["exclude_devices"] == []
    assert loaded.options["exclude_entities"] == []


@pytest.mark.parametrize(
    "changes",
    [
        {"battery_threshold": 0},
        {"monitor_scope": "some"},
        {"device_integrations": ["not_here"]},
        {"exclude_entity": "not an entity"},
        {"exclude_device": "no-such-device"},
    ],
)
async def test_invalid_changes_are_refused(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    changes: dict[str, Any],
) -> None:
    """Bad input never reaches the options."""
    before = dict(loaded.options)
    client = await hass_ws_client(hass)
    response = await _ws(client, {"type": "watchfor/settings/set", "changes": changes})
    assert response["success"] is False
    assert response["error"]["code"] in ("invalid_format", "not_found")
    assert dict(loaded.options) == before


async def test_not_loaded(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Nothing to change while WatchFor isn't loaded."""
    client = await hass_ws_client(hass)
    await hass.config_entries.async_unload(loaded.entry_id)
    response = await _ws(
        client, {"type": "watchfor/settings/set", "changes": {"battery_threshold": 30}}
    )
    assert response["error"]["code"] == "not_found"


async def test_admin_only(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """A non-admin is refused, for reading and for writing."""
    hass_admin_user.groups = []
    client = await hass_ws_client(hass)
    for msg in (
        {"type": "watchfor/settings/get"},
        {"type": "watchfor/settings/set", "changes": {"battery_threshold": 30}},
    ):
        response = await _ws(client, msg)
        assert response["success"] is False
        assert response["error"]["code"] == "unauthorized"
    assert loaded.options.get("battery_threshold", 20) == 20
