"""0.7: the card's incidents carry their alert rule's name.

In home mode WatchFor names a check's rule after the check, so the card can
tell which of the home monitor's incidents are a watch's, and whether someone
acknowledged them.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator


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
