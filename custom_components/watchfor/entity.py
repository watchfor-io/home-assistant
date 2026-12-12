"""Base entities: organization, monitor and host devices."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, override

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Host, Monitor
from .const import DOMAIN, VERSION
from .coordinator import WatchForConfigEntry, WatchForCoordinator

MANUFACTURER = "WatchFor"

MONITOR_TYPE_NAMES: dict[str, str] = {
    "http": "Website (HTTP)",
    "ssl": "SSL certificate",
    "dns": "DNS",
    "tcp": "TCP port",
    "icmp": "Ping",
    "heartbeat": "Heartbeat",
    "browser": "Page speed",
    "playwright": "Browser check",
    "api": "API",
    "rdap": "Domain expiry",
}


def org_device_info(coordinator: WatchForCoordinator) -> DeviceInfo:
    """Device of the WatchFor organization."""
    runtime = coordinator.config_entry.runtime_data
    return DeviceInfo(
        identifiers={(DOMAIN, f"org_{runtime.organization_id}")},
        name=f"WatchFor {runtime.organization_name}",
        manufacturer=MANUFACTURER,
        model="Organization",
        entry_type=DeviceEntryType.SERVICE,
        sw_version=VERSION,
        configuration_url=coordinator.client.dashboard_url(),
    )


class WatchForEntity(CoordinatorEntity[WatchForCoordinator]):
    """Common base."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: WatchForCoordinator, key: str) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self.org_id = coordinator.config_entry.runtime_data.organization_id
        self._key = key


class OrgEntity(WatchForEntity):
    """An entity on the organization device."""

    def __init__(
        self, coordinator: WatchForCoordinator, description: EntityDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_unique_id = f"{self.org_id}_{description.key}"
        self._attr_device_info = org_device_info(coordinator)


class MonitorEntity(WatchForEntity):
    """An entity on a monitor's device."""

    def __init__(
        self,
        coordinator: WatchForCoordinator,
        monitor: Monitor,
        description: EntityDescription,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self.monitor_id = monitor.id
        self._attr_unique_id = f"{self.org_id}_monitor_{monitor.id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"monitor_{monitor.id}")},
            name=monitor.name,
            manufacturer=MANUFACTURER,
            model=MONITOR_TYPE_NAMES.get(
                monitor.type, monitor.type.upper() or "Monitor"
            ),
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=coordinator.client.dashboard_url(
                f"/monitors/{monitor.id}"
            ),
            via_device_id=coordinator.config_entry.runtime_data.org_device_id,
        )

    @property
    def monitor(self) -> Monitor | None:
        """The monitor's latest row."""
        data = self.coordinator.data
        return data.monitors.get(self.monitor_id) if data else None

    @property
    @override
    def available(self) -> bool:
        return super().available and self.monitor is not None


class HostEntity(WatchForEntity):
    """An entity on a host's device."""

    def __init__(
        self,
        coordinator: WatchForCoordinator,
        host: Host,
        description: EntityDescription,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self.host_id = host.id
        self._attr_unique_id = f"{self.org_id}_host_{host.id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"host_{host.id}")},
            name=host.name,
            manufacturer=MANUFACTURER,
            model="Server (WatchFor agent)",
            sw_version=host.agent_version,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=coordinator.client.dashboard_url(f"/hosts/{host.id}"),
            via_device_id=coordinator.config_entry.runtime_data.org_device_id,
        )

    @property
    def host(self) -> Host | None:
        """The host's latest row."""
        data = self.coordinator.data
        return data.hosts.get(self.host_id) if data else None

    @property
    @override
    def available(self) -> bool:
        return super().available and self.host is not None


@callback
def async_add_dynamic(
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    *,
    monitor_factory: Callable[[WatchForCoordinator, Monitor], Iterable[Entity]]
    | None = None,
    host_factory: Callable[[WatchForCoordinator, Host], Iterable[Entity]] | None = None,
    track: bool = False,
) -> None:
    """Add entities for monitors/hosts now and whenever new ones appear."""
    coordinator = entry.runtime_data.coordinator
    added_monitors: set[str] = set()
    added_hosts: set[str] = set()

    @callback
    def add_new() -> None:
        data = coordinator.data
        if data is None or coordinator.devices_held:
            return
        new: list[Entity] = []
        if monitor_factory is not None:
            own = coordinator.own_monitor_ids
            for monitor_id, monitor in data.monitors.items():
                if monitor_id in added_monitors or monitor_id in own:
                    continue
                added_monitors.add(monitor_id)
                if track:
                    coordinator.known_monitor_ids.add(monitor_id)
                new.extend(monitor_factory(coordinator, monitor))
            added_monitors.intersection_update(data.monitors)
        if host_factory is not None:
            for host_id, host in data.hosts.items():
                if host_id in added_hosts:
                    continue
                added_hosts.add(host_id)
                if track:
                    coordinator.known_host_ids.add(host_id)
                new.extend(host_factory(coordinator, host))
            added_hosts.intersection_update(data.hosts)
        if new:
            async_add_entities(new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


async def async_require_admin(entity: Entity) -> None:
    """Refuse a change requested by a non-admin Home Assistant user.

    Calls without a user (automations, scripts, the system) are allowed:
    only administrators can create those.
    """
    context = entity._context
    if context is None or context.user_id is None:
        return
    user = await entity.hass.auth.async_get_user(context.user_id)
    if user is None or not user.is_admin:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="admin_required"
        )


def as_attrs(**kwargs: Any) -> dict[str, Any]:
    """Drop None values from an attribute dict."""
    return {key: value for key, value in kwargs.items() if value is not None}
