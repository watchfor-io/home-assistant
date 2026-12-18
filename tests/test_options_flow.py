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

from custom_components.watchfor.api import (
    WatchForConnectionError,
    WatchForForbiddenError,
    WatchForNotFoundError,
)
from custom_components.watchfor.auth import OAuthUnavailableError
from custom_components.watchfor.const import CONF_HEARTBEATS

from .conftest import (
    CUSTOM_WATCH,
    HEARTBEATS,
    PING_BASE,
    WATCH_ID,
    WATCH_KEY,
    MockClient,
    entry_data,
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
    """Every condition asks for its own details and creates a heartbeat."""
    hass.states.async_set(
        "sensor.garage_temperature",
        "20",
        {"friendly_name": "Garage temperature", "unit_of_measurement": "°C"},
    )
    mock_client.create_heartbeat.reset_mock()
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
    assert f"watch_{new['id']}" in init_integration.data[CONF_HEARTBEATS]
    mock_client.create_heartbeat.assert_awaited_once()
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
    """'Happens by' needs no target and becomes a cron heartbeat."""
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
    mock_client.create_heartbeat.reset_mock()
    await _finish(hass, await _configure(hass, result, {}))
    new = init_integration.options["watches"][-1]
    assert new["deadline"] == details["deadline"][:5]
    assert new["trigger"] == details["trigger"]
    kwargs = mock_client.create_heartbeat.await_args.kwargs
    hour, minute = details["deadline"][:5].split(":")
    assert kwargs["cron_expression"] == f"{int(minute)} {int(hour)} * * *"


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


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (WatchForForbiddenError("Plan limit reached: upgrade"), "plan_limit"),
        (WatchForForbiddenError("Key is read-only (scope)"), "forbidden"),
        (WatchForConnectionError("down"), "cannot_connect"),
    ],
)
async def test_add_watch_errors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    error: Exception,
    expected: str,
) -> None:
    """WatchFor refusing the monitor keeps the confirm form open."""
    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Door",
            "target": {"entity_id": ["binary_sensor.door"]},
            "condition": "state_is",
        },
    )
    result = await _configure(
        hass, result, {"state": "on", "for_minutes": 0, "severity": "warning"}
    )
    mock_client.create_heartbeat.side_effect = error
    result = await _configure(hass, result, {})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "watch_confirm"
    assert result["errors"] == {"base": expected}
    assert len(init_integration.options["watches"]) == 1


