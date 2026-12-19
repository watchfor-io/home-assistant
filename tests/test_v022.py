"""0.2.2: device health's battery scope, the quick choice and the scope shown on the card."""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.watches import DeviceHealthEvaluator

from .conftest import NOW, MockClient, entry_options, make_config_entry, setup_entry


@pytest.fixture
def make_entry(hass: HomeAssistant) -> Generator[Callable[..., MockConfigEntry]]:
    """Config entries of other integrations (loaded unless asked)."""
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
) -> dict[str, str]:
    """A Zigbee (ZHA) sensor, an MQTT sensor and a phone, all with low batteries."""
    batteries: dict[str, str] = {}
    for domain, name in (
        ("zha", "Bathroom TH"),
        ("mqtt", "Door"),
        ("mobile_app", "Phone"),
    ):
        entry = make_entry(domain)
        device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(domain, name)}, name=name
        )
        battery = entity_registry.async_get_or_create(
            "sensor",
            domain,
            f"{name}_battery",
            device_id=device.id,
            config_entry=entry,
            original_device_class="battery",
        ).entity_id
        hass.states.async_set(battery, "3")
        batteries[domain] = battery
    return batteries


async def _evaluate(
    hass: HomeAssistant, options: dict[str, Any]
) -> tuple[str, dict[str, int]]:
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {"battery_threshold": 20, **options}
    )
    result = evaluator.evaluate(NOW)
    return result.reason or "", evaluator.scope


@pytest.mark.usefixtures("home")
async def test_battery_scope(hass: HomeAssistant) -> None:
    """Existing setups: batteries follow the device list. New: phones left out."""
    reason, scope = await _evaluate(hass, {})
    assert "Phone" in reason
    assert "Bathroom TH" in reason
    assert scope == {"integrations": 3, "watched": 3, "batteries": 3}

    reason, scope = await _evaluate(
        hass, {"battery_integrations_excluded": ["mobile_app"]}
    )
    assert "Phone" not in reason
    assert "Bathroom TH" in reason
    assert scope == {"integrations": 3, "watched": 3, "batteries": 2}

    # The device list still wins: ZHA left out there means no ZHA batteries either.
    reason, scope = await _evaluate(
        hass,
        {
            "device_integrations_excluded": ["zha"],
            "battery_integrations_excluded": ["mobile_app"],
        },
    )
    assert reason == "Door: 3 %"
    assert scope == {"integrations": 3, "watched": 2, "batteries": 1}


async def _open_devices(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "devices"}
    )


@pytest.mark.usefixtures("home")
@pytest.mark.parametrize(
    ("quick", "devices", "batteries"),
    [
        ("keep", ["mqtt", "zha", "mobile_app"], ["mqtt", "zha"]),
        ("only_mqtt", ["mobile_app", "zha"], ["mobile_app", "zha"]),
        ("none", ["mobile_app", "mqtt", "zha"], ["mobile_app", "mqtt", "zha"]),
        ("all", [], []),
    ],
)
async def test_options_quick_choice(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    quick: str,
    devices: list[str],
    batteries: list[str],
) -> None:
    """The quick choice replaces both lists; "keep" uses the ticks."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    result = await _open_devices(hass, entry)
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["scope_quick"].default() == "keep"
    # An entry from before 0.2.2: the battery list starts as the device list.
    assert sorted(schema["battery_integrations"].default()) == sorted(
        schema["device_integrations"].default()
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "scope_quick": quick,
            "device_integrations": ["mqtt", "zha", "mobile_app"],
            "battery_integrations": ["mqtt", "zha"],
            "ignore_orphaned": True,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    excluded = entry.options["device_integrations_excluded"]
    battery_excluded = entry.options["battery_integrations_excluded"]
    listed = {"mobile_app", "mqtt", "zha"}
    if quick == "keep":
        assert not listed & set(excluded)
        assert set(battery_excluded) & listed == {"mobile_app"}
    else:
        assert set(excluded) & listed == set(devices)
        assert set(battery_excluded) & listed == set(batteries)


async def test_card_shows_the_scope(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home: dict[str, str],
) -> None:
    """The device health watch tells the card how many integrations it covers."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(battery_integrations_excluded=["mobile_app"])
        ),
    )
    watches = entry.runtime_data.heartbeats.watches_payload()
    health = next(w for w in watches if w["id"] == "device_health")
    assert health["scope"]["batteries"] == health["scope"]["watched"] - 1
    assert all("scope" not in w for w in watches if w["id"] != "device_health")


