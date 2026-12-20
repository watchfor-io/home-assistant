"""0.2.0: device health scope and Zigbee in the flows, expiry sensors, names."""

from __future__ import annotations

from collections.abc import Callable, Generator
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_API_KEY, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor import describe
from custom_components.watchfor.api import (
    ExpiringItem,
    ExpiryInfo,
    Monitor,
    WatchForClient,
    WatchForConnectionError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.coordinator import WatchForData, monitor_expiry
from custom_components.watchfor.entity import monitor_model, org_device_name
from custom_components.watchfor.websocket import type_category

from .conftest import (
    API_KEY,
    NOW,
    ORG_ID,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    make_monitors,
    make_plan,
    make_summary,
    monitor_payloads,
    setup_entry,
)

pytestmark = pytest.mark.usefixtures("auto_share_names")


@pytest.fixture
def make_entry(hass: HomeAssistant) -> Generator[Callable[..., MockConfigEntry]]:
    """Config entries in a given state (reset before teardown)."""
    made: list[MockConfigEntry] = []

    def make(
        domain: str, state: ConfigEntryState = ConfigEntryState.LOADED
    ) -> MockConfigEntry:
        entry = MockConfigEntry(domain=domain, title=domain.upper())
        entry.add_to_hass(hass)
        entry.mock_state(hass, state)
        made.append(entry)
        return entry

    yield make
    for entry in made:
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
def home(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Callable[..., MockConfigEntry],
) -> dict[str, Any]:
    """A home with Zigbee2MQTT (MQTT), a leftover ZHA and a Shelly plug."""
    mqtt = make_entry("mqtt")
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)
    shelly = make_entry("shelly")
    bridge = device_registry.async_get_or_create(
        config_entry_id=mqtt.entry_id,
        identifiers={("mqtt", "bridge")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name="Zigbee2MQTT Bridge",
    )
    entity_registry.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "bridge_0x1_connection_state_zigbee2mqtt",
        device_id=bridge.id,
        config_entry=mqtt,
        entity_category=EntityCategory.DIAGNOSTIC,
    )
    for entry, name in ((mqtt, "Door"), (zha, "Lamp"), (zha, "Plug"), (shelly, "S")):
        device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(entry.domain, name)}
        )
    return {"mqtt": mqtt, "zha": zha, "shelly": shelly, "bridge": bridge}


# -------------------------------------------------------------- setup flow


@pytest.fixture
def no_entry_setup() -> Generator[AsyncMock]:
    """Do not set up the entry the flow creates."""
    with patch(
        "custom_components.watchfor.async_setup_entry", return_value=None
    ) as setup:
        yield setup


