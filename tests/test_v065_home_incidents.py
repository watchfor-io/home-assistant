"""0.6.5: a home-mode watch's recent incidents (the home monitor's, by rule)."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import HomePingAnswer
from custom_components.watchfor.api.models import Incident
from custom_components.watchfor.const import CONF_PRIVATE_MODE
from custom_components.watchfor.home import check_defs

from .conftest import (
    HOME_MONITOR,
    WATCH_ID,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)


@pytest.fixture
def home_ping(mock_client: MockClient) -> Generator[AsyncMock]:
    """Patch the home's pings (alive and reports); the home exists."""
    ping = AsyncMock(return_value=HomePingAnswer(200, 60, "active"))
    with patch("custom_components.watchfor.home.send_home_ping", new=ping):
        yield ping


async def _ws(client: Any, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def test_a_home_watch_knows_its_check_names(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The home monitor's id, and per watch the names its rules carry."""
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(), options=entry_options())
    )
    names = {d.key: d.registration()["name"] for d in check_defs(hass, entry.options)}
    client = await hass_ws_client(hass)
    [payload] = (await _ws(client, {"type": "watchfor/status"}))["result"]["entries"]
    assert payload["home"]["monitor_id"] == HOME_MONITOR
    watches = {w["id"]: w for w in payload["watches"]}
    assert watches["device_health"]["check_names"] == [
        names["devices_offline"],
        names["batteries_low"],
        names["batteries_critical"],
    ]
    assert watches["system_health"]["check_names"] == [names["system_health"]]
    assert watches[f"watch_{WATCH_ID}"]["check_names"] == ["Freezer"]
    # The alive preset is the home itself: no check of its own, but WatchFor's
    # rules for the home (it went silent; its reports stopped) are its (0.7).
    assert watches["alive"]["check_names"] == [
        "Home Assistant unreachable",
        "Home Assistant: checks not reporting",
    ]


async def test_private_names_are_the_registered_ones(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Private mode: "Watch 1", as WatchFor got it (and named its rule)."""
    await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(),
            options=entry_options(**{CONF_PRIVATE_MODE: True}),
        ),
    )
    client = await hass_ws_client(hass)
    [payload] = (await _ws(client, {"type": "watchfor/status"}))["result"]["entries"]
    watches = {w["id"]: w for w in payload["watches"]}
    assert watches[f"watch_{WATCH_ID}"]["check_names"] == ["Watch 1"]


async def test_the_home_monitors_history_and_rule_names(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """History and latest accept the home monitor; incidents carry the rule."""
    await setup_entry(
        hass, make_config_entry(data=entry_data(), options=entry_options())
    )
    mock_client.get_monitor_uptime.return_value = {
        "incidents": [{"id": 700, "started_at": "2026-12-17T09:00:00Z"}]
    }
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [
        Incident.from_api(
            {
                "id": 700,
                "status": "resolved",
                "severity": "critical",
                "message": "Freezer",
                "monitor": {"id": HOME_MONITOR, "name": "Home"},
                "rule": {"name": "Freezer"},
            }
        )
    ]
    client = await hass_ws_client(hass)
    answer = await _ws(
        client, {"type": "watchfor/history", "monitor_id": HOME_MONITOR, "range": "30d"}
    )
    [row] = answer["result"]["recent_incidents"]
    assert (row["id"], row["rule_name"]) == (700, "Freezer")
    latest = AsyncMock(return_value={"monitor_id": HOME_MONITOR})
    with patch("custom_components.watchfor.websocket.async_get_latest", new=latest):
        answer = await _ws(
            client, {"type": "watchfor/latest", "monitor_id": HOME_MONITOR}
        )
        assert answer["result"] == {"monitor_id": HOME_MONITOR}
        # Any other monitor still has to be one the entry shows.
        answer = await _ws(client, {"type": "watchfor/latest", "monitor_id": "nope"})
        assert answer["error"]["code"] == "not_found"
