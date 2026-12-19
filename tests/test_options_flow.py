"""Tests for the WatchFor options flow."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState, ConfigFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.auth import OAuthUnavailableError

from .conftest import (
    CUSTOM_WATCH,
    HOME_ID,
    WATCH_ID,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    make_identity,
    setup_entry,
)


async def _menu(hass: HomeAssistant, entry: MockConfigEntry) -> ConfigFlowResult:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "init"
    return result


async def _open(
    hass: HomeAssistant, entry: MockConfigEntry, step: str
) -> ConfigFlowResult:
    result = await _menu(hass, entry)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def _configure(
    hass: HomeAssistant, result: ConfigFlowResult, user_input: dict[str, Any]
) -> ConfigFlowResult:
    return await hass.config_entries.options.async_configure(
        result["flow_id"], user_input
    )


def _schema(result: ConfigFlowResult) -> dict[str, Any]:
    return {str(key): key for key in result["data_schema"].schema}


def _checks(mock_client: MockClient) -> dict[str, str]:
    """The home's checks as last sent to WatchFor (key → name)."""
    home_id, checks = mock_client.put_home_checks.await_args.args
    assert home_id == HOME_ID
    return {c["key"]: c["name"] for c in checks}


async def _finish(hass: HomeAssistant, result: ConfigFlowResult) -> ConfigFlowResult:
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


# --------------------------------------------------------------------- menu


