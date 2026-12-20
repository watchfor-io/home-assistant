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
from .quiet import QuietReloadEntity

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
    "de": {
        "api": "API",
        "breach": "Datenlecks",
        "brotli": "Komprimierung",
        "browser": "Seitengeschwindigkeit",
        "cdn": "CDN",
        "cms": "CMS-Version",
        "dns": "DNS",
        "email_policy": "E-Mail-Richtlinien (SPF, DMARC)",
        "email_roundtrip": "E-Mail-Zustelltest",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Spieleserver",
        "grpc": "gRPC",
        "heartbeat": "Heartbeat",
        "http": "Website (HTTP)",
        "icmp": "Ping",
        "imap": "E-Mail (IMAP)",
        "integrity": "Seitenintegrität",
        "mcp": "MCP-Server",
        "mtr": "Netzwerkpfad",
        "ntp": "Zeitserver (NTP)",
        "playwright": "Browserprüfung",
        "pop3": "E-Mail (POP3)",
        "ports": "Offene Ports",
        "blacklist": "Sperrlisten",
        "rdap": "Domainablauf",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Sitemap",
        "smtp": "Mailserver (SMTP)",
        "ssl": "SSL-Zertifikat",
        "tcp": "TCP-Port",
        "udp": "UDP-Port",
        "websocket": "WebSocket",
    },
    "nl": {
        "api": "API",
        "breach": "Datalekken",
        "brotli": "Compressie",
        "browser": "Paginasnelheid",
        "cdn": "CDN",
        "cms": "CMS-versie",
        "dns": "DNS",
        "email_policy": "E-mailbeleid (SPF, DMARC)",
        "email_roundtrip": "E-mail heen en terug",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Gameserver",
        "grpc": "gRPC",
        "heartbeat": "Heartbeat",
        "http": "Website (HTTP)",
        "icmp": "Ping",
        "imap": "Mail (IMAP)",
        "integrity": "Pagina-integriteit",
        "mcp": "MCP-server",
        "mtr": "Netwerkpad",
        "ntp": "Tijdserver (NTP)",
        "playwright": "Browsercontrole",
        "pop3": "Mail (POP3)",
        "ports": "Open poorten",
        "blacklist": "Blokkeerlijsten",
        "rdap": "Vervaldatum domein",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Sitemap",
        "smtp": "Mailserver (SMTP)",
        "ssl": "SSL-certificaat",
        "tcp": "TCP-poort",
        "udp": "UDP-poort",
        "websocket": "WebSocket",
    },
    "fr": {
        "api": "API",
        "breach": "Fuites de données",
        "brotli": "Compression",
        "browser": "Vitesse de la page",
        "cdn": "CDN",
        "cms": "Version du CMS",
        "dns": "DNS",
        "email_policy": "Politique e-mail (SPF, DMARC)",
        "email_roundtrip": "Aller-retour d'e-mail",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Serveur de jeu",
        "grpc": "gRPC",
        "heartbeat": "Signal de vie (heartbeat)",
        "http": "Site web (HTTP)",
        "icmp": "Ping",
        "imap": "E-mail (IMAP)",
        "integrity": "Intégrité de la page",
        "mcp": "Serveur MCP",
        "mtr": "Chemin réseau",
        "ntp": "Serveur de temps (NTP)",
        "playwright": "Test navigateur",
        "pop3": "E-mail (POP3)",
        "ports": "Ports ouverts",
        "blacklist": "Listes de blocage",
        "rdap": "Expiration du domaine",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Sitemap",
        "smtp": "Serveur de messagerie (SMTP)",
        "ssl": "Certificat SSL",
        "tcp": "Port TCP",
        "udp": "Port UDP",
        "websocket": "WebSocket",
    },
    "pl": {
        "api": "API",
        "breach": "Wycieki danych",
        "brotli": "Kompresja",
        "browser": "Szybkość strony",
        "cdn": "CDN",
        "cms": "Wersja CMS",
        "dns": "DNS",
        "email_policy": "Polityka e-mail (SPF, DMARC)",
        "email_roundtrip": "Obieg e-maila",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Serwer gry",
        "grpc": "gRPC",
        "heartbeat": "Heartbeat",
        "http": "Strona WWW (HTTP)",
        "icmp": "Ping",
        "imap": "Poczta (IMAP)",
        "integrity": "Integralność strony",
        "mcp": "Serwer MCP",
        "mtr": "Trasa sieciowa",
        "ntp": "Serwer czasu (NTP)",
        "playwright": "Test w przeglądarce",
        "pop3": "Poczta (POP3)",
        "ports": "Otwarte porty",
        "blacklist": "Czarne listy",
        "rdap": "Wygaśnięcie domeny",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Mapa witryny",
        "smtp": "Serwer poczty (SMTP)",
        "ssl": "Certyfikat SSL",
        "tcp": "Port TCP",
        "udp": "Port UDP",
        "websocket": "WebSocket",
    },
    "es": {
        "api": "API",
        "breach": "Filtraciones de datos",
        "brotli": "Compresión",
        "browser": "Velocidad de página",
        "cdn": "CDN",
        "cms": "Versión del CMS",
        "dns": "DNS",
        "email_policy": "Política de correo (SPF, DMARC)",
        "email_roundtrip": "Entrega de correo (ida y vuelta)",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Servidor de juegos",
        "grpc": "gRPC",
        "heartbeat": "Latido (heartbeat)",
        "http": "Sitio web (HTTP)",
        "icmp": "Ping",
        "imap": "Correo (IMAP)",
        "integrity": "Integridad de la página",
        "mcp": "Servidor MCP",
        "mtr": "Ruta de red",
        "ntp": "Servidor de hora (NTP)",
        "playwright": "Prueba en navegador",
        "pop3": "Correo (POP3)",
        "ports": "Puertos abiertos",
        "blacklist": "Listas de bloqueo",
        "rdap": "Caducidad del dominio",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Mapa del sitio",
        "smtp": "Servidor de correo (SMTP)",
        "ssl": "Certificado SSL",
        "tcp": "Puerto TCP",
        "udp": "Puerto UDP",
        "websocket": "WebSocket",
    },
    "pt": {
        "api": "API",
        "breach": "Fugas de dados",
        "brotli": "Compressão",
        "browser": "Velocidade da página",
        "cdn": "CDN",
        "cms": "Versão do CMS",
        "dns": "DNS",
        "email_policy": "Política de e-mail (SPF, DMARC)",
        "email_roundtrip": "Ida e volta de e-mail",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Servidor de jogos",
        "grpc": "gRPC",
        "heartbeat": "Sinal de vida (heartbeat)",
        "http": "Site (HTTP)",
        "icmp": "Ping",
        "imap": "E-mail (IMAP)",
        "integrity": "Integridade da página",
        "mcp": "Servidor MCP",
        "mtr": "Caminho de rede",
        "ntp": "Servidor de tempo (NTP)",
        "playwright": "Verificação no navegador",
        "pop3": "E-mail (POP3)",
        "ports": "Portas abertas",
        "blacklist": "Listas de bloqueio",
        "rdap": "Expiração do domínio",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Mapa do site",
        "smtp": "Servidor de e-mail (SMTP)",
        "ssl": "Certificado SSL",
        "tcp": "Porta TCP",
        "udp": "Porta UDP",
        "websocket": "WebSocket",
    },
    "pt-BR": {
        "api": "API",
        "breach": "Vazamento de dados",
        "brotli": "Compressão",
        "browser": "Velocidade da página",
        "cdn": "CDN",
        "cms": "Versão do CMS",
        "dns": "DNS",
        "email_policy": "Política de e-mail (SPF, DMARC)",
        "email_roundtrip": "Ida e volta de e-mail",
        "favicon": "Favicon",
        "ftp": "FTP",
        "game": "Servidor de jogo",
        "grpc": "gRPC",
        "heartbeat": "Heartbeat",
        "http": "Site (HTTP)",
        "icmp": "Ping",
        "imap": "E-mail (IMAP)",
        "integrity": "Integridade da página",
        "mcp": "Servidor MCP",
        "mtr": "Rota de rede",
        "ntp": "Servidor de horário (NTP)",
        "playwright": "Teste no navegador",
        "pop3": "E-mail (POP3)",
        "ports": "Portas abertas",
        "blacklist": "Listas de bloqueio",
        "rdap": "Expiração do domínio",
        "safe_browsing": "Safe Browsing",
        "seo": "SEO",
        "sftp": "SFTP",
        "sitemap": "Sitemap",
        "smtp": "Servidor de e-mail (SMTP)",
        "ssl": "Certificado SSL",
        "tcp": "Porta TCP",
        "udp": "Porta UDP",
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
    "de": {
        "organization": "Organisation",
        "host": "Server (WatchFor-Agent)",
        "monitor": "Monitor",
    },
    "nl": {
        "organization": "Organisatie",
        "host": "Server (WatchFor-agent)",
        "monitor": "Monitor",
    },
    "fr": {
        "organization": "Organisation",
        "host": "Serveur (agent WatchFor)",
        "monitor": "Moniteur",
    },
    "pl": {
        "organization": "Organizacja",
        "host": "Serwer (agent WatchFor)",
        "monitor": "Monitor",
    },
    "es": {
        "organization": "Organización",
        "host": "Servidor (agente de WatchFor)",
        "monitor": "Monitor",
    },
    "pt": {
        "organization": "Organização",
        "host": "Servidor (agente WatchFor)",
        "monitor": "Monitor",
    },
    "pt-BR": {
        "organization": "Organização",
        "host": "Servidor (agente do WatchFor)",
        "monitor": "Monitor",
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


class WatchForEntity(QuietReloadEntity, CoordinatorEntity[WatchForCoordinator]):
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
    # Private on purpose (HACS review, 0.7.3): our own entity, whose context
    # Home Assistant sets just before calling it; there is no public way.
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
