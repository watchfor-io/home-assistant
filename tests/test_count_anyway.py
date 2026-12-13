"""Device health: "Ignored" and "Not counted" apart, and "Count it anyway"."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.watches import DeviceHealthEvaluator

from .conftest import MockClient, entry_options, make_config_entry, setup_entry
from .test_v033 import _tv_offline


@pytest.fixture(autouse=True)
async def _unload_tv(hass: HomeAssistant) -> Any:
    """The TV's integration isn't installed here: mark it unloaded before teardown."""
    yield
    for other in hass.config_entries.async_entries("dlna_dmr"):
        other.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def _ws(client: Any, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


def _speaker(hass: HomeAssistant) -> str:
    """A device someone excluded by hand (any device will do)."""
    other = MockConfigEntry(domain="test")
    other.add_to_hass(hass)
    return (
        dr.async_get(hass)
        .async_get_or_create(
            config_entry_id=other.entry_id,
            identifiers={("test", "tam")},
            name="Philips TAM6805",
        )
        .id
    )


def _tv_id(hass: HomeAssistant) -> str:
    return next(
        d.id for d in dr.async_get(hass).devices if d.name == "Samsung Q77AA 75 TV"
    )


@pytest.mark.parametrize(
    ("hand", "tv"),
    [
        ({}, False),
        ({}, True),
        ({"exclude": True}, True),
        ({"exclude": True, "entity": True, "snooze": True, "battery": True}, True),
        ({"exclude": True, "snooze": True}, False),
    ],
)
async def test_chip_counts_equal_the_list(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
    hand: dict[str, bool],
    tv: bool,
) -> None:
    """ "Ignored: N" = rows left out by hand; "Not counted: N" = TVs the switch leaves out."""
    if tv:
        await _tv_offline(hass)
    speaker = _speaker(hass)
    options: dict[str, Any] = {}
    if hand.get("exclude"):
        options["exclude_devices"] = [speaker]
    if hand.get("entity"):
        options["exclude_entities"] = ["sensor.old_plug_power"]
    if hand.get("snooze"):
        options["snoozed_devices"] = {speaker: "until_online"}
    if hand.get("battery"):
        options["snoozed_batteries"] = {"sensor.door_battery": "until_replaced"}
    entry = await setup_entry(hass, make_config_entry(options=entry_options(**options)))
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["device_health"]
    assert runner.evaluator is not None
    runner.result = runner.evaluator.evaluate(dt_util.utcnow() + timedelta(hours=1))
    watch = next(w for w in manager.watches_payload() if w["id"] == "device_health")
    client = await hass_ws_client(hass)
    dh = (await _ws(client, {"type": "watchfor/settings/get"}))["result"][
        "device_health"
    ]
    rows_by_hand = (
        len(dh["excluded_devices"]) + len(dh["excluded_entities"]) + len(dh["snoozed"])
    )
    assert watch["ignored"] == rows_by_hand
    assert watch["not_counted"] == len(dh["not_counted"]) == (1 if tv else 0)
    if tv:
        assert dh["not_counted"] == [
            {"id": _tv_id(hass), "name": "Samsung Q77AA 75 TV", "kind": "tv"}
        ]


async def test_count_it_anyway(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A TV counted anyway is offline again; the way back is an Undo."""
    await _tv_offline(hass)
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    tv = _tv_id(hass)
    client = await hass_ws_client(hass)
    with patch.object(hass.config_entries, "async_schedule_reload"):
        response = await _ws(
            client,
            {"type": "watchfor/settings/set", "changes": {"count_media_device": tv}},
        )
        assert response["result"]["undo"] == {"uncount_media_device": tv}
        assert entry.options["media_counted_devices"] == [tv]
        # The switch stays on; this TV is counted: offline, a problem.
        counted = DeviceHealthEvaluator(hass, "device_health", "x", entry.options)
        result = counted.evaluate(dt_util.utcnow() + timedelta(hours=1))
        assert counted.media_left_out == []
        assert any(
            i.name == "Samsung Q77AA 75 TV" and not i.ok and not i.quiet
            for i in result.items
        )
        assert result.ok is False
        dh = (await _ws(client, {"type": "watchfor/settings/get"}))["result"][
            "device_health"
        ]
        assert dh["counted_media"] == [{"id": tv, "name": "Samsung Q77AA 75 TV"}]
        # Undo: not counted again.
        response = await _ws(
            client,
            {"type": "watchfor/settings/set", "changes": {"uncount_media_device": tv}},
        )
        assert response["result"]["undo"] == {"count_media_device": tv}
        assert "media_counted_devices" not in entry.options
        again = DeviceHealthEvaluator(hass, "device_health", "x", entry.options)
        assert again.evaluate(dt_util.utcnow() + timedelta(hours=1)).ok is True
        assert [n for _, n, _ in again.media_left_out] == ["Samsung Q77AA 75 TV"]
        # Unknown device.
        response = await _ws(
            client,
            {
                "type": "watchfor/settings/set",
                "changes": {"count_media_device": "nope"},
            },
        )
        assert response["error"]["code"] == "not_found"


async def test_include_again_has_an_undo(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Include again / end a snooze from the list: the Undo puts it back."""
    speaker = _speaker(hass)
    battery = (
        er.async_get(hass)
        .async_get_or_create("sensor", "test", "tam_battery", device_id=speaker)
        .entity_id
    )
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                exclude_devices=[speaker],
                exclude_entities=["sensor.old"],
                snoozed_devices={speaker: "until_online"},
                snoozed_batteries={battery: "until_replaced"},
            )
        ),
    )
    client = await hass_ws_client(hass)
    with patch.object(hass.config_entries, "async_schedule_reload"):
        for change, back in (
            ({"include_device": speaker}, {"exclude_device": speaker}),
            ({"include_entity": "sensor.old"}, {"exclude_entity": "sensor.old"}),
            ({"unsnooze_device": speaker}, {"snooze_device": speaker}),
            ({"unsnooze_battery": battery}, {"snooze_battery": battery}),
        ):
            response = await _ws(
                client, {"type": "watchfor/settings/set", "changes": change}
            )
            assert response["result"]["undo"] == back
            response = await _ws(
                client, {"type": "watchfor/settings/set", "changes": back}
            )
            assert response["success"] is True
    assert entry.options["exclude_devices"] == [speaker]
    assert entry.options["exclude_entities"] == ["sensor.old"]
    assert entry.options["snoozed_devices"] == {speaker: "until_online"}
    assert entry.options["snoozed_batteries"] == {battery: "until_replaced"}