async def test_not_loaded(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Options need a loaded entry (they talk to WatchFor)."""
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loaded"


async def test_menu(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """With watches the menu offers to manage them."""
    result = await _menu(hass, init_integration)
    assert result["menu_options"] == [
        "add_watch",
        "manage_watches",
        "presets",
        "devices",
        "monitors",
        "gone",
        "ai",
        "advanced",
    ]


async def test_menu_without_watches(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: Any
) -> None:
    """Without custom watches there is nothing to manage."""
    entry = await setup_entry(
        hass, make_config_entry(options=entry_options(watches=[]))
    )
    result = await _menu(hass, entry)
    assert result["menu_options"] == [
        "add_watch",
        "presets",
        "devices",
        "monitors",
        "gone",
        "ai",
        "advanced",
    ]


# ---------------------------------------------------------------- add watch


async def test_add_watch_requires_target(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """A watch needs entities, devices, areas, labels or an integration."""
    entity_registry.async_get_or_create("sensor", "zha", "t1")
    disabled = entity_registry.async_get_or_create("sensor", "hue", "t2")
    entity_registry.async_update_entity(
        disabled.entity_id, disabled_by=er.RegistryEntryDisabler.USER
    )
    result = await _open(hass, init_integration, "add_watch")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "add_watch"
    options = (
        result["data_schema"].schema[_schema(result)["integration"]].config["options"]
    )
    assert options == [
        {"value": "", "label": "—"},
        {"value": "zha", "label": "zha"},
    ]
    result = await _configure(
        hass,
        result,
        {"name": "Nothing", "condition": "unavailable", "integration": " "},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"target": "target_required"}


@pytest.mark.parametrize(
    ("condition", "details", "stored", "preview"),
    [
        (
            "above",
            {"above_value": "25", "for_minutes": 5, "severity": "critical"},
            {"value": "25", "for_minutes": 5.0, "severity": "critical"},
            "Alert me if Garage temperature goes above 25 °C for 5 min",
        ),
        (
            "below",
            {"below_value": "10", "for_minutes": 0, "severity": "warning"},
            {"value": "10"},
            "Alert me if Garage temperature drops below 10 °C",
        ),
        (
            "state_is",
            {"state": "open", "for_minutes": 2, "severity": "warning"},
            {"value": "open"},
            "Alert me if Garage temperature is open for 2 min",
        ),
        (
            "state_not",
            {"state": "on", "for_minutes": 0, "severity": "warning"},
            {"value": "on"},
            "Alert me if Garage temperature is not on",
        ),
        (
            "attribute_is",
            {
                "attribute": "mode",
                "value": "eco",
                "for_minutes": 0,
                "severity": "warning",
            },
            {"attribute": "mode", "value": "eco"},
            "Alert me if Garage temperature has mode = “eco”",
        ),
        (
            "stale",
            {"stale_hours": 6, "stale_basis": "last_changed", "severity": "warning"},
            {"stale_hours": 6.0, "stale_basis": "last_changed"},
            "Alert me if Garage temperature has not reported for 6 h",
        ),
        (
            "unavailable",
            {"for_minutes": 15, "severity": "warning"},
            {"for_minutes": 15.0},
            "Alert me if Garage temperature is unavailable or unknown for 15 min",
        ),
    ],
)
async def test_add_watch_conditions(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    condition: str,
    details: dict[str, Any],
    stored: dict[str, Any],
    preview: str,
) -> None:
    """Every condition asks for its own details; the watch joins the home."""
    hass.states.async_set(
        "sensor.garage_temperature",
        "20",
        {"friendly_name": "Garage temperature", "unit_of_measurement": "°C"},
    )
    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Garage",
            "target": {"entity_id": ["sensor.garage_temperature"]},
            "condition": condition,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "watch_details"
    # 0.5.0: every watch also says what it does when its sensors are gone.
    assert set(_schema(result)) == set(details) | {"gone_action"}
    result = await _configure(hass, result, details)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "watch_confirm"
    assert result["description_placeholders"] == {
        "preview": preview,
        "count": "1 entity",
    }
    result = await _finish(hass, await _configure(hass, result, {}))

    watches = init_integration.options["watches"]
    assert watches[0] == {
        **CUSTOM_WATCH,
        "group": "watches",
        "check_key": WATCH_KEY,
    }
    new = watches[1]
    assert new["name"] == "Garage"
    assert new["condition"] == condition
    assert new["target"] == {"entity_id": ["sensor.garage_temperature"]}
    for key, value in stored.items():
        assert new[key] == value
    # One of the home's checks now; never a monitor of its own.
    assert _checks(mock_client)[f"watch_{new['id']}"] == "Garage"
    mock_client.create_monitor.assert_not_called()
    assert "heartbeats" not in init_integration.data
    assert init_integration.state is ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("details", "extra", "preview"),
    [
        (
            {
                "deadline": "06:30:00",
                "trigger": "automation",
                "for_minutes": 10,
                "severity": "warning",
            },
            None,
            "Alert me if any of the selected entities (none match yet) has not run by 06:30"
            " every day",
        ),
        (
            {
                "deadline": "21:05",
                "trigger": "event",
                "for_minutes": 10,
                "severity": "critical",
            },
            ("watch_event", {"event_type": " backup_done "}),
            "Alert me if “backup_done” has not fired by 21:05 every day",
        ),
    ],
)
async def test_add_happens_by_watch(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    details: dict[str, Any],
    extra: tuple[str, dict[str, Any]] | None,
    preview: str,
) -> None:
    """'Happens by' needs no target; Home Assistant judges its deadline."""
    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass, result, {"name": "Morning routine", "condition": "happens_by"}
    )
    # Only the fields that matter; no seconds in the time picker.
    assert result["step_id"] == "watch_schedule"
    schema = _schema(result)
    assert set(schema) == {"deadline", "trigger", "for_minutes", "severity"}
    # Nothing picked: the default is a custom event.
    assert schema["trigger"].default() == "event"
    deadline = result["data_schema"].schema[schema["deadline"]]
    assert deadline.serialize() == {"selector": {"time": {"no_second": True}}}
    result = await _configure(hass, result, details)
    if extra is not None:
        assert result["step_id"] == extra[0]
        result = await _configure(hass, result, extra[1])
    assert result["step_id"] == "watch_confirm"
    assert result["description_placeholders"]["preview"] == preview
    await _finish(hass, await _configure(hass, result, {}))
    new = init_integration.options["watches"][-1]
    assert new["deadline"] == details["deadline"][:5]
    assert new["trigger"] == details["trigger"]
    assert f"watch_{new['id']}" in _checks(mock_client)
    mock_client.create_monitor.assert_not_called()


async def test_door_watch_picks_real_states(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """A door shows Open/Closed (stored on/off) and waits 10 min by default."""
    door = entity_registry.async_get_or_create(
        "binary_sensor", "zha", "front", original_device_class="door"
    ).entity_id
    hass.states.async_set(
        "binary_sensor.window",
        "off",
        {"friendly_name": "Window", "device_class": "window"},
    )
    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Door left open",
            "target": {"entity_id": [door, "binary_sensor.window"]},
            "condition": "state_is",
        },
    )
    assert result["step_id"] == "watch_details"
    schema = _schema(result)
    assert set(schema) == {"state", "for_minutes", "severity", "gone_action"}
    picker = result["data_schema"].schema[schema["state"]]
    # Bound to the picked entity: the UI lists its real states, translated.
    assert picker.serialize()["selector"]["state"]["entity_id"] == (
        "binary_sensor.window"
    )
    assert schema["state"].default() == "on"
    assert schema["for_minutes"].default() == 10
    result = await _configure(
        hass, result, {"state": "on", "for_minutes": 10, "severity": "warning"}
    )
    assert result["step_id"] == "watch_confirm"
    await _finish(hass, await _configure(hass, result, {}))
    assert init_integration.options["watches"][-1]["value"] == "on"


@pytest.mark.parametrize(
    ("target", "selector", "default"),
    [
        # Nothing matches yet (an empty area): the common states, typed or picked.
        ({"area_id": ["nowhere"]}, "select", "on"),
        # A cover alerts on "open"; a plain sensor is not a door.
        ({"entity_id": ["cover.garage", "sensor.t"]}, "state", "open"),
    ],
)
async def test_state_watch_fallbacks(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    target: dict[str, Any],
    selector: str,
    default: str,
) -> None:
    """Without entities: a free state list; other domains: their own default."""
    hass.states.async_set("cover.garage", "closed", {"device_class": "garage"})
    hass.states.async_set("sensor.t", "3")
    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass, result, {"name": "X", "target": target, "condition": "state_is"}
    )
    schema = _schema(result)
    picker = result["data_schema"].schema[schema["state"]]
    assert selector in picker.serialize()["selector"]
    assert schema["state"].default() == default
    assert schema["for_minutes"].default() == 0


async def test_happens_by_automation_and_state(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """An automation defaults to "it ran"; a state change can ask for a state."""
    hass.states.async_set("automation.morning", "on", {"friendly_name": "Morning"})
    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Morning ran",
            "target": {"entity_id": ["automation.morning"]},
            "condition": "happens_by",
        },
    )
    assert result["step_id"] == "watch_schedule"
    assert _schema(result)["trigger"].default() == "automation"
    assert _schema(result)["for_minutes"].default() == 10
    result = await _configure(
        hass,
        result,
        {
            "deadline": "07:15:00",
            "trigger": "state",
            "for_minutes": 5,
            "severity": "warning",
        },
    )
    assert result["step_id"] == "watch_state_to"
    assert "state" in _schema(result)
    result = await _configure(hass, result, {"state": "off"})
    assert result["step_id"] == "watch_confirm"
    assert result["description_placeholders"]["preview"] == (
        "Alert me if Morning has not become “off” by 07:15 every day"
    )
    await _finish(hass, await _configure(hass, result, {}))
    new = init_integration.options["watches"][-1]
    assert (new["trigger"], new["value"], new["deadline"]) == ("state", "off", "07:15")

    # Edit it: a plain sensor defaults to a state change; the state is kept.
    hass.states.async_set("sensor.backup", "ok", {"friendly_name": "Backup"})
    result = await _open(hass, init_integration, "manage_watches")
    result = await _configure(hass, result, {"watch": new["id"], "action": "edit"})
    result = await _configure(
        hass,
        result,
        {
            "name": "Backup changed",
            "target": {"entity_id": ["sensor.backup"]},
            "condition": "happens_by",
        },
    )
    assert _schema(result)["trigger"].default() == "state"
    assert _schema(result)["deadline"].default() == "07:15"
    result = await _configure(
        hass,
        result,
        {
            "deadline": "07:15",
            "trigger": "state",
            "for_minutes": 5,
            "severity": "warning",
        },
    )
    assert _schema(result)["state"].description == {"suggested_value": "off"}
    result = await _configure(hass, result, {})
    assert result["description_placeholders"]["preview"] == (
        "Alert me if Backup has not changed by 07:15 every day"
    )


async def test_add_watch_integration_only(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """An integration alone is a valid target."""
    entity_registry.async_get_or_create("sensor", "zha", "t1")
    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass,
        result,
        {"name": "All Zigbee", "condition": "unavailable", "integration": "zha"},
    )
    assert result["step_id"] == "watch_details"
    result = await _configure(hass, result, {"for_minutes": 30, "severity": "warning"})
    assert result["description_placeholders"]["count"] == "1 entity"
    await _finish(hass, await _configure(hass, result, {}))
    assert init_integration.options["watches"][-1]["integration"] == "zha"


async def test_add_watch_read_only(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: Any,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A read-only key saves the watch; WatchFor isn't told (no home writes)."""
    mock_client.get_me.return_value = make_identity(scope="read")
    await setup_entry(hass, mock_config_entry)
    result = await _open(hass, mock_config_entry, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Door",
            "target": {"entity_id": ["binary_sensor.door"]},
            "condition": "unavailable",
        },
    )
    result = await _configure(hass, result, {"for_minutes": 5, "severity": "warning"})
    await _finish(hass, await _configure(hass, result, {}))
    assert len(mock_config_entry.options["watches"]) == 2
    mock_client.create_monitor.assert_not_called()
    mock_client.put_home_checks.assert_not_called()