@pytest.mark.usefixtures("no_entry_setup")
async def test_setup_offers_zigbee_and_device_scope(
    hass: HomeAssistant, mock_client: MockClient, home: dict[str, Any]
) -> None:
    """Zigbee is found and ticked; leftovers aren't watched."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "api_key"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["step_id"] == "package"
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["zigbee"].default() is True
    # 0.7.3: no sidebar dashboard option (the person adds the dashboard).
    assert "sidebar_dashboard" not in schema
    assert result["description_placeholders"]["found"].startswith(
        "Zigbee coordinator: Zigbee2MQTT Bridge"
    )
    advanced = schema["advanced"]
    section_schema = result["data_schema"].schema[advanced].schema.schema
    fields = {str(key): (key, value) for key, value in section_schema.items()}
    key, selector = fields["device_integrations"]
    assert key.default() == ["mqtt", "shelly"]
    labels = {o["value"]: o["label"] for o in selector.config["options"]}
    # (Integration names come from Home Assistant; not loaded in tests.)
    assert labels == {
        "mqtt": "mqtt (Zigbee2MQTT) · 2 devices",
        "zha": "zha · 2 devices (not loaded)",
        "shelly": "shelly · 1 device",
    }

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "alive": True,
            "backups": False,
            "device_health": True,
            "system_health": False,
            "zigbee": True,
            "show_monitors": False,
            "advanced": {
                "device_integrations": ["mqtt"],
                "ignore_orphaned": True,
                "extra_tags": [],
            },
        },
    )
    assert result["step_id"] == "watched"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    options = result["options"]
    assert options["presets"]["zigbee"] is True
    assert "sidebar_dashboard" not in options
    assert options["device_integrations_excluded"] == ["shelly", "zha"]
    # The Zigbee watch is one of the home's checks (no monitor of its own).
    assert "zigbee" in result["data"]["home"]["registered"]


@pytest.mark.usefixtures("no_entry_setup")
async def test_setup_zigbee_default_follows_zha(
    hass: HomeAssistant,
    mock_client: MockClient,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """Only ZHA: ticked when it runs, not for a leftover entry."""
    zha = make_entry("zha", ConfigEntryState.SETUP_RETRY)

    async def package() -> dict[str, Any]:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "api_key"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_API_KEY: API_KEY}
        )
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
        hass.config_entries.flow.async_abort(result["flow_id"])
        return {str(key): key for key in result["data_schema"].schema}

    assert (await package())["zigbee"].default() is False
    zha.mock_state(hass, ConfigEntryState.LOADED)
    assert (await package())["zigbee"].default() is True


# ------------------------------------------------------------- options


async def _open(hass: HomeAssistant, entry: MockConfigEntry, step: str) -> Any:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def test_options_devices_step(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home: dict[str, Any],
) -> None:
    """Scope, leftovers and coordinators; earlier exclusions are kept."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(device_integrations_excluded=["hue", "shelly"])
        ),
    )
    hass.config.language = "lt"
    result = await _open(hass, entry, "devices")
    hass.config.language = "en"
    assert result["step_id"] == "devices"
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["device_integrations"].default() == ["mqtt"]
    assert schema["ignore_orphaned"].default() is True
    bridge_key = f"z2m:{home['bridge'].id}"
    zha_key = f"zha:{home['zha'].entry_id}"
    assert schema["coordinators"].default() == [bridge_key, zha_key]
    labels = {
        o["value"]: o["label"]
        for o in result["data_schema"]
        .schema[schema["device_integrations"]]
        .config["options"]
    }
    assert labels["zha"] == "zha · 2 prietaisai (neįkelta)"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "device_integrations": ["mqtt", "shelly"],
            "ignore_orphaned": False,
            "coordinators": [bridge_key],
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options["device_integrations_excluded"] == ["hue", "zha"]
    assert entry.options["ignore_orphaned"] is False
    assert entry.options["coordinators_excluded"] == [zha_key]


async def test_options_devices_without_zigbee(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """No coordinator: no coordinator field, nothing stored for it."""
    entry = await setup_entry(hass, make_config_entry())
    result = await _open(hass, entry, "devices")
    assert "coordinators" not in {str(k) for k in result["data_schema"].schema}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"ignore_orphaned": True}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "coordinators_excluded" not in entry.options
    assert entry.options["device_integrations_excluded"] == []


async def test_options_presets_zigbee(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home: dict[str, Any],
) -> None:
    """With a coordinator the Zigbee watch can be turned on."""
    entry = await setup_entry(hass, make_config_entry())
    result = await _open(hass, entry, "presets")
    assert {str(k) for k in result["data_schema"].schema} >= {"zigbee"}
    assert "remove_mode" not in {str(k) for k in result["data_schema"].schema}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "alive": True,
            "backups": True,
            "device_health": True,
            "system_health": True,
            "zigbee": True,
        },
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options["presets"]["zigbee"] is True
    # The home's checks follow; no monitor is created for it.
    mock_client.create_monitor.assert_not_called()
    keys = {c["key"] for c in mock_client.put_home_checks.await_args.args[1]}
    assert "zigbee" in keys
    state = hass.states.get("binary_sensor.watchfor_acme_home_zigbee_coordinator")
    assert state is not None


async def test_options_monitors_no_sidebar_option(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """0.7.3: Monitors shown has no sidebar dashboard option any more."""
    entry = await setup_entry(hass, make_config_entry())
    result = await _open(hass, entry, "monitors")
    assert "sidebar_dashboard" not in {str(k) for k in result["data_schema"].schema}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"monitor_scope": "all", "show_hosts": True},
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "sidebar_dashboard" not in entry.options


# ------------------------------------------------------------- expiry


