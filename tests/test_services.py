"""Tests for the integration's actions (services)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers import device_registry as dr
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.api import (
    MaintenanceWindow,
    WatchForConflictError,
    WatchForError,
    WatchForForbiddenError,
)
from custom_components.watchfor.const import CONF_ORGANIZATION_ID, DOMAIN

from .conftest import (
    HOME_MONITOR,
    ORG_ID,
    MockClient,
    entry_data,
    entry_options,
    make_incident,
    setup_entry,
)


async def call(
    hass: HomeAssistant, service: str, data: dict[str, Any] | None = None
) -> Any:
    """Call a WatchFor action and return its response."""
    return await hass.services.async_call(
        DOMAIN, service, data or {}, blocking=True, return_response=True
    )


def monitor_device(
    device_registry: dr.DeviceRegistry, entry: MockConfigEntry, monitor_id: str
) -> str:
    """Device id of a monitor."""
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, f"monitor_{monitor_id}"), entry.entry_id
    )
    assert device is not None
    return device.id


# ---------------------------------------------------------------- incidents


@pytest.mark.parametrize(
    ("service", "method", "status"),
    [
        ("acknowledge_incident", "acknowledge_incident", "acknowledged"),
        ("resolve_incident", "resolve_incident", "resolved"),
    ],
)
async def test_incident_by_id(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    service: str,
    method: str,
    status: str,
) -> None:
    """Acknowledge or resolve an incident by its id."""
    mock_client.list_monitors.reset_mock()
    response = await call(hass, service, {"incident_id": "101"})
    assert response == {"incident_id": 101, "status": status}
    getattr(mock_client, method).assert_awaited_once_with(101)
    await hass.async_block_till_done()
    mock_client.list_monitors.assert_awaited()


async def test_incident_by_monitor_and_device(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    device_registry: dr.DeviceRegistry,
) -> None:
    """The open incident of a monitor (by id or device) is found."""
    await call(hass, "acknowledge_incident", {"monitor_id": "mon_api"})
    mock_client.acknowledge_incident.assert_awaited_once_with(101)
    device_id = monitor_device(device_registry, init_integration, "mon_api")
    await call(hass, "resolve_incident", {"device_id": device_id})
    mock_client.resolve_incident.assert_awaited_once_with(101)


async def test_incident_from_monitor_row(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """Without the incident list, the monitor's current incident is used."""
    init_integration.runtime_data.coordinator.data.incidents.clear()
    await call(hass, "acknowledge_incident", {"monitor_id": "mon_api"})
    mock_client.acknowledge_incident.assert_awaited_once_with(101)


async def test_incident_lookup_in_watchfor(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """Monitors not in Home Assistant are looked up in WatchFor."""
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [make_incident(incident_id=555)]
    await call(hass, "acknowledge_incident", {"monitor_id": "mon_elsewhere"})
    mock_client.list_incidents.assert_any_await(
        monitor_id="mon_elsewhere", status="firing", max_items=1
    )
    mock_client.acknowledge_incident.assert_awaited_once_with(555)

    mock_client.list_incidents.return_value = []
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "acknowledge_incident", {"monitor_id": "mon_web"})
    assert err.value.translation_key == "no_open_incident"

    mock_client.list_incidents.side_effect = WatchForError("down")
    with pytest.raises(HomeAssistantError) as err:
        await call(hass, "acknowledge_incident", {"monitor_id": "mon_web"})
    assert err.value.translation_key == "action_failed"


