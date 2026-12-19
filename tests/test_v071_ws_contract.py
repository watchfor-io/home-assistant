"""QA 0.7.1: the card's websocket contract, from the integration's side.

``frontend/contract/ws-contract.json`` says what each ``watchfor/*`` command
sends. Every answer of the whole suite is held to it (ws_contract_plugin.py);
here: the commands themselves, the payloads recorded from a real Home
Assistant, the id forms the card relies on, and the few fields no other test
produces.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.const import CONF_WATCHES, PRESET_DEVICE_HEALTH

from .conftest import (
    CUSTOM_WATCH,
    WATCH_ID,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import home_ping  # noqa: F401
from .ws_contract import load, real_fixtures, validate

CONTRACT = load()
PRESETS = {"alive", "backups", "device_health", "system_health", "zigbee"}


async def _ws(client: Any, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def test_the_commands_are_the_contracts(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """Every watchfor/* command registered has its answer in the contract, and back."""
    await setup_entry(hass, make_config_entry())
    registered = {t for t in hass.data["websocket_api"] if t.startswith("watchfor/")}
    assert registered == set(CONTRACT.commands)
    assert set(CONTRACT.raw["ids"]["accepts_status_watch_id"]) <= registered


@pytest.mark.parametrize(
    ("name", "fixture"), real_fixtures(), ids=[n for n, _ in real_fixtures()]
)
def test_the_real_payloads_fit(name: str, fixture: dict[str, Any]) -> None:
    """What a real Home Assistant sent (harness/fixtures/real) fits the contract."""
    if "error" in fixture:
        assert fixture["error"]["code"] in ("not_found", "read_only", "unauthorized")
        return
    command = fixture["request"]["type"]
    body = fixture.get("result", fixture.get("event"))
    assert validate(CONTRACT, command, body, name).errors == []


async def test_status_ids(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A preset is its key; a watch of your own is watch_<its option id>."""
    await setup_entry(hass, make_config_entry())
    client = await hass_ws_client(hass)
    watches = (await _ws(client, {"type": "watchfor/status"}))["result"]["entries"][0][
        "watches"
    ]
    custom = [w for w in watches if w["kind"] == "custom"]
    assert [w["id"] for w in custom] == [WATCH_KEY] == [f"watch_{WATCH_ID}"]
    assert {w["id"] for w in watches if w["kind"] == "preset"} <= PRESETS


async def test_the_editor_takes_the_id_the_status_payload_gives(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The card opens "Edit this watch" with the watch's id from watchfor/status.

    0.7.1 QA: the editor's commands matched the option id only, so the card
    said "This watch no longer exists" for every watch of your own.
    """
    entry = await setup_entry(hass, make_config_entry())
    client = await hass_ws_client(hass)
    got = await _ws(client, {"type": "watchfor/watches/get", "watch_id": WATCH_KEY})
    assert got.get("success"), got.get("error")
    assert got["result"]["watch"]["name"] == CUSTOM_WATCH["name"]
    saved = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": WATCH_KEY,
            "watch": {"name": "Garage freezer"},
        },
    )
    assert saved.get("success"), saved.get("error")
    assert saved["result"]["saved"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options[CONF_WATCHES][0]["name"] == "Garage freezer"


async def test_the_other_watch_commands_take_it_too(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A watch's incidents and its sensors' candidates: the status payload's id."""
    await setup_entry(hass, make_config_entry())
    client = await hass_ws_client(hass)
    incidents = await _ws(
        client, {"type": "watchfor/watch/incidents", "watch": WATCH_KEY}
    )
    assert incidents["success"]
    assert incidents["result"]["watch"] == WATCH_KEY
    candidates = await _ws(
        client,
        {
            "type": "watchfor/sensors/candidates",
            "watch": WATCH_KEY,
            "entity_id": CUSTOM_WATCH["target"]["entity_id"][0],
        },
    )
    assert candidates["success"]


async def test_a_target_of_devices_areas_and_labels(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The editor gets a target's devices, areas and labels back as lists."""
    area = ar.async_get(hass).async_create("Garage")
    other = MockConfigEntry(domain="test")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id,
        identifiers={("test", "freezer")},
        name="Freezer",
    )
    watch = {
        **CUSTOM_WATCH,
        "target": {
            "entity_id": CUSTOM_WATCH["target"]["entity_id"],
            "device_id": [device.id],
            "area_id": [area.id],
            "label_id": ["cold"],
        },
    }
    await setup_entry(
        hass, make_config_entry(options=entry_options(**{CONF_WATCHES: [watch]}))
    )
    client = await hass_ws_client(hass)
    got = await _ws(client, {"type": "watchfor/watches/get", "watch_id": WATCH_ID})
    target = got["result"]["watch"]["target"]
    assert (target["device_id"], target["area_id"], target["label_id"]) == (
        [device.id],
        [area.id],
        ["cold"],
    )


async def test_a_count_of_a_total(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A latest-check metric "N of M" (an API monitor's failed assertions)."""
    await setup_entry(hass, make_config_entry())
    mock_client.get_monitor_detail.return_value = {
        "type": "api",
        "latest": {"assertions_failed": 1, "assertions_total": 4, "status_code": 200},
    }
    client = await hass_ws_client(hass)
    got = await _ws(client, {"type": "watchfor/latest", "monitor_id": "mon_web"})
    metrics = {m["key"]: m for m in got["result"]["metrics"]}
    assert metrics["assertions_failed"] == {
        "key": "assertions_failed",
        "value": 1,
        "unit": "count",
        "of": 4,
    }


def test_device_health_is_a_preset() -> None:
    """The preset ids the contract lists are the integration's."""
    assert PRESET_DEVICE_HEALTH in PRESETS
