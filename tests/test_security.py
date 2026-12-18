"""Secrets never leave the coordinator: ping tokens, ping URLs and the API key.

A heartbeat monitor's target is its ping path (``/p/<token>``) and its
``ping_url`` the full ping URL; anyone holding either can ping it. Any
logged-in Home Assistant user can read entity states, the card payload and
Assist answers, so none of them may contain a token.
"""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import entity_registry as er, llm
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.watchfor import llm as watchfor_llm
from custom_components.watchfor.api import Monitor
from custom_components.watchfor.const import EVENT_INCIDENT
from custom_components.watchfor.coordinator import public_monitor, scrub_target

from .conftest import (
    API_KEY,
    HEARTBEATS,
    NOW,
    MockClient,
    make_config_entry,
    make_incident,
    make_summary,
    monitor_payloads,
    setup_entry,
)

TOKEN = "SECRETTOKEN"
SECRET_ROWS: list[dict[str, Any]] = [
    {
        "id": "mon_cron",
        "name": "Cron job",
        "type": "heartbeat",
        "target": f"/p/{TOKEN}1",
        "ping_url": f"https://ingest.example/p/{TOKEN}1",
        "status": "down",
        "tags": ["home-assistant"],
        "current_incident": {
            "id": 202,
            "severity": "critical",
            "status": "firing",
            "message": "Missed ping",
        },
    },
    {
        "id": "mon_push",
        "name": "Push check",
        "type": "push",
        "target": f"/p/{TOKEN}2",
        "status": "up",
    },
    {
        "id": "mon_url",
        "name": "Site with ping",
        "type": "http",
        "target": "https://example.net",
        "ping_url": f"https://ingest.example/p/{TOKEN}3",
        "status": "degraded",
    },
]
# Only WatchFor knows this one (not in Home Assistant): Assist's fallback.
FAR_ROW: dict[str, Any] = {
    "id": "mon_far",
    "name": "Far away cron",
    "type": "heartbeat",
    "target": f"/p/{TOKEN}4",
    "ping_url": f"https://ingest.example/p/{TOKEN}4",
    "status": "up",
}
ENTRY_SECRETS = [API_KEY, *(ref["ping_url"] for ref in HEARTBEATS.values())]


def assert_clean(value: Any, *, entry_secrets: bool = True) -> None:
    """No ping token (and no entry secret) anywhere in a JSON-able value."""
    dumped = json.dumps(value, default=str)
    assert TOKEN not in dumped
    assert "/p/" not in dumped
    if entry_secrets:
        for secret in ENTRY_SECRETS:
            assert secret not in dumped
        assert "secret-token" not in dumped


@pytest.fixture
async def leaky_org(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> MockConfigEntry:
    """The fake organization plus monitors whose rows carry ping tokens."""
    freezer.move_to(NOW)
    rows = [*monitor_payloads(), *SECRET_ROWS]

    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        all_rows = [*rows, FAR_ROW] if kwargs.get("max_items") == 500 else rows
        monitors = [Monitor.from_api(row) for row in all_rows]
        if status := kwargs.get("status"):
            monitors = [m for m in monitors if m.status == status]
        if tag := kwargs.get("tag"):
            monitors = [m for m in monitors if tag in m.tags]
        return monitors

    mock_client.list_monitors.side_effect = list_monitors
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 8, "up": 3, "degraded": 1, "down": 2, "paused": 1}
    )
    return await setup_entry(hass, make_config_entry())


def test_public_monitor() -> None:
    """Heartbeat targets and ping URLs are dropped; other monitors stay."""
    for row in [*SECRET_ROWS, FAR_ROW]:
        public = public_monitor(Monitor.from_api(row))
        assert public.target == ""
        assert public.ping_url is None
        assert public.id == row["id"]
    website = Monitor.from_api(monitor_payloads()[0])
    assert public_monitor(website) is website


async def test_coordinator_keeps_no_tokens(
    hass: HomeAssistant, leaky_org: MockConfigEntry
) -> None:
    """Monitors in scope and problem monitors are stored without secrets."""
    data = leaky_org.runtime_data.coordinator.data
    assert {"mon_cron", "mon_push", "mon_url"} <= set(data.monitors)
    for monitor in [*data.monitors.values(), *data.problem_monitors.values()]:
        assert TOKEN not in monitor.target
        assert monitor.ping_url is None or TOKEN not in monitor.ping_url


