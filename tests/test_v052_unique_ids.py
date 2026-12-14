"""0.5.2: entities with non-string unique ids never stop WatchFor."""

from __future__ import annotations

from collections import Counter
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.sensors import (
    candidates,
    snapshot,
    why_cant_report,
)
from custom_components.watchfor.watches import is_sensitive

from .conftest import MockClient
from .test_v050_gone import pings, start, tick, watch
from .test_v050_sensors import zha_leak


def odd(hass: HomeAssistant, domain: str, uid: object, ident: tuple) -> str:
    other = MockConfigEntry(domain="legacy_thing")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={ident}, name="Odd"
    )
    return (
        er.async_get(hass)
        .async_get_or_create(
            domain,
            "legacy_thing",
            uid,  # type: ignore[arg-type]
            device_id=device.id,
            config_entry=other,
            original_device_class="moisture" if domain == "binary_sensor" else None,
        )
        .entity_id
    )


async def test_is_sensitive_int_uid_sensor(hass: HomeAssistant) -> None:
    eid = odd(hass, "sensor", 4242, ("legacy_thing", "abc"))
    hass.states.async_set(eid, "21")
    assert is_sensitive(hass, eid) is False


async def test_watched_int_uid_sensor_still_pings(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    eid = odd(hass, "sensor", 4242, ("legacy_thing", "abc"))
    hass.states.async_set(eid, "21")
    entry = await start(hass, watch(eid, condition="state_is", value="99"))
    assert entry.state is ConfigEntryState.LOADED
    before = len(pings(mock_send_ping))
    await tick(hass, freezer, 15)
    assert len(pings(mock_send_ping)) > before


async def test_normal_zha_snapshot_and_candidates_unchanged(
    hass: HomeAssistant,
) -> None:
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:77", name="Leak")
    hass.states.async_set(leak, "off")
    snap = snapshot(hass, leak)
    assert snap is not None
    assert snap["hardware"] == ["ieee:00158d0001234577"]
    assert snap["device_name"]
    # A twin with the same IEEE in its device identifiers is found by hardware.
    twin = zha_leak(hass, "00:15:8d:00:01:23:45:77", name="Leak 2")
    hass.states.async_set(twin, "off")
    found = candidates(hass, snap, leak)
    assert any(c.entity_id == twin for c in found), found


async def test_mac_connection_still_read(hass: HomeAssistant) -> None:
    other = MockConfigEntry(domain="shelly")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "AA:BB:CC:DD:EE:FF")},
        name="Plug",
    )
    eid = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "shelly",
            "plug-1",
            device_id=device.id,
            config_entry=other,
            original_device_class="moisture",
        )
        .entity_id
    )
    hass.states.async_set(eid, "off")
    snap = snapshot(hass, eid)
    assert snap is not None
    assert snap["hardware"] == ["mac:aabbccddeeff"], snap


async def test_why_cant_report_no_via(hass: HomeAssistant) -> None:
    eid = odd(hass, "binary_sensor", "x", ("legacy_thing",))
    # Its integration isn't loaded: a plain answer, never a crash.
    assert why_cant_report(hass, eid) == ("legacy_thing", False)


async def test_int_uid_sensor_never_blocks_other_watch(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    eid = odd(hass, "sensor", 4242, ("legacy_thing", "abc"))
    hass.states.async_set(eid, "21")
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:66", name="Leak")
    hass.states.async_set(leak, "off")
    await start(
        hass,
        dict(watch(eid, value="99"), id="w1", name="W1"),
        dict(watch(leak), id="w2", name="W2"),
    )
    await tick(hass, freezer, 15)
    end_count = Counter(c.args[1] for c in mock_send_ping.await_args_list)
    assert len(end_count) >= 2, end_count


async def test_int_uid_sensor_unwatched_area_neighbour(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Not watched itself: only present in HA next to a watched leak."""
    eid = odd(hass, "sensor", 4242, ("legacy_thing", "abc"))
    hass.states.async_set(eid, "21")
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:66", name="Leak")
    hass.states.async_set(leak, "off")
    await start(hass, watch(leak))
    before = len(pings(mock_send_ping))
    await tick(hass, freezer, 10)
    assert len(pings(mock_send_ping)) > before


async def test_int_uid_sensor_in_watched_area(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Never picked: an int-uid sensor that only sits in a watched area."""
    area = ar.async_get(hass).async_create("Kitchen")
    eid = odd(hass, "sensor", 4242, ("legacy_thing", "abc"))
    dr.async_get(hass).async_update_device(
        er.async_get(hass).async_get(eid).device_id, area_id=area.id
    )
    hass.states.async_set(eid, "21")
    leak = zha_leak(hass, "00:15:8d:00:01:23:45:66", name="Leak")
    dr.async_get(hass).async_update_device(
        er.async_get(hass).async_get(leak).device_id, area_id=area.id
    )
    hass.states.async_set(leak, "off")
    entry = await start(
        hass,
        dict(
            watch(leak),
            target={"area_id": [area.id]},
            condition="unavailable_for",
            value="",
            duration=600,
        ),
    )
    assert entry.state is ConfigEntryState.LOADED
    before = len(mock_send_ping.await_args_list)
    await tick(hass, freezer, 20)
    assert len(mock_send_ping.await_args_list) > before