# ------------------------------------------------------------ manage watches


async def test_edit_watch(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """Editing changes the watch in place: same check key, new name."""
    result = await _open(hass, init_integration, "manage_watches")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "manage_watches"
    watch_options = (
        result["data_schema"].schema[_schema(result)["watch"]].config["options"]
    )
    assert watch_options[0]["value"] == WATCH_ID
    assert watch_options[0]["label"].startswith("Freezer — Alert me if")

    result = await _configure(hass, result, {"watch": WATCH_ID, "action": "edit"})
    assert result["step_id"] == "add_watch"
    defaults = _schema(result)
    assert defaults["name"].default() == "Freezer"
    assert defaults["condition"].default() == "above"
    result = await _configure(
        hass,
        result,
        {
            "name": "Freezer (chest)",
            "target": CUSTOM_WATCH["target"],
            "condition": "above",
        },
    )
    assert _schema(result)["above_value"].default() == "-12"
    result = await _configure(
        hass, result, {"above_value": "-15", "for_minutes": 10, "severity": "critical"}
    )
    await _finish(hass, await _configure(hass, result, {}))

    watches = init_integration.options["watches"]
    assert len(watches) == 1
    assert watches[0]["id"] == WATCH_ID
    assert watches[0]["name"] == "Freezer (chest)"
    assert watches[0]["value"] == "-15"
    # Changed in place: the same check (history and rules in WatchFor kept).
    assert watches[0]["check_key"] == WATCH_KEY
    assert _checks(mock_client)[WATCH_KEY] == "Freezer (chest)"
    mock_client.update_monitor.assert_not_called()
    mock_client.create_monitor.assert_not_called()


async def test_remove_watch(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """Removing a watch drops its check from the home (no monitor to remove)."""
    result = await _open(hass, init_integration, "manage_watches")
    action = result["data_schema"].schema[_schema(result)["action"]]
    assert action.config["options"] == ["edit", "fix_sensors", "remove"]
    await _finish(
        hass, await _configure(hass, result, {"watch": WATCH_ID, "action": "remove"})
    )
    assert init_integration.options["watches"] == []
    assert WATCH_KEY not in _checks(mock_client)
    mock_client.delete_monitor.assert_not_called()
    mock_client.pause_monitor.assert_not_called()
    assert "removed_monitors" not in init_integration.data


# ------------------------------------------------------------------- presets


async def test_presets_off(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """Turning presets off drops their checks from the home."""
    result = await _open(hass, init_integration, "presets")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "presets"
    schema = _schema(result)
    assert schema["alive"].default() is True
    # 0.7: nothing to remove in WatchFor, so no "when you turn one off".
    assert "remove_mode" not in schema
    result = await _configure(
        hass,
        result,
        {
            "alive": True,
            "backups": False,
            "device_health": True,
            "system_health": False,
        },
    )
    await _finish(hass, result)
    assert init_integration.options["presets"] == {
        "alive": True,
        "backups": False,
        "device_health": True,
        "system_health": False,
    }
    checks = _checks(mock_client)
    assert "backups" not in checks
    assert "system_health" not in checks
    assert "devices_offline" in checks
    mock_client.delete_monitor.assert_not_called()
    mock_client.pause_monitor.assert_not_called()
    assert "removed_monitors" not in init_integration.data


async def test_presets_on(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: Any
) -> None:
    """Turning a preset on adds its check to the home when the entry reloads."""
    presets = {
        "alive": True,
        "backups": False,
        "device_health": False,
        "system_health": False,
    }
    mock_config_entry = await setup_entry(
        hass, make_config_entry(options=entry_options(presets=presets))
    )
    result = await _open(hass, mock_config_entry, "presets")
    assert _schema(result)["backups"].default() is False
    await _finish(
        hass,
        await _configure(
            hass,
            result,
            {
                "alive": True,
                "backups": True,
                "device_health": False,
                "system_health": False,
            },
        ),
    )
    assert mock_config_entry.options["presets"]["backups"] is True
    assert "backups" in _checks(mock_client)
    mock_client.create_monitor.assert_not_called()


# ------------------------------------------------------------------ monitors


async def test_monitors_scope(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Tags are cleaned; scope 'none' turns monitors off."""
    result = await _open(hass, init_integration, "monitors")
    assert result["step_id"] == "monitors"
    assert _schema(result)["monitor_scope"].default() == "all"
    result = await _configure(
        hass,
        result,
        {
            "monitor_scope": "tags",
            "monitor_tags": [" Garage ", " "],
            "show_hosts": False,
        },
    )
    await _finish(hass, result)
    options = init_integration.options
    assert options["monitor_scope"] == "tags"
    assert options["monitor_tags"] == ["garage"]
    assert options["show_monitors"] is True
    assert options["show_hosts"] is False

    result = await _open(hass, init_integration, "monitors")
    result = await _configure(
        hass, result, {"monitor_scope": "none", "monitor_tags": [], "show_hosts": True}
    )
    await _finish(hass, result)
    assert init_integration.options["show_monitors"] is False
    assert init_integration.options["monitor_tags"] == ["home-assistant"]

    result = await _open(hass, init_integration, "monitors")
    assert _schema(result)["monitor_scope"].default() == "none"


# ------------------------------------------------------------------ advanced


async def test_advanced(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Advanced settings are stored as given (tags cleaned)."""
    result = await _open(hass, init_integration, "advanced")
    assert result["step_id"] == "advanced"
    schema = _schema(result)
    assert schema["poll_interval"].default() == 60
    assert schema["remove_mode"].default() == "delete"
    # 0.7: the home's silence is WatchFor's; sensor groups are gone.
    assert "silence_minutes" not in schema
    assert "send_entity_ids" not in schema
    # Where the home's own settings live now.
    assert "alerting" in result["description_placeholders"]["home_note"]
    user_input = {
        "poll_interval": 120,
        "restart_grace_minutes": 20,
        "unavailable_minutes": 30,
        "include_unknown": True,
        "battery_threshold": 15,
        "exclude_entities": ["sensor.noisy"],
        "exclude_devices": [],
        "update_days": 7,
        "backup_max_age_hours": 48,
        "extra_tags": ["Cabin", " "],
        "remove_mode": "pause",
    }
    await _finish(hass, await _configure(hass, result, user_input))
    options = init_integration.options
    assert options["poll_interval"] == 120
    assert options["extra_tags"] == ["cabin"]
    assert options["remove_mode"] == "pause"
    # 0.6.0 writes each watch's group and check key once on load.
    assert options["watches"] == [
        {**CUSTOM_WATCH, "group": "watches", "check_key": WATCH_KEY}
    ]
    coordinator = init_integration.runtime_data.coordinator
    assert coordinator.update_interval.total_seconds() == 120

    result = await _open(hass, init_integration, "advanced")
    assert _schema(result)["poll_interval"].default() == 120


# ------------------------------------------------------------- AI assistants


async def test_ai_step_nothing_to_do(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Without ticking, nothing changes (Assist tools are always there)."""
    hass.states.async_set("conversation.claude", "unknown", {"friendly_name": "Claude"})
    result = await _open(hass, init_integration, "ai")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "ai"
    assert result["description_placeholders"]["agents"] == "Claude"
    assert result["description_placeholders"]["mcp_url"].endswith("/api/mcp")
    result = await _configure(hass, result, {"advanced": {"prepare_mcp": False}})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "ai_done"


async def test_ai_step_prepares_mcp_credentials(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Ticking registers a client and imports it for the MCP client."""
    result = await _open(hass, init_integration, "ai")
    # No AI conversation agent: say what to add instead of "already working".
    assert result["step_id"] == "ai_no_agent"
    with (
        patch(
            "custom_components.watchfor.options_flow.async_get_client_id",
            return_value="client-123",
        ) as get_id,
        patch(
            "custom_components.watchfor.options_flow.async_import_client_credential"
        ) as import_credential,
    ):
        result = await _configure(hass, result, {"advanced": {"prepare_mcp": True}})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "mcp_ready"
    # Home Assistant's own "add integration", no My redirect (0.6.5).
    assert (
        result["description_placeholders"]["start_url"]
        == "/config/integrations/dashboard/add?domain=mcp"
    )
    get_id.assert_awaited_once()
    domain, credential = import_credential.await_args.args[1:3]
    assert domain == "mcp"
    assert credential.client_id == "client-123"
    assert credential.client_secret == ""


async def test_ai_step_mcp_failure(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """A failed registration is explained, nothing else happens."""
    result = await _open(hass, init_integration, "ai")
    with patch(
        "custom_components.watchfor.options_flow.async_get_client_id",
        side_effect=OAuthUnavailableError("HTTP 429"),
    ):
        result = await _configure(hass, result, {"advanced": {"prepare_mcp": True}})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "mcp_failed"
    assert "429" in result["description_placeholders"]["error"]
