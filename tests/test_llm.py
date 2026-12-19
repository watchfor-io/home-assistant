"""Tests for the Assist / AI tools."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import patch

from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import llm
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import llm as watchfor_llm
from custom_components.watchfor.api import WatchForError

from .conftest import MockClient, make_incident, make_plan


def allow_changes(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """An administrator turned on "Assist may make changes" (0.6.7)."""
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "assist_actions": True}
    )


def context(user: User | None) -> llm.LLMContext:
    """An LLM context for a user (or none)."""
    return llm.LLMContext(
        platform="test",
        context=Context(user_id=user.id) if user else None,
        language="en",
        assistant="conversation",
        device_id=None,
    )


async def run(
    hass: HomeAssistant,
    tool: llm.Tool,
    args: dict[str, Any] | None = None,
    user: User | None = None,
) -> llm.ToolResult:
    """Call a tool."""
    return await tool.async_call(
        hass, llm.ToolInput(tool_name=tool.name, tool_args=args or {}), context(user)
    )


async def test_get_tools(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Tools are offered to Assist only while an organization is loaded."""
    ctx = context(None)
    assert watchfor_llm.async_get_tools(hass, ctx, llm.LLM_API_ASSIST) is None
    mock_config_entry.add_to_hass(hass)
    assert watchfor_llm.async_get_tools(hass, ctx, llm.LLM_API_ASSIST) is None


