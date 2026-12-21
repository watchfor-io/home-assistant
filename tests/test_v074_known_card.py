"""0.7.4 known: what the card gets, kept in frontend/test/fixtures/v074-known.json.

The card's tests read these payloads (never hand-made ones). Run with
WATCHFOR_WRITE_FIXTURES=1 to write them again.

- Device health with a low battery (WatchFor alerts on it as a warning) and
  with a critical one: the status card's headline says the row's word
  ("Device health: warning"), never "Device health failing" for a warning.
- Two entries on different WatchFor servers whose incidents have the same
  number: a Needs attention chip finds its own entry's incident.
"""

from __future__ import annotations

from datetime import timedelta
import json
import os
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.api import HomeAlerting
from custom_components.watchfor.const import (
    CONF_HOME,
    CONF_ORGANIZATION_ID,
    CONF_ORGANIZATION_NAME,
    CONF_SERVER,
    DOMAIN,
)
from custom_components.watchfor.websocket import build_payload

from .conftest import (
    NOW,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import home_ping  # noqa: F401
from .test_v071_bridge_hold import online, start, zigbee_entry
from .test_v071_restart import at, shown
from .test_zigbee import SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

CARD_FIXTURE = (
    Path(__file__).parents[1] / "frontend" / "test" / "fixtures" / "v074-known.json"
)


def scrubbed(value: Any, ids: dict[str, str]) -> Any:
    """Registry and entry ids (random per run) as stable placeholders."""
    if isinstance(value, dict):
        return {k: scrubbed(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [scrubbed(v, ids) for v in value]
    if isinstance(value, str) and value in ids:
        return ids[value]
    return value


def fixture_part(key: str, found: Any) -> None:
    """Write (WATCHFOR_WRITE_FIXTURES=1) or check one part of the card fixture."""
    stored: dict[str, Any] = (
        json.loads(CARD_FIXTURE.read_text(encoding="utf-8"))
        if CARD_FIXTURE.exists()
        else {}
    )
    if os.environ.get("WATCHFOR_WRITE_FIXTURES"):
        stored[key] = found
        CARD_FIXTURE.write_text(
            json.dumps(dict(sorted(stored.items())), indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
    assert stored.get(key) == found


async def test_the_cards_battery_payloads(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Device health failing on a low battery and on a critical one.

    A low battery: WatchFor alerts with "info" (the card: a warning). A
    critical one, alerted as critical in WatchFor (the card: a problem).
    """
    mock_client.get_home_alerting.return_value = HomeAlerting(
        checks={"batteries_critical": "critical"}
    )
    online(hass, z2m, "15")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry
    ids = {
        entry.entry_id: "entry-1",
        **{
            device_id: f"device-{n + 1}"
            for n, device_id in enumerate(z2m.device_ids.values())
        },
    }
    found: dict[str, Any] = {}
    low = shown(hass, entry, "device_health")
    assert (low["state"], low["severity"]) == ("failing", "info")
    ids[low["device_id"]] = "watch-device-1"
    found["low"] = low
    hass.states.async_set(z2m.battery, "5")
    await at(hass, freezer, NOW + timedelta(minutes=2))
    critical = shown(hass, entry, "device_health")
    assert (critical["state"], critical["severity"]) == ("failing", "critical")
    found["critical"] = critical
    fixture_part("device_health_battery", scrubbed(found, ids))
    await hass.config_entries.async_unload(entry.entry_id)


async def test_the_cards_two_servers_payload(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Two organizations on two WatchFor servers, each with its open incident 101 (on its API monitor)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    first = await setup_entry(hass, make_config_entry())
    second = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            title="Self-hosted",
            unique_id="org_self",
            data=entry_data(
                **{
                    CONF_SERVER: "https://watchfor.example.net",
                    CONF_ORGANIZATION_ID: "org_self",
                    CONF_ORGANIZATION_NAME: "Self-hosted",
                    CONF_HOME: None,
                }
            ),
            options=entry_options(),
            version=1,
            minor_version=2,
        ),
    )
    payload = build_payload(hass, None)
    entries = {e["entry_id"]: e for e in payload["entries"]}
    assert set(entries) == {first.entry_id, second.entry_id}
    ids = {first.entry_id: "entry-cloud", second.entry_id: "entry-self"}
    devices = sorted(dr.async_get(hass).devices, key=lambda d: sorted(d.identifiers))
    ids |= {device.id: f"device-{n + 1}" for n, device in enumerate(devices)}
    keep = ("entry_id", "organization", "monitors", "incidents", "open_incidents")
    found = []
    for entry in (first, second):
        shown = entries[entry.entry_id]
        # The same number on both servers (the collision the chip must survive).
        assert [i["id"] for i in shown["incidents"]] == [101]
        found.append({k: shown[k] for k in keep if k in shown})
    fixture_part("two_servers", scrubbed({"entries": found}, ids))
    for entry in (first, second):
        await hass.config_entries.async_unload(entry.entry_id)