def test_expiry_info_from_api() -> None:
    """Website, certificate and domain pages."""
    http = ExpiryInfo.from_api(
        {"latest": {"kind": "http", "cert_days_left": 40, "checked_at": None}}
    )
    assert (http.cert_days_left, http.cert_expires_at) == (40, None)
    ssl = ExpiryInfo.from_api(
        {
            "latest": {
                "kind": "ssl",
                "days_until_expiry": 30,
                "not_after": "2027-01-10T00:00:00Z",
            }
        }
    )
    assert ssl.cert_days_left == 30
    assert ssl.cert_expires_at is not None
    rdap = ExpiryInfo.from_api(
        {
            "latest": {
                "kind": "rdap",
                "days_until_expiry": "soon",
                "expires_at": "2027-06-01T00:00:00Z",
            }
        }
    )
    assert rdap.domain_days_left is None
    assert rdap.domain_expires_at is not None
    assert ExpiryInfo.from_api({}) == ExpiryInfo()


async def test_client_reads_expiry() -> None:
    """GET /monitors/{id} → expiry."""
    client = WatchForClient(AsyncMock(), "key")
    with patch.object(
        WatchForClient,
        "request",
        AsyncMock(return_value={"latest": {"kind": "http", "cert_days_left": 9}}),
    ) as request:
        info = await client.get_monitor_expiry("a/b")
    assert info.cert_days_left == 9
    request.assert_awaited_once_with("GET", "/monitors/a%2Fb")


