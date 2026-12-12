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

from . import describe
from .api import Host, Monitor
from .const import DOMAIN, VERSION
from .coordinator import WatchForConfigEntry, WatchForCoordinator

MANUFACTURER = "WatchFor"

# Device "model" per monitor type, in the system language (Home Assistant
# has no translation key for a device model).
MONITOR_TYPE_NAMES: dict[str, dict[str, str]] = {
    "en": {
        "api": "API",
        "breach": "Data breach",
        "brotli": "Compression",
        "browser": "Page speed",
        "cdn": "CDN",
        "cms": "CMS version",
        "dns": "DNS",
        "email_policy": "Email policy (SPF, DMARC)",
        "email_roundtrip": "Email round trip",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Game server",
        "grpc": "gRPC",
        "heartbeat": "Heartbeat",
        "http": "Website (HTTP)",
        "icmp": "Ping",
        "imap": "Mail (IMAP)",
        "integrity": "Page integrity",
        "mcp": "MCP server",
        "mtr": "Network path",
        "ntp": "Time server (NTP)",
        "playwright": "Browser check",
        "pop3": "Mail (POP3)",
        "ports": "Open ports",
        "blacklist": "Blocklists",
        "rdap": "Domain expiry",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Sitemap",
        "smtp": "Mail server (SMTP)",
        "ssl": "SSL certificate",
        "tcp": "TCP port",
        "udp": "UDP port",
        "websocket": "WebSocket",
    },
    "lt": {
        "api": "API",
        "breach": "Duomenų nutekėjimai",
        "brotli": "Glaudinimas",
        "browser": "Puslapio greitis",
        "cdn": "CDN",
        "cms": "TVS versija",
        "dns": "DNS",
        "email_policy": "El. pašto politika (SPF, DMARC)",
        "email_roundtrip": "El. laiško kelionė",
        "favicon": "Svetainės piktograma",
        "ftp": "FTP",
        "game": "Žaidimų serveris",
        "grpc": "gRPC",
        "heartbeat": "Gyvybės signalas",
        "http": "Svetainė (HTTP)",
        "icmp": "Ping",
        "imap": "Paštas (IMAP)",
        "integrity": "Puslapio vientisumas",
        "mcp": "MCP serveris",
        "mtr": "Tinklo kelias",
        "ntp": "Laiko serveris (NTP)",
        "playwright": "Naršyklės patikra",
        "pop3": "Paštas (POP3)",
        "ports": "Atviri prievadai",
        "blacklist": "Juodieji sąrašai",
        "rdap": "Domeno galiojimas",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Svetainės žemėlapis",
        "smtp": "Pašto serveris (SMTP)",
        "ssl": "SSL sertifikatas",
        "tcp": "TCP prievadas",
        "udp": "UDP prievadas",
        "websocket": "WebSocket",
    },
}
_DEVICE_MODELS: dict[str, dict[str, str]] = {
    "en": {
        "organization": "Organization",
        "host": "Server (WatchFor agent)",
        "monitor": "Monitor",
    },
    "lt": {
        "organization": "Organizacija",
        "host": "Serveris (WatchFor agentas)",
        "monitor": "Monitorius",
    },
}


def device_model(lang: str, kind: str) -> str:
    """Model shown on the organization and host devices."""
    return _DEVICE_MODELS.get(lang, _DEVICE_MODELS["en"])[kind]


def monitor_model(lang: str, monitor_type: str) -> str:
    """Friendly, translated name of a monitor type ("Website (HTTP)")."""
    names = MONITOR_TYPE_NAMES.get(lang, MONITOR_TYPE_NAMES["en"])
    return (
        names.get(monitor_type)
        or MONITOR_TYPE_NAMES["en"].get(monitor_type)
        or device_model(lang, "monitor")
    )


def org_device_name(organization: str) -> str:
    """Name of the organization device ("WatchFor · Acme", or "WatchFor")."""
    return describe.with_brand(organization)


def org_device_info(coordinator: WatchForCoordinator) -> DeviceInfo:
    """Device of the WatchFor organization."""
    runtime = coordinator.config_entry.runtime_data
    return DeviceInfo(
        identifiers={(DOMAIN, f"org_{runtime.organization_id}")},
        name=org_device_name(runtime.organization_name),
        manufacturer=MANUFACTURER,
        model=device_model(describe.language(coordinator.hass), "organization"),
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
            model=monitor_model(describe.language(coordinator.hass), monitor.type),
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
            model=device_model(describe.language(coordinator.hass), "host"),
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
