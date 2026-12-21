"""0.6.7: "Who sees monitors and incidents" and "Assist may make changes".

Everyone (the default) sees what they saw before. With "Administrators
only", other users get the home's health in the card, the sidebar dashboard
(the same payload) and the read commands; administrators see everything.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, PropertyMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.visibility import ADMINS_ONLY_NOTE
from custom_components.watchfor.websocket import home_health_only

HIDDEN_LISTS = ("monitors", "hosts", "incidents", "expiring")


def set_visible_to(hass: HomeAssistant, entry: MockConfigEntry, value: str) -> None:
    """Choose who sees the organization's monitors."""
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "monitors_visible_to": value}
    )


def assert_home_only(payload: dict[str, Any]) -> None:
    """The home's health is all there is."""
    for key in HIDDEN_LISTS:
        assert payload[key] == [], key
    assert payload["organization"] is None
    assert payload["open_incidents"] == 0
    assert payload["health_score"] is None
    assert payload["monitors_total"] == 0
    assert payload["monitors_truncated"] is False
    assert payload["expiry_pending"] == 0
    assert payload["extras"]["maintenance"] == []
    assert payload["extras"]["last_resolved"] is None
    assert "sensor_groups_offer" not in payload["extras"]
    assert payload["monitors_hidden"] is True
    # Home health stays: the watches, the home (without its link), what the
    # connection may change and whether Homes exist (0.7).
    assert len(payload["watches"]) == 5
    assert "silenced" in payload
    assert payload["access"] == "write"
    assert payload["homes_unavailable"] is False
    assert payload["home"]["url"] is None
    assert payload["home"]["over_limit"] == []
    assert payload["home"]["check_limit"] == 64


def assert_everything(payload: dict[str, Any]) -> None:
    """As before 0.6.7."""
    assert payload["monitors"]
    assert payload["incidents"]
    assert payload["organization"]["name"] == "Acme Home"
    assert "monitors_hidden" not in payload


@pytest.fixture(params=["admin", "user"])
async def ws_user(
    request: pytest.FixtureRequest,
    hass_access_token: str,
    hass_read_only_access_token: str,
) -> tuple[str, str]:
    """Who connects: an administrator or another user."""
    token = (
        hass_access_token if request.param == "admin" else hass_read_only_access_token
    )
    return request.param, token


@pytest.mark.parametrize("visible_to", ["everyone", "admins"])
async def test_status_and_subscription(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    ws_user: tuple[str, str],
    visible_to: str,
) -> None:
    """The card's (and dashboard's) payload follows the setting."""
    who, token = ws_user
    set_visible_to(hass, init_integration, visible_to)
    hidden = visible_to == "admins" and who != "admin"
    client = await hass_ws_client(hass, token)

    await client.send_json_auto_id({"type": "watchfor/status"})
    answer = await client.receive_json()
    assert answer["success"]
    payload = answer["result"]["entries"][0]
    (assert_home_only if hidden else assert_everything)(payload)

    await client.send_json_auto_id({"type": "watchfor/subscribe_status"})
    assert (await client.receive_json())["success"]
    event = await client.receive_json()
    payload = event["event"]["entries"][0]
    (assert_home_only if hidden else assert_everything)(payload)


@pytest.mark.parametrize("visible_to", ["everyone", "admins"])
async def test_history_latest_and_watch_incidents(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    ws_user: tuple[str, str],
    visible_to: str,
) -> None:
    """A monitor's history and latest check, a watch's incidents."""
    who, token = ws_user
    set_visible_to(hass, init_integration, visible_to)
    hidden = visible_to == "admins" and who != "admin"
    client = await hass_ws_client(hass, token)

    for command in ("watchfor/history", "watchfor/latest"):
        await client.send_json_auto_id({"type": command, "monitor_id": "mon_web"})
        answer = await client.receive_json()
        if hidden:
            assert not answer["success"]
            assert answer["error"] == {
                "code": "unauthorized",
                "message": ADMINS_ONLY_NOTE,
            }
        else:
            assert answer["success"], answer
            assert answer["result"]["monitor_id"] == "mon_web"

    # A watch's own incidents are the home monitor's: home health, everyone's.
    await client.send_json_auto_id(
        {"type": "watchfor/watch/incidents", "watch": "alive"}
    )
    answer = await client.receive_json()
    assert answer["success"]
    assert answer["result"]["watch"] == "alive"
    assert "monitors_hidden" not in answer["result"]

    # With links into WatchFor: none for those who may not see its monitors.
    listed = {
        "watch": "system_health",
        "supported": True,
        "total": 1,
        "all_url": "https://watchfor.io/dashboard/organization/homes/h?tab=incidents",
        # A whole row, as async_watch_incidents builds it (the card's contract).
        "incidents": [
            {
                "id": 1,
                "title": "System health",
                "rule_name": "System health",
                "check_key": "system_health",
                "reason": "1 update waiting",
                "severity": "warning",
                "status": "resolved",
                "started_at": "2026-12-11T09:00:00+00:00",
                "resolved_at": "2026-12-11T10:00:00+00:00",
                "url": "https://watchfor.io/dashboard/x/1",
            }
        ],
    }
    with patch(
        "custom_components.watchfor.websocket.async_watch_incidents",
        new=AsyncMock(return_value=listed),
    ):
        await client.send_json_auto_id(
            {"type": "watchfor/watch/incidents", "watch": "system_health"}
        )
        result = (await client.receive_json())["result"]
    if hidden:
        assert result["all_url"] is None
        assert result["incidents"] == [{**listed["incidents"][0], "url": None}]
    else:
        assert result == listed