def test_monitor_expiry_sources() -> None:
    """Exact times first, then the page, then the summary list."""
    summary = make_summary()
    data = WatchForData(
        summary=type(summary)(
            **{
                **{k: getattr(summary, k) for k in summary.__dataclass_fields__},
                "expiring": (
                    ExpiringItem("m1", "M1", "domain", 99, None),
                    ExpiringItem("m2", "M2", "certificate", 5, None),
                ),
            }
        ),
        expiry={
            "m1": ExpiryInfo(cert_days_left=10, checked_at=NOW - timedelta(days=2)),
            "m3": ExpiryInfo(cert_days_left=10, checked_at=None),
        },
    )
    m1 = monitor_expiry(data, "m1", NOW)
    assert (m1.cert_days_left, m1.domain_days_left) == (8, 99)
    assert monitor_expiry(data, "m2", NOW).cert_days_left == 5
    assert monitor_expiry(data, "m3", NOW).cert_days_left == 10
    assert monitor_expiry(data, "none", NOW).cert_days_left is None


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_domain_and_detail_errors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Domain monitors get days + date; a failing page read never fails a poll."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    payloads = [
        *monitor_payloads(),
        {"id": "mon_dom", "name": "Domain", "type": "rdap", "target": "example.com"},
        {"id": "mon_gone", "name": "Gone", "type": "rdap", "target": "gone.com"},
        {"id": "mon_late", "name": "Late", "type": "rdap", "target": "late.com"},
    ]

    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        return [Monitor.from_api(p) for p in payloads]

    async def expiry(monitor_id: str) -> ExpiryInfo:
        if monitor_id == "mon_gone":
            raise WatchForNotFoundError("gone", status=404)
        if monitor_id == "mon_late":
            raise WatchForConnectionError("slow")
        return ExpiryInfo(
            domain_days_left=200, domain_expires_at=NOW + timedelta(days=200)
        )

    mock_client.list_monitors.side_effect = list_monitors
    mock_client.get_monitor_expiry.side_effect = expiry
    mock_client.get_monitor_metrics.return_value = {}
    mock_client.get_summary.return_value = make_summary(expiring={})
    with patch("custom_components.watchfor.coordinator.DETAIL_FETCHES_PER_POLL", 10):
        entry = await setup_entry(hass, make_config_entry())
    assert hass.states.get("sensor.domain_domain_expires_in").state == "200"
    assert (
        hass.states.get("sensor.domain_domain_expiry").state
        == "2027-06-29T12:00:00+00:00"
    )
    assert hass.states.get("sensor.gone_domain_expires_in").state == "unknown"
    assert hass.states.get("sensor.late_domain_expires_in").state == "unknown"
    cache = entry.runtime_data.coordinator._expiry_cache
    assert "mon_gone" in cache
    assert "mon_late" not in cache
    # The card says expiries are still being read instead of "none known".
    data = entry.runtime_data.coordinator.data
    # mon_late failed and the poll stopped there: it and the two after it wait.
    assert data.expiry_pending == 3


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_uptime_changes_at_most_hourly(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A sliding 30-day value is written once an hour."""
    from dataclasses import replace  # noqa: PLC0415

    from .conftest import make_metrics  # noqa: PLC0415

    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())
    assert hass.states.get("sensor.website_uptime_30_days").state == "99.95"
    metrics = make_metrics()
    metrics["mon_web"] = replace(metrics["mon_web"], uptime_30d=99.9)
    mock_client.get_monitor_metrics.return_value = metrics
    coordinator = entry.runtime_data.coordinator
    freezer.tick(timedelta(minutes=10))
    await coordinator.async_request_full_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.website_uptime_30_days").state == "99.95"
    # No news from WatchFor after that: the newer value still shows up when
    # the hour is over.
    freezer.tick(timedelta(minutes=51))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.website_uptime_30_days").state == "99.9"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_uptime_disabled_without_prometheus(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Free plan: the uptime sensor exists but is off; status and expiry on."""
    mock_client.get_plan.return_value = make_plan(allow_prometheus_metrics=False)
    await setup_entry(hass, make_config_entry())
    uptime = entity_registry.async_get("sensor.website_uptime_30_days")
    assert uptime is not None
    assert uptime.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get("sensor.website_watchfor_status").state == "up"
    assert hass.states.get("sensor.response_time") is None


async def test_upgrade_enables_new_defaults(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """0.1.0 → 0.2.0: sensors disabled by the old default come on, once."""
    entry = make_config_entry(data=entry_data())
    entry.add_to_hass(hass)

    def old(key: str, by: er.RegistryEntryDisabler) -> str:
        return entity_registry.async_get_or_create(
            "sensor",
            DOMAIN,
            f"{ORG_ID}_monitor_mon_web_{key}",
            config_entry=entry,
            disabled_by=by,
        ).entity_id

    status = old("status", er.RegistryEntryDisabler.INTEGRATION)
    uptime = old("uptime_30d", er.RegistryEntryDisabler.INTEGRATION)
    mine = old("ssl_days_left", er.RegistryEntryDisabler.USER)
    response = old("response_time", er.RegistryEntryDisabler.INTEGRATION)
    await setup_entry(hass, entry)
    assert entity_registry.async_get(status).disabled_by is None
    assert entity_registry.async_get(uptime).disabled_by is None
    assert entity_registry.async_get(mine).disabled_by is er.RegistryEntryDisabler.USER
    assert entity_registry.async_get(response).disabled_by is not None
    assert entry.data["defaults_version"] == 2


# ------------------------------------------------------------- names


def test_names() -> None:
    """No "WatchFor WatchFor"; friendly translated monitor types."""
    assert org_device_name("WatchFor") == "WatchFor"
    assert org_device_name("watchfor.io team") == "watchfor.io team"
    assert org_device_name("Acme") == "WatchFor · Acme"
    assert org_device_name("  ") == "WatchFor"
    assert describe.with_brand("WatchFor API") == "WatchFor API"
    assert monitor_model("en", "integrity") == "Page integrity"
    assert monitor_model("lt", "http") == "Svetainė (HTTP)"
    assert monitor_model("lt", "brand_new_type") == "Monitorius"
    assert type_category("rdap") == "dns"
    assert type_category("game") == "game"
    assert type_category("whatever") == "other"


async def test_org_named_watchfor(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """An organization called WatchFor: the device is just "WatchFor"."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="WatchFor",
        unique_id=ORG_ID,
        data=entry_data(),
        options=entry_options(),
    )
    await setup_entry(hass, entry)
    org = device_registry.async_get_device_by_identifier(
        (DOMAIN, f"org_{ORG_ID}"), entry.entry_id
    )
    assert org is not None
    assert org.name == "WatchFor"
    assert org.model == "Organization"
    assert hass.states.get("sensor.watchfor_open_incidents") is not None
    assert make_monitors()


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_domain_from_prometheus(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """With the Pro plan's exact time the monitor page isn't read."""
    from custom_components.watchfor.api import MonitorMetrics  # noqa: PLC0415

    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    payloads = [
        {"id": "mon_dom", "name": "Domain", "type": "rdap", "target": "example.com"}
    ]

    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        return [Monitor.from_api(p) for p in payloads]

    mock_client.list_monitors.side_effect = list_monitors
    mock_client.get_monitor_metrics.return_value = {
        "mon_dom": MonitorMetrics(domain_expires_at=NOW + timedelta(days=90))
    }
    await setup_entry(hass, make_config_entry())
    assert hass.states.get("sensor.domain_domain_expires_in").state == "90"
    mock_client.get_monitor_expiry.assert_not_called()
