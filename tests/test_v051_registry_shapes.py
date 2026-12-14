"""0.5.2: unusual registry data (identifiers, unique ids) never stops WatchFor."""

from __future__ import annotations

from collections import Counter

from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.sensors import snapshot, snapshot_from_registry

from .conftest import MockClient
from .test_v050_gone import manager, payload, pings, start, tick, watch
from .test_v050_sensors import zha_leak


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
    print("PINGS", pings(mock_send_ping))
    assert pings(mock_send_ping), "no ping sent at all"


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
    print("PINGS", pings(mock_send_ping)[-3:])
    print("PAYLOAD", payload(entry).get("gone"))
    manager(entry).gone.offer_new_sensors()


async def test_odd_watch_blocks_others(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    odd = odd_sensor(hass, ("legacy_thing",))
    hass.states.async_set(odd, "off")
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:66", name="Leak")
    hass.states.async_set(leak, "off")
    entry = await start(
        hass,
        dict(watch(odd), id="w1", name="W1"),
        dict(watch(leak), id="w2", name="W2"),
    )
    first = len(mock_send_ping.await_args_list)
    await tick(hass, freezer, 15)
    print("BY RUNNER", {k: r.ping_url for k, r in manager(entry).runners.items()})
    print("BEFORE TICKS", first, "AFTER", len(mock_send_ping.await_args_list))
    urls = {c.args[1] for c in mock_send_ping.await_args_list}
    print("RUNNERS", list(manager(entry).runners), "PINGED URLS", urls)
    assert len(urls) >= 2, urls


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

    print("BASELINE", Counter(c.args[1] for c in mock_send_ping.await_args_list))