async def test_incident_validation(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """An incident or a monitor is required; devices must be monitors."""
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "acknowledge_incident")
    assert err.value.translation_key == "incident_required"

    org = device_registry.async_get_device_by_identifier(
        (DOMAIN, f"org_{ORG_ID}"), init_integration.entry_id
    )
    for device_id in (org.id, "no-such-device"):
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, "acknowledge_incident", {"device_id": device_id})
        assert err.value.translation_key == "not_a_monitor"
        assert err.value.translation_placeholders == {"device_id": device_id}


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (WatchForForbiddenError("read-only key"), "forbidden"),
        (WatchForConflictError("already resolved"), "conflict"),
        (WatchForError("boom"), "action_failed"),
    ],
)
@pytest.mark.parametrize("service", ["acknowledge_incident", "resolve_incident"])
async def test_incident_errors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    service: str,
    error: Exception,
    key: str,
) -> None:
    """WatchFor refusals become translated errors."""
    mock_client.acknowledge_incident.side_effect = error
    mock_client.resolve_incident.side_effect = error
    with pytest.raises(HomeAssistantError) as err:
        await call(hass, service, {"incident_id": 101})
    assert err.value.translation_key == key
    assert err.value.translation_placeholders == {"error": str(error)}


# ----------------------------------------------------------------- monitors


