"""0.5.2: unusual registry data (identifiers, unique ids) never stops WatchFor."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.heartbeats import HeartbeatManager
from custom_components.watchfor.sensors import snapshot, snapshot_from_registry

from .conftest import (
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)

# --- One mode (0.7): what these tests need, kept here (the helpers they used
# --- lived in the per-watch-monitor tests).

WATCH_ID = "abc123"


def watch(*ids: str, **over: Any) -> dict[str, Any]:
    return {
        "id": WATCH_ID,
        "name": "Smoke, gas or CO alarm",
        "target": {"entity_id": list(ids)},
        "condition": "state_is",
        "value": "on",
        "severity": "critical",
        **over,
    }


def reports(mock: AsyncMock) -> list[dict[str, Any]]:
    """The home's reports, in order (alive pings left out)."""
    return [json.loads(c.args[2]) for c in mock.await_args_list if c.args[2]]


def reported_keys(mock: AsyncMock) -> set[str]:
    """The check keys of the home's last report."""
    return {c["key"] for c in reports(mock)[-1]["checks"]}


async def tick(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: float
) -> None:
    """Move the clock a minute at a time (the watches' 60 s tick runs)."""
    for _ in range(int(minutes)):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)


def manager(entry: MockConfigEntry) -> HeartbeatManager:
    heartbeats: HeartbeatManager = entry.runtime_data.heartbeats
    return heartbeats


async def start(
    hass: HomeAssistant, *watches: dict[str, Any], **options: Any
) -> MockConfigEntry:
    return await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                presets={
                    "alive": False,
                    "backups": False,
                    "device_health": False,
                    "system_health": False,
                },
                watches=list(watches),
                **options,
            )
        ),
    )


def zha_leak(hass: HomeAssistant, ieee: str, name: str) -> str:
    """A ZHA leak sensor (unique id and device keyed by its IEEE address)."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", ieee)}, name=name
    )
    return (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "zha",
            f"{ieee}-1-1280",
            device_id=device.id,
            config_entry=zha,
            original_device_class="moisture",
            suggested_object_id=f"lumi_{ieee.replace(':', '')}_ias_zone",
        )
        .entity_id
    )


def odd_sensor(hass: HomeAssistant, ident: tuple, uid: object = "odd-1") -> str:
    other = MockConfigEntry(domain="legacy_thing")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={ident}, name="Odd"
    )
    return (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "legacy_thing",
            uid,  # type: ignore[arg-type]
            device_id=device.id,
            config_entry=other,
            original_device_class="moisture",
        )
        .entity_id
    )


async def test_snapshot_live_one_item_identifier(hass: HomeAssistant) -> None:
    eid = odd_sensor(hass, ("legacy_thing",))
    hass.states.async_set(eid, "off")
    snapshot(hass, eid)


async def test_snapshot_live_int_identifier(hass: HomeAssistant) -> None:
    eid = odd_sensor(hass, ("legacy_thing", 12345))
    hass.states.async_set(eid, "off")
    snapshot(hass, eid)


async def test_snapshot_int_unique_id(hass: HomeAssistant) -> None:
    eid = odd_sensor(hass, ("legacy_thing", "abc"), uid=4242)
    hass.states.async_set(eid, "off")
    snapshot(hass, eid)


async def test_deleted_int_unique_id(hass: HomeAssistant) -> None:
    eid = odd_sensor(hass, ("legacy_thing", "abc"), uid=4242)
    er.async_get(hass).async_remove(eid)
    snapshot_from_registry(hass, eid)


async def test_tick_watched_odd_device(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A watched sensor whose live device has a one-item identifier."""
    eid = odd_sensor(hass, ("legacy_thing",))
    hass.states.async_set(eid, "off")
    entry = await start(hass, watch(eid))
    assert entry.state is ConfigEntryState.LOADED
    await tick(hass, freezer, 5)
    assert reports(mock_send_ping), "no report sent at all"
    assert f"watch_{WATCH_ID}" in reported_keys(mock_send_ping)


async def test_gone_sensor_and_odd_neighbour(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A gone watched leak sensor + any unrelated binary_sensor with an odd device."""
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:77", name="Leak")
    hass.states.async_set(leak, "off")
    odd = odd_sensor(hass, ("legacy_thing",))
    hass.states.async_set(odd, "off")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    er.async_get(hass).async_remove(leak)
    hass.states.async_remove(leak)
    await hass.async_block_till_done()
    await tick(hass, freezer, 30)
    manager(entry).gone.offer_new_sensors()


async def test_odd_watch_never_blocks_others(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    odd = odd_sensor(hass, ("legacy_thing",))
    hass.states.async_set(odd, "off")
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:66", name="Leak")
    hass.states.async_set(leak, "off")
    await start(
        hass,
        dict(watch(odd), id="w1", name="W1"),
        dict(watch(leak), id="w2", name="W2"),
    )
    await tick(hass, freezer, 15)
    keys = reported_keys(mock_send_ping)
    assert {"watch_w1", "watch_w2"} <= keys, keys


async def test_baseline_two_watches(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    other = zha_leak(hass, "00:15:8d:00:01:23:45:55", name="Other")
    hass.states.async_set(other, "off")
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:66", name="Leak")
    hass.states.async_set(leak, "off")
    await start(
        hass,
        dict(watch(other), id="w1", name="W1"),
        dict(watch(leak), id="w2", name="W2"),
    )
    await tick(hass, freezer, 15)