async def test_add_watch_read_only(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: Any,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A read-only key saves the watch but creates no monitor."""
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
    mock_client.create_heartbeat.assert_not_called()
    assert len(mock_config_entry.options["watches"]) == 2
    assert set(mock_config_entry.data[CONF_HEARTBEATS]) == set(HEARTBEATS)


# ------------------------------------------------------------ manage watches


async def test_edit_watch(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """Editing changes the watch and its WatchFor monitor in place."""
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
    mock_client.create_heartbeat.reset_mock()
    await _finish(hass, await _configure(hass, result, {}))

    watches = init_integration.options["watches"]
    assert len(watches) == 1
    assert watches[0]["id"] == WATCH_ID
    assert watches[0]["name"] == "Freezer (chest)"
    assert watches[0]["value"] == "-15"
    # Changed in place: same monitor (history, routing, ping URL) kept.
    mock_client.delete_monitor.assert_not_called()
    mock_client.create_heartbeat.assert_not_called()
    monitor_id, body = mock_client.update_monitor.await_args.args
    assert monitor_id == f"hb_{WATCH_KEY}"
    assert body["name"] == "test home · Freezer (chest)"
    assert body["config"]["scheduleMode"] == "period"
    assert "-15" in body["description"]
    ref = init_integration.data[CONF_HEARTBEATS][WATCH_KEY]
    assert ref["monitor_id"] == f"hb_{WATCH_KEY}"
    assert ref["ping_url"] == f"{PING_BASE}secret-token-{WATCH_KEY}"
    updates = [c.args[1:] for c in mock_client.update_alert_rule.await_args_list]
    assert ("r_failed", {"severity": "critical"}) in updates


async def test_edit_watch_whose_monitor_was_deleted(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """If the monitor is gone in WatchFor, a new one is created instead."""
    mock_client.update_monitor.side_effect = WatchForNotFoundError("gone")
    result = await _open(hass, init_integration, "manage_watches")
    result = await _configure(hass, result, {"watch": WATCH_ID, "action": "edit"})
    result = await _configure(
        hass,
        result,
        {"name": "Freezer", "target": CUSTOM_WATCH["target"], "condition": "above"},
    )
    result = await _configure(
        hass, result, {"above_value": "-12", "for_minutes": 0, "severity": "warning"}
    )
    mock_client.create_heartbeat.reset_mock()
    await _finish(hass, await _configure(hass, result, {}))
    mock_client.create_heartbeat.assert_awaited_once()
    mock_client.delete_monitor.assert_not_called()
    assert init_integration.data[CONF_HEARTBEATS][WATCH_KEY]["monitor_id"] != (
        f"hb_{WATCH_KEY}"
    )


@pytest.mark.parametrize(
    ("action", "deleted", "paused"),
    [
        ("remove_delete", 1, 0),
        ("remove_pause", 0, 1),
        ("remove_keep", 0, 0),
    ],
)
async def test_remove_watch(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    action: str,
    deleted: int,
    paused: int,
) -> None:
    """Removing a watch deletes, pauses or keeps its WatchFor monitor."""
    result = await _open(hass, init_integration, "manage_watches")
    await _finish(
        hass, await _configure(hass, result, {"watch": WATCH_ID, "action": action})
    )
    assert init_integration.options["watches"] == []
    assert WATCH_KEY not in init_integration.data[CONF_HEARTBEATS]
    assert mock_client.delete_monitor.await_count == deleted
    assert mock_client.pause_monitor.await_count == paused
    # 0.6.1: a monitor that stays is remembered (private mode renames it).
    removed = init_integration.data.get("removed_monitors") or {}
    if deleted:
        assert removed == {}
    else:
        names = removed[f"hb_{WATCH_KEY}"]
        assert names["private"] == "Home · Watch 1"
        assert names["standard"].endswith("· Freezer")


async def test_remove_watch_without_monitor(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: Any
) -> None:
    """A watch whose monitor was never created is simply dropped."""
    mock_client.get_me.return_value = make_identity(scope="read")
    heartbeats = {k: v for k, v in HEARTBEATS.items() if k != WATCH_KEY}
    mock_config_entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats=heartbeats))
    )
    result = await _open(hass, mock_config_entry, "manage_watches")
    await _finish(
        hass,
        await _configure(hass, result, {"watch": WATCH_ID, "action": "remove_delete"}),
    )
    mock_client.delete_monitor.assert_not_called()
    assert mock_config_entry.options["watches"] == []


# ------------------------------------------------------------------- presets


@pytest.mark.parametrize(
    ("mode", "deleted", "paused"),
    [
        ("remove_delete", 2, 0),
        ("remove_pause", 0, 2),
        ("remove_keep", 0, 0),
    ],
)
async def test_presets_off(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    mode: str,
    deleted: int,
    paused: int,
) -> None:
    """Turning presets off removes their monitors as chosen."""
    result = await _open(hass, init_integration, "presets")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "presets"
    schema = _schema(result)
    assert schema["alive"].default() is True
    assert schema["remove_mode"].default() == "remove_delete"
    result = await _configure(
        hass,
        result,
        {
            "alive": True,
            "backups": False,
            "device_health": True,
            "system_health": False,
            "remove_mode": mode,
        },
    )
    await _finish(hass, result)
    assert init_integration.options["presets"] == {
        "alive": True,
        "backups": False,
        "device_health": True,
        "system_health": False,
    }
    heartbeats = init_integration.data[CONF_HEARTBEATS]
    assert "backups" not in heartbeats
    removed = init_integration.data.get("removed_monitors") or {}
    # Both presets turned off in one step are remembered (kept or paused).
    assert ("hb_backups" in removed) is (mode != "remove_delete")
    assert len(removed) == (0 if mode == "remove_delete" else 2)
    assert "system_health" not in heartbeats
    assert mock_client.delete_monitor.await_count == deleted
    assert mock_client.pause_monitor.await_count == paused


async def test_presets_on_provisions(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: Any
) -> None:
    """Turning a preset on creates its monitor when the entry reloads."""
    presets = {
        "alive": True,
        "backups": False,
        "device_health": False,
        "system_health": False,
    }
    heartbeats = {
        k: v
        for k, v in HEARTBEATS.items()
        if k not in ("backups", "device_health", "system_health")
    }
    mock_config_entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=heartbeats),
            options=entry_options(presets=presets),
        ),
    )
    result = await _open(hass, mock_config_entry, "presets")
    assert _schema(result)["backups"].default() is False
    mock_client.create_heartbeat.reset_mock()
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
                "remove_mode": "remove_delete",
            },
        ),
    )
    assert mock_config_entry.options["presets"]["backups"] is True
    assert "backups" in mock_config_entry.data[CONF_HEARTBEATS]
    mock_client.create_heartbeat.assert_awaited_once()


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
    user_input = {
        "poll_interval": 120,
        "silence_minutes": 10,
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