async def test_problem_monitors_keep_no_tokens(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Problem monitors outside the scope are cleaned as well."""
    freezer.move_to(NOW)

    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        if kwargs.get("status") == "down":
            return [Monitor.from_api(SECRET_ROWS[0])]
        return []

    mock_client.list_monitors.side_effect = list_monitors
    entry = make_config_entry()
    entry = await setup_entry(
        hass,
        make_config_entry(
            options={**entry.options, "monitor_scope": "tags", "monitor_tags": ["x"]}
        ),
    )
    problems = entry.runtime_data.coordinator.data.problem_monitors
    assert set(problems) == {"mon_cron"}
    assert problems["mon_cron"].target == ""
    assert problems["mon_cron"].ping_url is None


async def test_card_payloads(
    hass: HomeAssistant,
    leaky_org: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """watchfor/status and subscribe_status carry no secrets."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    status = (await client.receive_json())["result"]
    names = {m["name"] for m in status["entries"][0]["monitors"]}
    assert {"Cron job", "Push check", "Site with ping"} <= names
    assert_clean(status)

    await client.send_json_auto_id({"type": "watchfor/subscribe_status"})
    assert (await client.receive_json())["success"] is True
    event = await client.receive_json()
    assert event["type"] == "event"
    assert_clean(event)


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_entity_states(
    hass: HomeAssistant,
    leaky_org: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """No WatchFor entity state or attribute holds a secret."""
    entities = er.async_entries_for_config_entry(entity_registry, leaky_org.entry_id)
    assert len(entities) > 40
    states = []
    for entry in entities:
        state = hass.states.get(entry.entity_id)
        assert state is not None, entry.entity_id
        states.append({"state": state.state, "attributes": dict(state.attributes)})
    assert any(
        s["attributes"].get("friendly_name") == "Cron job Status" for s in states
    )
    assert_clean(states)


async def test_diagnostics(
    hass: HomeAssistant,
    leaky_org: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    """Diagnostics hold neither tokens nor the entry's key and ping URLs."""
    result = await get_diagnostics_for_config_entry(hass, hass_client, leaky_org)
    assert result["snapshot"]["monitors"] == 8
    assert_clean(result)


async def test_incident_events(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    leaky_org: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """Incident events of a heartbeat monitor carry no ping token."""
    events = async_capture_events(hass, EVENT_INCIDENT)
    incident = make_incident(
        incident_id=202, monitor_id="mon_cron", monitor_name="Cron job"
    )
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [incident]
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 8, "up": 3, "degraded": 1, "down": 2, "paused": 1},
        incidents={"firing": 2, "started_24h": 2},
    )
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    # 202 opened (101 disappears from the mocked list: resolved).
    assert sorted((e.data["type"], e.data["incident_id"]) for e in events) == [
        ("incident_opened", 202),
        ("incident_resolved", 101),
    ]
    assert_clean([e.data for e in events])
    assert_clean(dict(hass.states.get("event.cron_job_incident").attributes))


async def test_llm_tools(
    hass: HomeAssistant,
    leaky_org: MockConfigEntry,
    mock_client: MockClient,
    hass_admin_user: User,
) -> None:
    """Assist answers carry no ping token, also via the WatchFor fallback."""
    ctx = llm.LLMContext(
        platform="test",
        context=Context(user_id=hass_admin_user.id),
        language="en",
        assistant="conversation",
        device_id=None,
    )

    async def run(tool: llm.Tool, args: dict[str, Any]) -> llm.ToolResult:
        return await tool.async_call(
            hass, llm.ToolInput(tool_name=tool.name, tool_args=args), ctx
        )

    status = await run(watchfor_llm.StatusTool(), {})
    problems = status.data["organizations"][0]["problem_monitors"]
    assert {p["untrusted_text"]["name"] for p in problems} == {
        "API",
        "Cron job",
        "Site with ping",
    }
    assert_clean(status.data)

    found = await run(watchfor_llm.FindMonitorTool(), {"query": "cron"})
    assert [m["untrusted_text"]["name"] for m in found.data["monitors"]] == ["Cron job"]
    assert_clean(found.data)

    # Not in Home Assistant: the fallback list from WatchFor is cleaned too.
    mock_client.list_monitors.reset_mock()
    far = await run(watchfor_llm.FindMonitorTool(), {"query": "far away"})
    mock_client.list_monitors.assert_awaited_once_with(max_items=500)
    assert far.data["monitors"] == [
        {
            "type": "heartbeat",
            "status": "up",
            "uptime_30d_pct": None,
            "response_time_ms": None,
            "open_incident": None,
            "untrusted_text": {
                "name": "Far away cron",
                "target": None,
                "open_incident_rule": None,
            },
        }
    ]
    assert_clean(far.data)

    # The token itself finds nothing.
    by_token = await run(watchfor_llm.FindMonitorTool(), {"query": TOKEN.lower()})
    assert by_token.data == {"monitors": []}


@pytest.mark.parametrize(
    ("target", "clean"),
    [
        (
            "https://user:pass@shop.example/health?token=abc#frag",
            "https://shop.example/health",
        ),
        ("https://shop.example:8443/x?k=v", "https://shop.example:8443/x"),
        ("https://[2001:db8::1]:8443/x?k=v", "https://[2001:db8::1]:8443/x"),
        ("admin:secret@mail.example", "mail.example"),
        ("example.org?x=1", "example.org"),
        ("example.org", "example.org"),
        ("10.0.0.1:22", "10.0.0.1:22"),
    ],
)
def test_scrub_target(target: str, clean: str) -> None:
    """Targets shown to everyone lose credentials, queries and fragments."""
    assert scrub_target(target) == clean
    monitor = Monitor.from_api({"id": "m", "type": "http", "target": target})
    assert public_monitor(monitor).target == clean
