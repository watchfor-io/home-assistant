"""0.7: the card's incidents carry their alert rule's name.

In home mode WatchFor names a check's rule after the check, so the card can
tell which of the home monitor's incidents are a watch's, and whether someone
acknowledged them.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import Incident
from custom_components.watchfor.home import HOME_ALIVE_RULES
from custom_components.watchfor.websocket import build_payload

from .conftest import (
    HOME_MONITOR,
    MockClient,
    entry_options,
    incident_payload,
    make_config_entry,
    make_summary,
    setup_entry,
)


async def test_incidents_carry_rule_name(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The rule's name, as WatchFor has it."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    answer = await client.receive_json()
    assert answer["success"]
    incidents = answer["result"]["entries"][0]["incidents"]
    assert incidents
    assert [i["rule_name"] for i in incidents] == ["Status code"] * len(incidents)


async def test_lithuanian_names_keep_matching_watchfor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Shown in Lithuanian; matched by WatchFor's names (its rules carry those).

    A watch made in English ("Water leak") shows as "Vandens nuotėkis" in a
    Lithuanian Home Assistant, but its ``check_names`` stay "Water leak", so
    the incident on that rule (and its acknowledgement) is still its own.
    The online watch's are WatchFor's fixed words in every language.
    """
    hass.config.language = "lt"
    hass.states.async_set("binary_sensor.leak", "on")
    options = entry_options(
        presets={"alive": True},
        watches=[
            {
                "id": "aaaaaaaaaaaa",
                "name": "Water leak",
                "target": {"entity_id": ["binary_sensor.leak"]},
                "condition": "state_is",
                "value": "on",
                "for_minutes": 0,
                "severity": "critical",
            }
        ],
    )
    entry = await setup_entry(hass, make_config_entry(options=options))
    acked = incident_payload(301, status="acknowledged", monitor_id=HOME_MONITOR)
    listed = [Incident.from_api({**acked, "rule": {"name": "Water leak"}})]

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        return [i for i in listed if i.status == kwargs.get("status")]

    mock_client.list_incidents.side_effect = list_incidents
    # The counts change (someone acknowledged it): the lists are read again.
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 0, "acknowledged": 1, "started_24h": 1}
    )
    await entry.runtime_data.coordinator.async_refresh()
    payload = build_payload(hass, None)["entries"][0]
    watch = next(w for w in payload["watches"] if w["id"] == "watch_aaaaaaaaaaaa")
    assert watch["name"] == "Vandens nuotėkis"
    assert watch["check_names"] == ["Water leak"]
    incident = next(i for i in payload["incidents"] if i["id"] == 301)
    assert incident["rule_name"] in watch["check_names"]
    assert incident["acknowledged"] is True
    alive = next(w for w in payload["watches"] if w["id"] == "alive")
    assert alive["name"] != alive["check_names"][0]
    assert alive["check_names"] == list(HOME_ALIVE_RULES)
