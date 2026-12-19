"""0.7.1 QA (P3-9): a monitor or host renamed in WatchFor renames its device.

At the next poll, no reload. A name the person gave the device in Home
Assistant is theirs: never overwritten. Entity names follow the device's;
unique ids and entity ids never change.
"""

from __future__ import annotations

from dataclasses import replace
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import DOMAIN, FULL_REFRESH_INTERVAL

from .conftest import MockClient, make_hosts, make_monitors
from .test_coordinator import poll, quiet_entry

__all__ = ["quiet_entry"]

# The monitors and hosts are read in full this often (the names with them).
FULL = FULL_REFRESH_INTERVAL.total_seconds() + 1


def _device(
    registry: dr.DeviceRegistry, entry: MockConfigEntry, identifier: str
) -> dr.DeviceEntry:
    device = registry.async_get_device_by_identifier(
        (DOMAIN, identifier), entry.entry_id
    )
    assert device is not None
    return device


def _ids(registry: er.EntityRegistry, device: dr.DeviceEntry) -> set[tuple[str, str]]:
    return {
        (e.entity_id, e.unique_id)
        for e in er.async_entries_for_device(registry, device.id)
    }


async def test_a_rename_in_watchfor_renames_the_device(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """At the next full read, without a reload; the entities keep their ids."""
    monitor = _device(device_registry, quiet_entry, "monitor_mon_web")
    host = _device(device_registry, quiet_entry, "host_host_1")
    entities = _ids(entity_registry, monitor) | _ids(entity_registry, host)
    assert entities
    state_before = {entity_id: hass.states.get(entity_id) for entity_id, _ in entities}
    old_name = monitor.name
    assert old_name
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [
        replace(m, name="Shop front page") if m.id == "mon_web" else m
        for m in make_monitors()
    ]
    mock_client.list_hosts.return_value = [
        replace(h, name="nas-2") if h.id == "host_1" else h for h in make_hosts()
    ]
    await poll(hass, freezer, FULL)
    assert _device(device_registry, quiet_entry, "monitor_mon_web").name == (
        "Shop front page"
    )
    assert _device(device_registry, quiet_entry, "host_host_1").name == "nas-2"
    # Same entities (ids and unique ids), their names now the new one's.
    assert _ids(entity_registry, monitor) | _ids(entity_registry, host) == entities
    for entity_id, before in state_before.items():
        state = hass.states.get(entity_id)
        assert state is not None
        if before is not None and old_name in str(
            before.attributes.get("friendly_name")
        ):
            assert old_name not in str(state.attributes.get("friendly_name"))


async def test_a_name_given_in_home_assistant_stays(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    device_registry: dr.DeviceRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The person's own name is theirs; the unchanged ones aren't written."""
    monitor = _device(device_registry, quiet_entry, "monitor_mon_web")
    device_registry.async_update_device(monitor.id, name_by_user="Our site")
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [
        replace(m, name="Shop front page") if m.id == "mon_web" else m
        for m in make_monitors()
    ]
    with patch.object(
        device_registry,
        "async_update_device",
        wraps=device_registry.async_update_device,
    ) as update:
        await poll(hass, freezer, FULL)
        # Nothing else changed either: no registry write at all.
        update.assert_not_called()
    device = _device(device_registry, quiet_entry, "monitor_mon_web")
    assert (device.name_by_user, device.name) == ("Our site", monitor.name)