def _extra_reports(entry: MockConfigEntry) -> Callable[[], int]:
    """How many extra Device health reports went (the home report carries them).

    Counted where "report soon" starts one: the minute's tick and the first
    round evaluate on their own and are left out.
    """
    manager = entry.runtime_data.heartbeats
    names: list[str] = []
    background = manager._background

    def recording(coro: Any, name: str) -> None:
        names.append(name)
        background(coro, name)

    manager._background = recording  # type: ignore[method-assign]
    return lambda: names.count("watchfor report device_health")


async def test_reports_soon_after_registry_changes(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: Any,
) -> None:
    """Removed devices or integrations show in WatchFor within a minute, not 10.

    Debounced (45 s after the last change) and at most one such extra report
    every 3 minutes.
    """
    from homeassistant.config_entries import (  # noqa: PLC0415
        SIGNAL_CONFIG_ENTRY_CHANGED,
        ConfigEntryChange,
    )
    from homeassistant.helpers.dispatcher import async_dispatcher_send  # noqa: PLC0415
    from pytest_homeassistant.common import async_fire_time_changed  # noqa: PLC0415

    from .conftest import NOW  # noqa: PLC0415

    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))

    async def advance(seconds: float) -> None:
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    health_pings = _extra_reports(entry)

    await advance(30)
    before = health_pings()
    other = MockConfigEntry(domain="zha")
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    # Another integration's device appears (a real registry event).
    zha_device = devices.async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("zha", "a")}
    )
    await advance(30)
    # Another change restarts the wait (another integration's entry).
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.REMOVED, other
    )
    # WatchFor's own entry, devices and entities are no news.
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, entry
    )
    own = next(iter(er.async_entries_for_config_entry(entities, entry.entry_id)))
    entities.async_update_entity(own.entity_id, name="Renamed")
    own_device = next(iter(dr.async_entries_for_config_entry(devices, entry.entry_id)))
    devices.async_update_device(own_device.id, name_by_user="Renamed")
    await advance(30)
    assert health_pings() == before
    await advance(20)
    assert health_pings() == before + 1

    # A burst right after: the next extra report waits out the 3 minutes.
    entities.async_get_or_create("switch", "zha", "s1", device_id=zha_device.id)
    await advance(60)
    assert health_pings() == before + 1
    await advance(130)
    assert health_pings() == before + 2

    # Unloading cancels a pending one.
    entities.async_get_or_create("switch", "zha", "s2", device_id=zha_device.id)
    await hass.config_entries.async_unload(entry.entry_id)
    await advance(300)
    assert health_pings() == before + 2


@pytest.mark.parametrize(
    "state",
    [
        ConfigEntryState.SETUP_IN_PROGRESS,
        ConfigEntryState.SETUP_RETRY,
        ConfigEntryState.UNLOAD_IN_PROGRESS,
    ],
)
async def test_transitional_entry_states_are_no_news(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: Any,
    state: ConfigEntryState,
) -> None:
    """An integration stuck retrying its setup doesn't trigger extra reports."""
    from homeassistant.config_entries import (  # noqa: PLC0415
        SIGNAL_CONFIG_ENTRY_CHANGED,
        ConfigEntryChange,
    )
    from homeassistant.helpers.dispatcher import async_dispatcher_send  # noqa: PLC0415
    from pytest_homeassistant.common import async_fire_time_changed  # noqa: PLC0415

    from .conftest import NOW  # noqa: PLC0415

    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    runner = entry.runtime_data.heartbeats.runners["device_health"]
    other = MockConfigEntry(domain="zha")
    other.add_to_hass(hass)
    other.mock_state(hass, state)
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, other
    )
    assert runner.soon_timer is None
    # The same entry once it settles (loaded, failed, not loaded) is news.
    other.mock_state(hass, ConfigEntryState.NOT_LOADED)
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, other
    )
    assert runner.soon_timer is not None
    freezer.tick(60)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_a_stream_of_changes_never_starves_the_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: Any,
) -> None:
    """A registry event every 10 s: the report still goes within 2 minutes."""
    from pytest_homeassistant.common import async_fire_time_changed  # noqa: PLC0415

    from .conftest import NOW  # noqa: PLC0415

    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))

    async def advance(seconds: float) -> None:
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    health_pings = _extra_reports(entry)

    await advance(30)
    before = health_pings()
    other = MockConfigEntry(domain="zha")
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    for i in range(13):
        devices.async_get_or_create(
            config_entry_id=other.entry_id, identifiers={("zha", f"d{i}")}
        )
        await advance(10)
    assert health_pings() == before + 1
