"""0.3.3: TVs, speakers and consoles are not counted as offline by default."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.const import DEFAULT_IGNORE_MEDIA

from .conftest import MockClient, entry_options, make_config_entry, setup_entry


async def _tv_offline(hass: HomeAssistant) -> MockConfigEntry:
    """A DLNA TV that is switched off (its media player unavailable)."""
    other = MockConfigEntry(domain="dlna_dmr")
    other.add_to_hass(hass)
    other.mock_state(hass, ConfigEntryState.LOADED)
    tv = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id,
        identifiers={("dlna_dmr", "tv")},
        name="Samsung Q77AA 75 TV",
    )
    player = (
        er.async_get(hass)
        .async_get_or_create("media_player", "dlna_dmr", "tv", device_id=tv.id)
        .entity_id
    )
    hass.states.async_set(player, "unavailable")
    return other


async def test_tvs_not_counted_by_default(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Absent option = on: the TV gives no incident, is listed quietly, and counts as ignored."""
    assert DEFAULT_IGNORE_MEDIA is True
    other = await _tv_offline(hass)
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    assert "ignore_media_devices" not in entry.options
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["device_health"]
    assert runner.evaluator is not None
    later = dt_util.utcnow() + timedelta(hours=1)
    runner.result = runner.evaluator.evaluate(later)
    # No problem: WatchFor gets an OK report (no incident).
    assert runner.result.ok is True
    mock_send_ping.reset_mock()
    await manager._ping(runner, ok=True, body=runner.result.reason)
    signal, body = mock_send_ping.await_args.args[2], mock_send_ping.await_args.args[3]
    assert signal == "success"
    assert all(i["name"] != "Samsung Q77AA 75 TV" for i in json.loads(body)["items"])
    # The card still lists it, quietly; "Not counted: N" counts it (0.4.5).
    watch = next(w for w in manager.watches_payload() if w["id"] == "device_health")
    assert watch["state"] == "ok"
    assert watch["ignored"] == 0
    assert watch["not_counted"] == 1
    tv_item = next(i for i in watch["items"] if i["name"] == "Samsung Q77AA 75 TV")
    assert tv_item["quiet"] is True
    assert tv_item["hint"] == "tv"
    # The settings dialog shows the switch on.
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/settings/get"})
    health = (await client.receive_json())["result"]["device_health"]
    assert health["ignore_media"] is True
    other.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_explicit_off_is_respected(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Someone unticked it: the TV counts as offline again."""
    other = await _tv_offline(hass)
    entry = await setup_entry(
        hass, make_config_entry(options=entry_options(ignore_media_devices=False))
    )
    runner = entry.runtime_data.heartbeats.runners["device_health"]
    assert runner.evaluator is not None
    result = runner.evaluator.evaluate(dt_util.utcnow() + timedelta(hours=1))
    assert result.ok is False
    assert result.reason.startswith("Offline devices (1): Samsung Q77AA 75 TV")
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/settings/get"})
    assert (await client.receive_json())["result"]["device_health"][
        "ignore_media"
    ] is False
    other.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_options_flow_reads_the_same_default(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Configure › Device health shows it on by default and keeps an explicit off."""
    entry = await setup_entry(hass, make_config_entry())

    async def open_devices() -> Any:
        result = await hass.config_entries.options.async_init(entry.entry_id)
        return await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": "devices"}
        )

    result = await open_devices()
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["ignore_media_devices"].default() is True
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"ignore_orphaned": True, "ignore_media_devices": False}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options["ignore_media_devices"] is False
    result = await open_devices()
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["ignore_media_devices"].default() is False