@pytest.mark.parametrize("visible_to", ["everyone", "admins"])
async def test_home_monitors_stay_everyones(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    ws_user: tuple[str, str],
    visible_to: str,
) -> None:
    """The home's monitor: history for everyone (0.7: no per-watch monitors)."""
    role, token = ws_user
    set_visible_to(hass, init_integration, visible_to)
    home = init_integration.runtime_data.heartbeats.home
    client = await hass_ws_client(hass, token)
    with patch.object(
        type(home), "monitor_id", new_callable=PropertyMock, return_value="mon_home"
    ):
        for command in ("watchfor/history", "watchfor/latest"):
            await client.send_json_auto_id({"type": command, "monitor_id": "mon_home"})
            answer = await client.receive_json()
            assert answer["success"], (command, answer)
            assert answer["result"]["monitor_id"] == "mon_home"
        # An old per-watch monitor (0.6.x) is no home health any more: it is
        # the organization's, like any monitor.
        await client.send_json_auto_id(
            {"type": "watchfor/history", "monitor_id": "hb_alive"}
        )
        answer = await client.receive_json()
        hidden = visible_to == "admins" and role != "admin"
        assert answer["success"] is not hidden, answer


async def test_not_loaded_stays_not_found(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    """No loaded organization: "unknown monitor", as before."""
    set_visible_to(hass, init_integration, "admins")
    await hass.config_entries.async_unload(init_integration.entry_id)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": "watchfor/latest", "monitor_id": "m"})
    answer = await client.receive_json()
    assert answer["error"]["code"] == "not_found"


def test_home_health_only_keeps_the_home() -> None:
    """The home stays, without its WatchFor link."""
    payload = {
        "entry_id": "e",
        "home": {"mode": "home", "state": "active", "url": "https://x/h"},
        "extras": {"tips_dismissed": ["a"], "usage": {"automations": True}},
        "watches": [{"id": "alive"}],
    }
    hidden = home_health_only(payload)
    assert hidden["home"] == {"mode": "home", "state": "active", "url": None}
    assert hidden["extras"]["tips_dismissed"] == ["a"]
    assert hidden["extras"]["usage"] == {"automations": True}
    assert hidden["watches"] == [{"id": "alive"}]
    assert home_health_only({**payload, "home": None})["home"] is None


# ---------------------------------------------------------------- options flow


async def _open(hass: HomeAssistant, entry: MockConfigEntry, step: str) -> Any:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def test_options_monitors_visible_to(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Everyone by default; "Administrators only" is stored."""
    result = await _open(hass, init_integration, "monitors")
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["monitors_visible_to"].default() == "everyone"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "monitor_scope": "all",
            "monitor_tags": [],
            "show_hosts": True,
            "monitors_visible_to": "admins",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert init_integration.options["monitors_visible_to"] == "admins"
    result = await _open(hass, init_integration, "monitors")
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["monitors_visible_to"].default() == "admins"


async def test_options_assist_actions(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Off by default; an administrator turns it on under Advanced settings."""
    result = await _open(hass, init_integration, "advanced")
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["assist_actions"].default() is False
    user_input = {
        str(key): key.default()
        for key in result["data_schema"].schema
        if callable(getattr(key, "default", None))
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**user_input, "assist_actions": True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert init_integration.options["assist_actions"] is True


def test_ai_step_warns_about_mcp() -> None:
    """The MCP opt-in says plainly that the AI gets every tool, deletes too."""
    root = Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN
    strings = json.loads((root / "strings.json").read_text())
    for step in ("ai", "ai_no_agent"):
        text = strings["options"]["step"][step]["sections"]["advanced"][
            "data_description"
        ]["prepare_mcp"]
        assert "**Careful:**" in text
        assert "deleting monitors" in text
        assert "also by voice" in text
    ai = strings["options"]["step"]["ai"]["description"]
    assert "**Assist may make changes**" in ai
    for code in ("lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"):
        other = json.loads((root / "translations" / f"{code}.json").read_text())
        mcp = other["options"]["step"]["ai"]["sections"]["advanced"][
            "data_description"
        ]["prepare_mcp"]
        assert "**" in mcp
        assert mcp != text
        label = other["options"]["step"]["advanced"]["data"]["assist_actions"]
        assert f"**{label}**" in other["options"]["step"]["ai"]["description"]