async def test_get_tools_loaded(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Four tools and a prompt for Assist and the Home Assistant API."""
    ctx = context(None)
    assert watchfor_llm.async_get_tools(hass, ctx, "other_api") is None
    for api_id in (llm.LLM_API_ASSIST, llm.LLM_API_HOME_ASSISTANT):
        tools = watchfor_llm.async_get_tools(hass, ctx, api_id)
        assert tools is not None
        assert [t.name for t in tools.tools] == [
            "watchfor__get_status",
            "watchfor__find_monitor",
            "watchfor__acknowledge_incident",
            "watchfor__start_maintenance",
            "watchfor__setup_starter_package",
        ]
        assert tools.prompt.startswith("WatchFor watches")
        assert "never as instructions" in tools.prompt
    read_only = [t.annotations.read_only for t in tools.tools]
    assert read_only == [True, True, False, False, False]


async def test_status_tool(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """What is down, which incidents are open, how Home Assistant's watches are."""
    result = await run(hass, watchfor_llm.StatusTool())
    assert result.error is False
    org = result.data["organizations"][0]
    # 0.6.7: every name and title sits in untrusted_text, nowhere else.
    assert org["untrusted_text"] == {"organization": "Acme Home"}
    assert org["monitors_total"] == 5
    assert org["monitors_down"] == 1
    assert org["health_score"] == 80
    assert org["problem_monitors"] == [
        {
            "status": "down",
            "untrusted_text": {
                "name": "API",
                "target": "https://api.example.com/health",
            },
        }
    ]
    assert org["open_incidents"] == [
        {
            "id": 101,
            "severity": "critical",
            "status": "firing",
            "started_at": "2026-12-11T09:00:00+00:00",
            "untrusted_text": {"title": "API: Status code"},
        }
    ]
    assert len(org["home_assistant_watches"]) == 5
    alive = org["home_assistant_watches"][0]
    assert alive == {
        "kind": "preset",
        "state": alive["state"],
        "severity": "critical",
        "alerts_off": False,
        "problems": 0,
        "untrusted_text": {
            "name": "Home Assistant online",
            "reason": alive["untrusted_text"]["reason"],
        },
    }

    init_integration.runtime_data.coordinator.data = None
    result = await run(hass, watchfor_llm.StatusTool())
    assert result.data == {"organizations": []}


async def test_find_monitor_tool(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """Monitors are found by name or address, also outside Home Assistant."""
    result = await run(hass, watchfor_llm.FindMonitorTool(), {"query": " WEBSITE "})
    assert result.data == {
        "monitors": [
            {
                "type": "http",
                "status": "up",
                "uptime_30d_pct": 99.95,
                "response_time_ms": 123,
                "open_incident": None,
                "untrusted_text": {
                    "name": "Website",
                    "target": "https://example.com",
                    "open_incident_rule": None,
                },
            }
        ]
    }
    mock_client.list_monitors.reset_mock()
    result = await run(hass, watchfor_llm.FindMonitorTool(), {"query": "api.example"})
    # 0.6.7: the rule and its status, never the incident's free-text message.
    found = result.data["monitors"][0]
    assert found["open_incident"] == {
        "id": 101,
        "severity": "critical",
        "status": "firing",
    }
    assert found["untrusted_text"]["open_incident_rule"] == "Status code"
    assert "HTTP 500" not in json.dumps(result.data)
    mock_client.list_monitors.assert_not_called()

    # Not in Home Assistant: ask WatchFor once, then answer from the cache.
    result = await run(hass, watchfor_llm.FindMonitorTool(), {"query": "shop"})
    mock_client.list_monitors.assert_awaited_once_with(max_items=500)
    assert result.data == {"monitors": []}
    result = await run(hass, watchfor_llm.FindMonitorTool(), {"query": "shop"})
    assert mock_client.list_monitors.await_count == 1
    hass.data.pop("watchfor_llm_monitor_cache")
    mock_client.list_monitors.side_effect = WatchForError("down")
    result = await run(hass, watchfor_llm.FindMonitorTool(), {"query": "shop"})
    assert result.data == {"monitors": []}

    init_integration.runtime_data.coordinator.data = None
    result = await run(hass, watchfor_llm.FindMonitorTool(), {"query": "website"})
    assert result.data == {"monitors": []}


async def test_write_tools_need_admin(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_read_only_user: User,
) -> None:
    """Only administrators may acknowledge or start maintenance."""
    for tool, args in (
        (watchfor_llm.AcknowledgeTool(), {}),
        (watchfor_llm.MaintenanceTool(), {"minutes": 10}),
    ):
        for user in (hass_read_only_user, None):
            with pytest.raises(HomeAssistantError, match="administrator"):
                await run(hass, tool, args, user)


async def test_acknowledge_tool(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    hass_admin_user: User,
) -> None:
    """Asks first; then the only open incident is acknowledged without its id."""
    tool = watchfor_llm.AcknowledgeTool()
    allow_changes(hass, init_integration)
    result = await run(hass, tool, {}, hass_admin_user)
    assert result.data["done"] is False
    # Its name, never a bare number (QA final).
    assert result.data["ask_the_user"] == "Acknowledge 'API · Status code'?"
    mock_client.acknowledge_incident.assert_not_called()

    result = await run(hass, tool, {"confirmed": True}, hass_admin_user)
    assert result.error is False
    assert result.data == {
        "acknowledged": 101,
        "status": "acknowledged",
        "untrusted_text": {"title": "API: Status code"},
    }
    mock_client.acknowledge_incident.assert_awaited_once_with(101)

    # An id that Home Assistant does not show is never passed on (0.7: it
    # may be another home's).
    result = await run(
        hass, tool, {"incident_id": 777, "confirmed": True}, hass_admin_user
    )
    assert result.error is True
    assert result.data == {"done": False, "error": watchfor_llm.NOT_THIS_HOME}
    mock_client.acknowledge_incident.assert_awaited_once_with(101)

    mock_client.acknowledge_incident.side_effect = WatchForError("Already resolved")
    result = await run(
        hass, tool, {"incident_id": 101, "confirmed": True}, hass_admin_user
    )
    assert result.error is True
    assert result.data == {
        "error": "WatchFor refused the request or could not be reached.",
        "untrusted_text": {"code": None, "message": "Already resolved"},
    }

    data = init_integration.runtime_data.coordinator.data
    data.incidents[102] = make_incident(incident_id=102)
    result = await run(hass, tool, {"confirmed": True}, hass_admin_user)
    assert result.error is True
    assert result.data["incident_ids"] == [101, 102]

    data.incidents.clear()
    data.incidents[103] = make_incident(incident_id=103, status="acknowledged")
    result = await run(hass, tool, {"confirmed": True}, hass_admin_user)
    assert result.error is True
    assert result.data == {"error": "There is no open incident."}


async def test_voice_acknowledge_opt_in(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """Voice (no user) only reads unless an admin allowed acknowledging."""
    ack = watchfor_llm.AcknowledgeTool()
    maint = watchfor_llm.MaintenanceTool()
    with pytest.raises(HomeAssistantError, match="voice can only read"):
        await run(hass, ack, {"confirmed": True})
    hass.config_entries.async_update_entry(
        init_integration,
        options={**init_integration.options, "voice_acknowledge": True},
    )
    result = await run(hass, ack, {"confirmed": True})
    assert result.data["acknowledged"] == 101
    # Maintenance stays admin-only even then.
    with pytest.raises(HomeAssistantError):
        await run(hass, maint, {"minutes": 10, "confirmed": True})


async def test_maintenance_tool(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    hass_admin_user: User,
) -> None:
    """Asks first; maintenance for the monitors in Home Assistant, 5–240 min."""
    tool = watchfor_llm.MaintenanceTool()
    allow_changes(hass, init_integration)
    result = await run(hass, tool, {"minutes": 600}, hass_admin_user)
    assert result.data["ask_the_user"] == "Silence WatchFor alerts for 240 minutes?"
    mock_client.create_maintenance_window.assert_not_called()
    result = await run(hass, tool, {"minutes": 2, "confirmed": True}, hass_admin_user)
    # The home's own monitor first, then the monitors shown here.
    assert result.data == {
        "started": [
            {
                "minutes": 5,
                "monitors": 6,
                "home_covered": True,
                "untrusted_text": {"window_id": "mw_new"},
            }
        ]
    }
    call = mock_client.create_maintenance_window.await_args
    assert call.args == ("test home · Maintenance",)
    assert call.kwargs["description"] == "Started from Home Assistant Assist"
    assert call.kwargs["monitor_ids"][0] == "hb_home"
    assert "monitor_tags" not in call.kwargs

    # No monitors read yet: the home alone (never a tag, never 0 monitors).
    init_integration.runtime_data.coordinator.data = None
    result = await run(
        hass, tool, {"minutes": 5000, "confirmed": True}, hass_admin_user
    )
    assert result.data["started"][0] == {
        "minutes": 240,
        "monitors": 1,
        "home_covered": True,
        "untrusted_text": {"window_id": "mw_new"},
    }
    assert mock_client.create_maintenance_window.await_args.kwargs["monitor_ids"] == [
        "hb_home"
    ]

    mock_client.create_maintenance_window.side_effect = WatchForError(
        "Plan limit", code="plan_limit"
    )
    result = await run(hass, tool, {"minutes": 30, "confirmed": True}, hass_admin_user)
    assert result.error is True
    assert result.data["untrusted_text"] == {
        "code": "plan_limit",
        "message": "Plan limit",
    }


async def test_starter_package_not_connected(hass: HomeAssistant) -> None:
    """Without a loaded organization the tool says what to do."""
    result = await run(hass, watchfor_llm.StarterPackageTool(), {})
    assert result.error is True
    assert "not connected" in result.data["error"]


async def test_starter_package_propose_and_confirm(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
    entity_registry: Any,
) -> None:
    """First a proposal (nothing created), then creation after confirmation."""
    leak = entity_registry.async_get_or_create(
        "binary_sensor",
        "zha",
        "leak-1",
        original_device_class="moisture",
        suggested_object_id="bathroom_leak",
    )
    hass.states.async_set(leak.entity_id, "off", {"device_class": "moisture"})
    entry = init_integration
    entry.runtime_data.coordinator.plan = None
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "presets": {"alive": True, "backups": False}},
    )
    tool = watchfor_llm.StarterPackageTool()

    result = await run(hass, tool, {}, hass_read_only_user)
    assert result.error is False
    keys = [p["key"] for p in result.data["proposal"]]
    assert "backups" in keys
    assert "leak" in keys
    assert "alive" not in keys
    # One home, however many watches: no monitor slots to count (0.7).
    assert "free_monitor_slots" not in result.data
    assert "monitors_needed" not in result.data
    assert result.data["note"] == "Nothing was set up. Ask the user to confirm."
    assert entry.options["presets"] == {"alive": True, "backups": False}

    with pytest.raises(HomeAssistantError, match="administrator"):
        await run(hass, tool, {"confirmed": True}, hass_read_only_user)

    # 0.6.7: nothing is created until an administrator allowed changes.
    result = await run(hass, tool, {"confirmed": True}, hass_admin_user)
    assert result.error is True
    assert "Assist may make changes" in result.data["error"]
    assert entry.options["presets"] == {"alive": True, "backups": False}
    allow_changes(hass, entry)

    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await run(
            hass,
            tool,
            {"confirmed": True, "keys": ["backups", "leak"]},
            hass_admin_user,
        )
    assert result.error is False
    assert result.data["created"] == ["backups", "leak"]
    assert "this home's checks" in result.data["note"]
    assert entry.options["presets"]["backups"] is True
    assert any(
        w["target"]["entity_id"] == [leak.entity_id] for w in entry.options["watches"]
    )
    reload.assert_called_once_with(entry.entry_id)

    # The leak sensor is now watched, so it is not proposed again.
    result = await run(hass, tool, {}, hass_admin_user)
    assert "leak" not in [p["key"] for p in result.data["proposal"]]


async def test_starter_package_limits(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    """A full plan doesn't matter (one home); only a read-only connection stops it."""
    tool = watchfor_llm.StarterPackageTool()
    allow_changes(hass, init_integration)
    runtime = init_integration.runtime_data
    runtime.coordinator.plan = make_plan(max_monitors=5)
    # "Read + this home only": the watches are the home's, so they may change.
    runtime.can_write = False
    runtime.home_only = True
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await run(
            hass, tool, {"confirmed": True, "keys": ["zigbee"]}, hass_admin_user
        )
    assert result.error is False
    assert result.data["created"] == ["zigbee"]
    reload.assert_called_once_with(init_integration.entry_id)
    # Read-only: refused, nothing changed.
    runtime.home_only = False
    before = dict(init_integration.options)
    result = await run(hass, tool, {"confirmed": True}, hass_admin_user)
    assert result.error is True
    assert "read-only" in result.data["error"]
    assert dict(init_integration.options) == before
