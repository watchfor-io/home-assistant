"""Review #35: incident events (M3, M4).

M3: another home's incidents never make news here.

From the reviewer's probe: GET /homes fails at the first poll (another
home's incidents can't be told apart yet), then works. Those incidents
leave the list, but they were never this home's: no "resolved" event, no
"last resolved" on the all-clear card.

M4: this home's "<check>: sensors gone" incidents say ``cause:
sensors_gone`` (the blueprints skip them: a to-do, never an alarm).
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import async_capture_events

from custom_components.watchfor.api import Incident, WatchForConnectionError
from custom_components.watchfor.const import EVENT_INCIDENT

from .conftest import HOME_MONITOR, MockClient, make_summary
from .test_v070_other_homes import HOMES, OPEN, incident, poll, start


async def test_first_homes_read_fails_then_no_false_events(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """GET /homes fails at the first poll, works at the next: nothing fires."""
    mock_client.list_homes.side_effect = WatchForConnectionError("down")
    entry = await start(hass, mock_client, freezer, OPEN)
    assert sorted(entry.runtime_data.coordinator.data.incidents) == [201, 202, 203, 204]
    events = async_capture_events(hass, EVENT_INCIDENT)
    mock_client.list_homes.side_effect = None
    mock_client.list_homes.return_value = HOMES
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 3, "acknowledged": 1, "started_24h": 5}
    )
    await poll(hass, freezer)
    assert sorted(entry.runtime_data.coordinator.data.incidents) == [201, 204]
    assert [(e.data["incident_id"], e.data["type"]) for e in events] == []
    assert entry.runtime_data.extras.last_resolved is None


async def test_sensors_gone_cause_in_the_event(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Only this home's gone rule; a check's own rule or another monitor's: none."""
    entry = await start(hass, mock_client, freezer, [])
    events = async_capture_events(hass, EVENT_INCIDENT)
    listed = [
        incident(301, HOME_MONITOR, "Maple Street", "Water leak: sensors gone"),
        incident(302, HOME_MONITOR, "Maple Street", "Water leak"),
        incident(303, "mon_api", "API", "Gateway: sensors gone"),
    ]

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        return [i for i in listed if i.status == kwargs.get("status")]

    mock_client.list_incidents.side_effect = list_incidents
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 3, "firing_critical": 3, "started_24h": 3}
    )
    await poll(hass, freezer)
    causes = {e.data["incident_id"]: e.data.get("cause") for e in events}
    assert causes == {301: "sensors_gone", 302: None, 303: None}
    assert entry.runtime_data.coordinator.data.incidents.keys() == {301, 302, 303}