async def test_monitor_actions(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Pause, resume and check now by monitor id or device."""
    response = await call(hass, "pause_monitor", {"monitor_id": "mon_web"})
    assert response == {"monitors": [{"monitor_id": "mon_web", "status": "paused"}]}
    device_id = monitor_device(device_registry, init_integration, "mon_hb")
    response = await call(
        hass, "resume_monitor", {"monitor_id": "mon_web", "device_id": device_id}
    )
    assert response == {
        "monitors": [
            {"monitor_id": "mon_web", "status": "up"},
            {"monitor_id": "mon_hb", "status": "up"},
        ]
    }
    response = await call(hass, "check_now", {"monitor_id": "mon_api"})
    assert response == {
        "monitors": [{"monitor_id": "mon_api", "message": "Check dispatched"}]
    }
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "check_now")
    assert err.value.translation_key == "monitor_required"

    mock_client.check_now.side_effect = WatchForConflictError("paused")
    with pytest.raises(HomeAssistantError) as err:
        await call(hass, "check_now", {"monitor_id": "mon_hb"})
    assert err.value.translation_key == "conflict"


# -------------------------------------------------------------- maintenance


async def test_start_maintenance(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    device_registry: dr.DeviceRegistry,
) -> None:
    """This home and every monitor in Home Assistant, or the chosen ones."""
    response = await call(hass, "start_maintenance")
    assert response == {
        "window_id": "mw_new",
        "name": "test home · Maintenance",
        "duration_minutes": 30,
        "monitors": 6,
    }
    kwargs = mock_client.create_maintenance_window.await_args.kwargs
    # The home's own monitor first (never only a tag that misses it).
    assert kwargs["monitor_ids"][0] == HOME_MONITOR
    assert kwargs["duration_minutes"] == 30
    assert kwargs["monitor_tags"] is None
    assert kwargs["description"] == "Started from Home Assistant"

    device_id = monitor_device(device_registry, init_integration, "mon_web")
    response = await call(
        hass,
        "start_maintenance",
        {
            "duration": 90,
            "name": "Router swap",
            "device_id": device_id,
            "monitor_id": ["mon_api"],
        },
    )
    assert response["monitors"] == 2
    call_args = mock_client.create_maintenance_window.await_args
    assert call_args.args == ("Router swap",)
    assert call_args.kwargs["monitor_ids"] == ["mon_api", "mon_web"]

    init_integration.runtime_data.coordinator.data = None
    init_integration.runtime_data.heartbeats.home._set_data(monitor_id="")
    response = await call(hass, "start_maintenance", {"monitor_id": []})
    assert response["monitors"] == 0
    kwargs = mock_client.create_maintenance_window.await_args.kwargs
    assert kwargs["monitor_ids"] is None
    assert kwargs["monitor_tags"] == ["home-assistant"]

    mock_client.create_maintenance_window.side_effect = WatchForForbiddenError("Plan")
    with pytest.raises(HomeAssistantError) as err:
        await call(hass, "start_maintenance")
    assert err.value.translation_key == "forbidden"


def _window(
    window_id: str,
    name: str,
    description: str | None = None,
    monitor_ids: list[str] | None = None,
    monitor_tags: list[str] | None = None,
) -> Any:
    return MaintenanceWindow.from_api(
        {
            "id": window_id,
            "name": name,
            "description": description,
            "state": "active",
            "monitor_ids": monitor_ids or [],
            "monitor_tags": monitor_tags or [],
        }
    )


async def test_complete_maintenance(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """End one window, or every window Home Assistant started."""
    response = await call(hass, "complete_maintenance", {"window_id": "mw_x"})
    assert response == {"completed": ["mw_x"]}
    mock_client.complete_maintenance_window.assert_awaited_once_with("mw_x")

    mock_client.complete_maintenance_window.reset_mock()
    hass.config_entries.async_update_entry(
        init_integration,
        data={
            **init_integration.data,
            "home": {"monitor_id": "home_mon"},
            "outside_monitors": ["out_web"],
        },
    )
    mock_client.list_maintenance_windows.return_value = [
        # This install's: over its home's monitor.
        _window("h", "test home · Home Assistant restart", None, ["home_mon"]),
        # This install's: over one of its monitors (any name).
        _window("a", "test home · Maintenance", None, ["out_web", "mon_web"]),
        _window("b", "Other", "Started from Home Assistant", ["home_mon"]),
        # Another install's: the same name and description, other monitors.
        _window("c", "test home · Maintenance", "Started from Home Assistant", ["x"]),
        _window("d", "Home · Maintenance", None, []),
        # Planned in WatchFor over the same monitors: not Home Assistant's.
        _window("e", "Router firmware", "Planned", ["out_web"]),
        # An old per-watch monitor (0.6.x): no longer this install's (0.7).
        _window("f", "Other", "Started from Home Assistant", ["hb_backups"]),
        # Started by tag (no monitor list yet): ours by name and the tag.
        _window("t", "test home · Maintenance", None, [], ["home-assistant"]),
        # By tag, but another install's name, or our note on another's name.
        _window("u", "Cabin · Maintenance", None, [], ["home-assistant"]),
        _window("v", "Cabin", "Started from Home Assistant", [], ["home-assistant"]),
        # Our name over a tag of someone else's.
        _window("w", "test home · Maintenance", None, [], ["office"]),
    ]
    response = await call(hass, "complete_maintenance")
    assert response == {"completed": ["h", "a", "b", "t"]}
    mock_client.list_maintenance_windows.assert_awaited_with(state="active")

    mock_client.complete_maintenance_window.side_effect = WatchForError("gone")
    with pytest.raises(HomeAssistantError):
        await call(hass, "complete_maintenance", {"window_id": "mw_x"})


# ------------------------------------------------------------ entry choice


async def test_entry_selection(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Several organizations need a config entry id."""
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "check_now", {"config_entry_id": "nope", "monitor_id": "m"})
    assert err.value.translation_key == "entry_not_found"

    second = MockConfigEntry(
        domain=DOMAIN,
        title="Second",
        unique_id="org_two",
        data=entry_data(**{CONF_ORGANIZATION_ID: "org_two"}, heartbeats={}),
        options=entry_options(watches=[], presets={}),
    )
    await setup_entry(hass, second)
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "check_now", {"monitor_id": "m"})
    assert err.value.translation_key == "entry_ambiguous"

    await call(
        hass, "check_now", {"monitor_id": "m", "config_entry_id": second.entry_id}
    )
    mock_client.check_now.assert_awaited_once_with("m")

    await hass.config_entries.async_unload(second.entry_id)
    await hass.config_entries.async_unload(init_integration.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "check_now", {"monitor_id": "m"})
    assert err.value.translation_key == "entry_not_loaded"


async def test_actions_are_admin_only(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_read_only_user: User,
) -> None:
    """Non-admin users cannot change things in WatchFor."""
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            "check_now",
            {"monitor_id": "mon_web"},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )


async def test_device_with_unusual_identifier_is_not_a_monitor(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """0.5.2: a device whose identifier is not a pair is skipped, not a crash."""
    other = MockConfigEntry(domain="legacy_thing")
    other.add_to_hass(hass)
    odd = device_registry.async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("legacy_thing",)}, name="Odd"
    )
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "acknowledge_incident", {"device_id": odd.id})
    assert err.value.translation_key == "not_a_monitor"
