"""Shared fixtures: a fake WatchFor organization behind a mocked client."""

from __future__ import annotations

from collections.abc import AsyncGenerator, Generator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import itertools
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.api import (
    ExpiryInfo,
    Home,
    HomeAlerting,
    HomePingAnswer,
    Host,
    Incident,
    KeyIdentity,
    MaintenanceWindow,
    Monitor,
    MonitorMetrics,
    Plan,
    Summary,
    WatchForClient,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import (
    AUTH_API_KEY,
    CONF_AUTH_TYPE,
    CONF_EXTRA_TAGS,
    CONF_HOME,
    CONF_MONITOR_SCOPE,
    CONF_MONITOR_TAGS,
    CONF_ORGANIZATION_ID,
    CONF_ORGANIZATION_NAME,
    CONF_PRESETS,
    CONF_SERVER,
    CONF_SHOW_HOSTS,
    CONF_SHOW_MONITORS,
    CONF_WATCHES,
    DOMAIN,
)
from custom_components.watchfor.heartbeats import RESTART_WINDOW_CLEANUP_DELAY
from custom_components.watchfor.home import install_facts

# QA 0.7.1: every watchfor/* answer is held to the card's websocket contract.
from .ws_contract_plugin import (  # noqa: F401
    pytest_sessionfinish,
    pytest_testnodedown,
    ws_contract_checked,
)

ORG_ID = "org_acme"
ORG_NAME = "Acme Home"
API_KEY = "wf_live_supersecretkey_0123456789"
SERVER = "https://watchfor.io"
PING_BASE = "https://watchfor.io/p/"
NOW = datetime(2026, 12, 11, 12, 0, 0, tzinfo=UTC)

WATCH_ID = "abc123"
WATCH_KEY = f"watch_{WATCH_ID}"
CUSTOM_WATCH: dict[str, Any] = {
    "id": WATCH_ID,
    "name": "Freezer",
    "target": {"entity_id": ["sensor.freezer_temperature"]},
    "condition": "above",
    "value": "-12",
    "for_minutes": 20,
    "severity": "critical",
}

FREEZER_ENTITY = "sensor.freezer_temperature"

# The home this install reports to (one mode, 0.7.0).
HOME_ID = "3c2b1a09-8f7e-4d6c-b5a4-938271605f4e"
HOME_MONITOR = "hb_home"
HOME_URL = "https://ingest.watchfor.io/p/home-token-0123456789"
HOME_DASHBOARD = f"{SERVER}/dashboard/organization/homes/{HOME_ID}"


def home_data(**home: Any) -> dict[str, Any]:
    """What a registered entry keeps about its home (active)."""
    return {
        "id": HOME_ID,
        "monitor_id": HOME_MONITOR,
        "ping_url": HOME_URL,
        "state": "active",
        "alive_seconds": 60,
        "silence_seconds": 300,
        "dashboard_url": HOME_DASHBOARD,
        # The versions it last told WatchFor: these (0.6.4).
        "sent_facts": install_facts(),
        **home,
    }


def make_home(**fields: Any) -> Home:
    """A Home as POST /homes (or GET /homes/{id}) answers."""
    return Home(
        id=fields.pop("id", HOME_ID),
        monitor_id=fields.pop("monitor_id", HOME_MONITOR),
        state=fields.pop("state", "active"),
        alive_seconds=fields.pop("alive_seconds", 60),
        silence_seconds=fields.pop("silence_seconds", 300),
        dashboard_url=fields.pop("dashboard_url", HOME_DASHBOARD),
        ping_url=fields.pop("ping_url", HOME_URL),
        created_at=fields.pop("created_at", None),
        created=fields.pop("created", False),
        # None: an older server's answer (no list); a test passes what it needs.
        features=(
            tuple(features)
            if (features := fields.pop("features", None)) is not None
            else None
        ),
        legacy_removed=fields.pop("legacy_removed", 0),
        legacy_paused=fields.pop("legacy_paused", 0),
        **fields,
    )


def iso(value: datetime) -> str:
    """Return an API timestamp."""
    return value.isoformat().replace("+00:00", "Z")


def monitor_payloads() -> list[dict[str, Any]]:
    """Raw monitor rows of the fake organization."""
    return [
        {
            "id": "mon_web",
            "name": "Website",
            "type": "http",
            "target": "https://example.com",
            "status": "up",
            "active": True,
            "tags": ["home-assistant"],
            "interval_seconds": 60,
        },
        {
            "id": "mon_api",
            "name": "API",
            "type": "http",
            "target": "https://api.example.com/health",
            "status": "down",
            "status_reason": "http_500",
            "tags": ["prod"],
            "current_incident": {
                "id": 101,
                "severity": "critical",
                "status": "firing",
                "started_at": iso(NOW - timedelta(hours=3)),
                "message": "HTTP 500",
            },
        },
        {
            "id": "mon_ssl",
            "name": "Certificate",
            "type": "ssl",
            "target": "example.com",
            "status": "up",
            "tags": ["home-assistant"],
        },
        {
            "id": "mon_hb",
            "name": "Nightly job",
            "type": "heartbeat",
            "target": "heartbeat",
            "status": "paused",
            "active": False,
            "ping_url": "https://watchfor.io/p/nightly-secret",
        },
        {
            "id": "mon_new",
            "name": "New DNS",
            "type": "dns",
            "target": "example.org",
            "status": "unknown",
            "status_reason": "no_data",
        },
    ]


def make_monitors() -> list[Monitor]:
    """Monitors of the fake organization."""
    return [Monitor.from_api(row) for row in monitor_payloads()]


def summary_payload(**overrides: Any) -> dict[str, Any]:
    """Raw summary of the fake organization."""
    payload: dict[str, Any] = {
        "monitors": {
            "total": 5,
            "up": 2,
            "degraded": 0,
            "down": 1,
            "paused": 1,
            "unknown": 1,
        },
        "fleet": {"health_score": 80},
        "incidents": {
            "firing": 1,
            "firing_critical": 1,
            "firing_warning": 0,
            "acknowledged": 0,
            "started_24h": 1,
        },
        "open_maintenance_windows": 0,
        "hosts": {"total": 2, "online": 1, "stale": 0, "offline": 1},
        "expiring": {
            "soonest": [
                {
                    "monitor_id": "mon_ssl",
                    "name": "Certificate",
                    "kind": "certificate",
                    "days_left": 20,
                    "expires_at": iso(NOW + timedelta(days=20)),
                }
            ]
        },
    }
    for key, value in overrides.items():
        payload[key] = value
    return payload


def make_summary(**overrides: Any) -> Summary:
    """Summary of the fake organization."""
    return Summary.from_api(summary_payload(**overrides))


def make_hosts() -> list[Host]:
    """Hosts of the fake organization."""
    return [
        Host.from_api(
            {
                "id": "host_1",
                "name": "server-1",
                "status": "online",
                "last_seen_at": iso(NOW - timedelta(minutes=1)),
                "metrics": {"cpu_pct": 12.5, "memory_pct": 40, "disk_pct": 71.2},
                "os": "linux",
                "agent_version": "0.8.0",
                "tags": [],
            }
        ),
        Host.from_api(
            {"id": "host_2", "name": "backup-box", "status": "offline", "tags": []}
        ),
    ]


def incident_payload(
    incident_id: int = 101,
    status: str = "firing",
    monitor_id: str = "mon_api",
    monitor_name: str = "API",
) -> dict[str, Any]:
    """Raw incident row."""
    return {
        "id": incident_id,
        "status": status,
        "severity": "critical",
        "message": "HTTP 500",
        "monitor": {"id": monitor_id, "name": monitor_name},
        "rule": {"name": "Status code"},
        "started_at": iso(NOW - timedelta(hours=3)),
        "root_cause": {"detected": "HTTP 500 from origin"},
        "trigger": {"response": {"body": "  Internal Server Error  "}},
    }


def make_incident(**kwargs: Any) -> Incident:
    """One incident."""
    return Incident.from_api(incident_payload(**kwargs))


def make_windows() -> list[MaintenanceWindow]:
    """Maintenance windows of the fake organization."""
    return [
        MaintenanceWindow.from_api(
            {
                "id": "mw_1",
                "name": "Router firmware",
                "state": "upcoming",
                "starts_at": iso(NOW + timedelta(days=2)),
                "duration_minutes": 60,
                "recurrence": "once",
                "monitor_ids": ["mon_web"],
                "description": "Updating the router",
            }
        ),
        MaintenanceWindow.from_api(
            {
                "id": "mw_2",
                "name": "Weekly reboot",
                "state": "active",
                "starts_at": iso(NOW - timedelta(days=7, minutes=10)),
                "duration_minutes": 30,
                "recurrence": "weekly",
            }
        ),
    ]


def make_metrics() -> dict[str, MonitorMetrics]:
    """Prometheus numbers of the fake organization."""
    return {
        "mon_web": MonitorMetrics(
            last_check_at=NOW - timedelta(seconds=30),
            last_check_success=True,
            last_check_duration_ms=123,
            avg_duration_24h_ms=150,
            uptime_24h=100.0,
            uptime_7d=99.9,
            uptime_30d=99.95,
        ),
        "mon_ssl": MonitorMetrics(ssl_expires_at=NOW + timedelta(days=30, hours=1)),
        "mon_hb": MonitorMetrics(heartbeat_last_ping_at=NOW - timedelta(hours=2)),
        "mon_other": MonitorMetrics(uptime_30d=50.0),
    }


def make_plan(**limits: Any) -> Plan:
    """The organization's plan."""
    raw_limits: dict[str, Any] = {
        "max_monitors": 50,
        "max_maintenance_windows": 10,
        "max_hosts": 10,
        "api_requests_per_minute": 60,
        "allow_prometheus_metrics": True,
    }
    raw_limits.update(limits)
    return Plan.from_api(
        {
            "name": "Pro",
            "limits": raw_limits,
            "usage": {"monitors": 5, "maintenance_windows": 1, "hosts": 2},
        }
    )


def make_identity(scope: str = "write", org_id: str = ORG_ID) -> KeyIdentity:
    """Result of GET /me."""
    return KeyIdentity.from_api(
        {
            "organization": {"id": org_id, "name": ORG_NAME, "slug": "acme"},
            "scope": scope,
        }
    )


@dataclass
class MockClient:
    """AsyncMocks standing in for every network method of WatchForClient."""

    mocks: dict[str, AsyncMock] = field(default_factory=dict)

    def __getattr__(self, name: str) -> AsyncMock:
        try:
            return self.__dict__["mocks"][name]
        except KeyError as err:
            raise AttributeError(name) from err


_COUNTER = itertools.count(1)


def _new_monitor(body: dict[str, Any]) -> Monitor:
    number = next(_COUNTER)
    return Monitor.from_api(
        {
            "id": f"new_{number}",
            "name": body.get("name", "New"),
            "type": body.get("type", "http"),
            "target": body.get("target", ""),
            "status": "unknown",
            "ping_url": f"{PING_BASE}new-secret-{number}"
            if body.get("type") == "heartbeat"
            else None,
        }
    )


def build_client_mocks() -> dict[str, AsyncMock]:
    """Default return values for the fake organization."""

    async def create_monitor(body: dict[str, Any]) -> Monitor:
        return _new_monitor(dict(body))

    async def update_monitor(monitor_id: str, body: dict[str, Any]) -> Monitor:
        return Monitor.from_api(
            {"id": monitor_id, "type": "heartbeat", "name": body.get("name")}
        )

    async def get_monitor(monitor_id: str) -> Monitor:
        return Monitor.from_api(
            {
                "id": monitor_id,
                "name": "Fetched",
                "type": "heartbeat",
                "ping_url": f"{PING_BASE}fetched-{monitor_id}",
            }
        )

    async def create_window(name: str, **kwargs: Any) -> MaintenanceWindow:
        return MaintenanceWindow.from_api(
            {
                "id": "mw_new",
                "name": name,
                "state": "active",
                "starts_at": iso(NOW),
                "duration_minutes": kwargs.get("duration_minutes", 30),
            }
        )

    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        monitors = make_monitors()
        if tag := kwargs.get("tag"):
            monitors = [m for m in monitors if tag in m.tags]
        if status := kwargs.get("status"):
            monitors = [m for m in monitors if m.status == status]
        return monitors

    async def get_monitor_expiry(monitor_id: str) -> ExpiryInfo:
        days = {"mon_web": 45, "mon_api": 12}
        return ExpiryInfo(
            cert_days_left=days.get(monitor_id), checked_at=NOW - timedelta(hours=1)
        )

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        if kwargs.get("status") in (None, "firing"):
            return [make_incident()]
        return []

    return {
        "get_me": AsyncMock(return_value=make_identity()),
        "list_organizations": AsyncMock(return_value=[]),
        "get_plan": AsyncMock(return_value=make_plan()),
        "get_summary": AsyncMock(return_value=make_summary()),
        "list_locations": AsyncMock(return_value={"data": []}),
        "list_monitors": AsyncMock(side_effect=list_monitors),
        "get_monitor": AsyncMock(side_effect=get_monitor),
        "get_monitor_expiry": AsyncMock(side_effect=get_monitor_expiry),
        "create_monitor": AsyncMock(side_effect=create_monitor),
        "update_monitor": AsyncMock(side_effect=update_monitor),
        "delete_monitor": AsyncMock(return_value=None),
        "pause_monitor": AsyncMock(
            return_value=Monitor.from_api({"id": "x", "status": "paused"})
        ),
        "resume_monitor": AsyncMock(
            return_value=Monitor.from_api({"id": "x", "status": "up"})
        ),
        "check_now": AsyncMock(return_value="Check dispatched"),
        "get_monitor_uptime": AsyncMock(return_value={}),
        "get_monitor_detail": AsyncMock(return_value={}),
        "get_monitor_checks": AsyncMock(return_value={}),
        "get_latest_browser_run": AsyncMock(return_value=None),
        "download": AsyncMock(return_value=(b"", "image/png")),
        "get_monitor_metrics": AsyncMock(return_value=make_metrics()),
        "list_hosts": AsyncMock(return_value=make_hosts()),
        "list_incidents": AsyncMock(side_effect=list_incidents),
        "get_incident": AsyncMock(return_value=make_incident()),
        "acknowledge_incident": AsyncMock(
            return_value=make_incident(status="acknowledged")
        ),
        "resolve_incident": AsyncMock(return_value=make_incident(status="resolved")),
        "list_maintenance_windows": AsyncMock(return_value=make_windows()),
        "create_maintenance_window": AsyncMock(side_effect=create_window),
        "complete_maintenance_window": AsyncMock(return_value=None),
        "delete_maintenance_window": AsyncMock(return_value=None),
        "list_diagnostics": AsyncMock(return_value={}),
        "run_diagnostic": AsyncMock(return_value={"success": False}),
        # 0.7: the organization's homes (none other: nothing is another home's).
        "list_homes": AsyncMock(return_value=[]),
        # The app's QR code (a PNG, read with this connection's credentials).
        "get_home_app_qr": AsyncMock(return_value=b"\x89PNG\r\n\x1a\nqr"),
        # Homes: this install's home exists (one mode, 0.7.0).
        "create_home": AsyncMock(side_effect=lambda *a, **k: make_home()),
        "get_home": AsyncMock(side_effect=lambda *a, **k: make_home()),
        "delete_home": AsyncMock(return_value=None),
        "pause_home": AsyncMock(return_value=None),
        "resume_home": AsyncMock(return_value=None),
        "rename_home": AsyncMock(return_value=None),
        "put_home_checks": AsyncMock(return_value=None),
        "home_test_alert": AsyncMock(return_value=()),
        "get_home_alert_route": AsyncMock(
            side_effect=WatchForNotFoundError("Not found", status=404)
        ),
        "start_home_alert_route": AsyncMock(return_value={}),
        # 0.7.1: nothing set in WatchFor (the groups' defaults colour the card).
        "get_home_alerting": AsyncMock(return_value=HomeAlerting()),
    }


@pytest.fixture(autouse=True)
def no_host_source() -> Generator[None]:
    """0.7: no psutil unless a test brings one (host resources read nothing).

    The machine running the tests is no Home Assistant host; tests of host
    resources patch in a fake psutil (tests/test_v070_host.py).
    """
    with patch("custom_components.watchfor.host._load_psutil", return_value=None):
        yield


@pytest.fixture(autouse=True)
def no_home_only_offer() -> Generator[AsyncMock]:
    """0.7: the server offers no "Read + this home only" (no discovery read).

    Tests of the access choice set ``return_value = True``; tests of the
    discovery read itself call ``auth.async_offers_home_only`` directly.
    """
    offers = AsyncMock(return_value=False)
    with (
        patch("custom_components.watchfor.config_flow.async_offers_home_only", offers),
        patch("custom_components.watchfor.options_flow.async_offers_home_only", offers),
    ):
        yield offers


@pytest.fixture
def mock_client() -> Generator[MockClient]:
    """Patch every network method of the WatchFor client."""
    mocks = build_client_mocks()

    async def no_network(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"Unexpected WatchFor request: {args!r}")

    with (
        patch.multiple(WatchForClient, **mocks),
        patch.object(WatchForClient, "request", no_network),
    ):
        yield MockClient(mocks)


async def flush_restart_cleanup(hass: HomeAssistant) -> None:
    """Let the 90 s planned-restart cleanup run before teardown.

    The timer is cancelled when an entry unloads; tests that leave an entry
    loaded let it run once here instead of leaving a timer behind.
    """
    async_fire_time_changed(
        hass, dt_util.utcnow() + timedelta(seconds=RESTART_WINDOW_CLEANUP_DELAY + 1)
    )
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.fixture
async def mock_send_ping(
    hass: HomeAssistant, mock_client: MockClient
) -> AsyncGenerator[AsyncMock]:
    """Patch the home's pings (alive and reports; flush the cleanup timer).

    ``call.args[2]`` is a report's body (None for an alive ping).
    """
    ping = AsyncMock(return_value=HomePingAnswer(200, 60, "active"))
    with patch("custom_components.watchfor.home.send_home_ping", new=ping):
        yield ping
        await flush_restart_cleanup(hass)


def entry_data(**overrides: Any) -> dict[str, Any]:
    """Data of an API-key entry."""
    data: dict[str, Any] = {
        CONF_AUTH_TYPE: AUTH_API_KEY,
        CONF_SERVER: SERVER,
        CONF_API_KEY: API_KEY,
        CONF_ORGANIZATION_ID: ORG_ID,
        CONF_ORGANIZATION_NAME: ORG_NAME,
        CONF_HOME: home_data(),
    }
    data.update(overrides)
    return data


def entry_options(**overrides: Any) -> dict[str, Any]:
    """Options of an entry with every preset on and one custom watch."""
    options: dict[str, Any] = {
        CONF_PRESETS: {
            "alive": True,
            "backups": True,
            "device_health": True,
            "system_health": True,
        },
        CONF_WATCHES: [dict(CUSTOM_WATCH)],
        CONF_SHOW_MONITORS: True,
        CONF_SHOW_HOSTS: True,
        CONF_MONITOR_SCOPE: "all",
        CONF_MONITOR_TAGS: ["home-assistant"],
        CONF_EXTRA_TAGS: [],
    }
    options.update(overrides)
    return options


def make_config_entry(
    data: dict[str, Any] | None = None, options: dict[str, Any] | None = None
) -> MockConfigEntry:
    """An entry for the fake organization (API key unless data says otherwise)."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=ORG_NAME,
        unique_id=ORG_ID,
        data=entry_data() if data is None else data,
        options=entry_options() if options is None else options,
        version=1,
        minor_version=2,
    )


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """An API-key entry for the fake organization."""
    return make_config_entry()


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    """Set up an entry and let the first heartbeat round finish.

    The default custom watch's freezer sensor is there (0.5.0: a sensor that
    isn't in Home Assistant is never reported as OK); a test that wants it
    gone or different sets it first.
    """
    if hass.states.get(FREEZER_ENTITY) is None:
        hass.states.async_set(FREEZER_ENTITY, "-18", {"unit_of_measurement": "°C"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> MockConfigEntry:
    """Set up the integration with the fake organization."""
    return await setup_entry(hass, mock_config_entry)


# 0.5.0: Home Assistant's MQTT helpers as the Zigbee2MQTT tip uses them.
class FakeMqtt:
    """Home Assistant's MQTT helpers, as far as the tip uses them."""

    def __init__(self) -> None:
        self.subs: dict[str, list[Any]] = {}
        self.published: list[tuple[str, str]] = []

    async def subscribe(
        self, hass: HomeAssistant, topic: str, callback: Any, *a: Any, **kw: Any
    ) -> Any:
        self.subs.setdefault(topic, []).append(callback)
        return lambda: self.subs[topic].remove(callback)

    async def publish(
        self, hass: HomeAssistant, topic: str, payload: str, *a: Any, **kw: Any
    ) -> None:
        self.published.append((topic, payload))

    def fire(self, topic: str, payload: str) -> None:
        for pattern, callbacks in list(self.subs.items()):
            if pattern == topic or (
                pattern.endswith("/#") and topic.startswith(pattern[:-1])
            ):
                for callback in list(callbacks):
                    callback(SimpleNamespace(payload=payload, topic=topic))


@pytest.fixture
def fake_mqtt(hass: HomeAssistant) -> Generator[FakeMqtt]:
    from homeassistant.components import mqtt  # noqa: PLC0415

    fake = FakeMqtt()
    mqtt_entry = MockConfigEntry(domain="mqtt")
    mqtt_entry.add_to_hass(hass)
    mqtt_entry.mock_state(hass, ConfigEntryState.LOADED)
    hass.config.components.add("mqtt")
    with (
        patch.object(mqtt, "async_subscribe", fake.subscribe),
        patch.object(mqtt, "async_publish", fake.publish),
    ):
        yield fake
    # Not a real MQTT entry: nothing to unload.
    mqtt_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
def auto_share_names(hass: HomeAssistant) -> Generator[None]:
    """Answer setup's privacy question with "share names" (0.6.0).

    For flow tests about other steps; tests of the question itself don't use it.
    """
    flow = hass.config_entries.flow
    original = flow.async_configure

    async def configure(flow_id: str, user_input: Any = None) -> Any:
        result = await original(flow_id, user_input)
        if result.get("type") == "menu" and result.get("step_id") == "privacy":
            result = await original(flow_id, {"next_step_id": "share_names"})
        return result

    with patch.object(flow, "async_configure", configure):
        yield
