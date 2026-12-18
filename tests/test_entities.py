"""Tests for the entity platforms: sensors, binary sensors, switch, button, calendar."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.calendar import CalendarEntityFeature
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import (
    MaintenanceWindow,
    WatchForConflictError,
    WatchForError,
)
from custom_components.watchfor.calendar import occurrences

from .conftest import (
    NOW,
    MockClient,
    iso,
    make_config_entry,
    make_identity,
    make_summary,
    setup_entry,
)


@pytest.fixture
async def loaded(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> MockConfigEntry:
    """The fake organization at a fixed time, in UTC."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    return await setup_entry(hass, make_config_entry())


def entity_object(hass: HomeAssistant, entity_id: str) -> Any:
    """The entity object behind an entity id."""
    domain = entity_id.split(".", 1)[0]
    return hass.data[DATA_INSTANCES][domain].get_entity(entity_id)


def state(hass: HomeAssistant, entity_id: str) -> str:
    """The state string of an entity."""
    current = hass.states.get(entity_id)
    assert current is not None, entity_id
    return current.state


# ------------------------------------------------------------------- sensors


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_sensors(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """Organization, monitor and host numbers."""
    assert state(hass, "sensor.watchfor_acme_home_open_incidents") == "1"
    assert state(hass, "sensor.watchfor_acme_home_monitors_down") == "1"
    assert state(hass, "sensor.watchfor_acme_home_health_score") == "80"
    assert state(hass, "sensor.watchfor_acme_home_monitors_degraded") == "0"
    assert state(hass, "sensor.watchfor_acme_home_monitors") == "5"

    assert state(hass, "sensor.website_watchfor_status") == "up"
    assert state(hass, "sensor.website_response_time") == "123"
    assert state(hass, "sensor.website_uptime_30_days") == "99.95"
    assert state(hass, "sensor.website_last_check") == "2026-12-11T11:59:30+00:00"
    assert state(hass, "sensor.nightly_job_last_check") == "2026-12-11T10:00:00+00:00"
    assert state(hass, "sensor.api_response_time") == "unknown"
    assert state(hass, "sensor.api_last_check") == "unknown"
    assert state(hass, "sensor.certificate_certificate_expires_in") == "30"
    assert (
        state(hass, "sensor.certificate_certificate_expiry")
        == "2027-01-10T13:00:00+00:00"
    )
    # https website/API monitors report the certificate their check saw.
    assert state(hass, "sensor.website_certificate_expires_in") == "45"
    assert state(hass, "sensor.api_certificate_expires_in") == "12"
    assert hass.states.get("sensor.website_certificate_expiry") is None
    # Plain checks get no certificate sensor.
    assert hass.states.get("sensor.new_dns_certificate_expires_in") is None

    assert state(hass, "sensor.server_1_cpu") == "12.5"
    assert state(hass, "sensor.server_1_memory") == "40.0"
    assert state(hass, "sensor.server_1_disk") == "71.2"
    assert state(hass, "sensor.server_1_last_seen") == "2026-12-11T11:59:00+00:00"
    assert state(hass, "sensor.backup_box_cpu") == "unknown"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_ssl_days_from_summary(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Without Prometheus numbers the summary's expiry list is used."""
    freezer.move_to(NOW)
    mock_client.get_monitor_metrics.return_value = {}
    await setup_entry(hass, make_config_entry())
    assert state(hass, "sensor.certificate_certificate_expires_in") == "20"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_ssl_days_unknown(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """No metrics and nothing expiring: unknown."""
    freezer.move_to(NOW)
    mock_client.get_monitor_metrics.return_value = {}
    mock_client.get_summary.return_value = make_summary(expiring={})
    await setup_entry(hass, make_config_entry())
    assert state(hass, "sensor.certificate_certificate_expires_in") == "unknown"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_entities_without_data(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    """Properties are safe before the first data and for vanished objects."""
    coordinator = loaded.runtime_data.coordinator
    monitor_sensor = entity_object(hass, "sensor.website_response_time")
    host_sensor = entity_object(hass, "sensor.server_1_cpu")
    org_sensor = entity_object(hass, "sensor.watchfor_acme_home_open_incidents")
    problem = entity_object(hass, "binary_sensor.website_status")
    online = entity_object(hass, "binary_sensor.server_1_online")
    org_problem = entity_object(hass, "binary_sensor.watchfor_acme_home_overall_status")
    switch = entity_object(hass, "switch.website_monitoring")

    data = coordinator.data
    data.monitors.pop("mon_web")
    data.hosts.pop("host_1")
    assert monitor_sensor.available is False
    assert monitor_sensor.native_value is None
    assert host_sensor.available is False
    assert host_sensor.native_value is None
    assert problem.is_on is None
    assert problem.extra_state_attributes is None
    assert online.is_on is None
    assert online.extra_state_attributes is None
    assert switch.is_on is None

    coordinator.data = None
    assert org_sensor.native_value is None
    assert org_problem.is_on is None
    assert monitor_sensor.monitor is None
    assert host_sensor.host is None
    calendar = entity_object(hass, "calendar.watchfor_acme_home_maintenance")
    assert calendar.event is None
    # Listeners cope with a missing snapshot as well.
    coordinator.async_update_listeners()
    await hass.async_block_till_done()
    assert state(hass, "sensor.watchfor_acme_home_open_incidents") == "unknown"


def test_as_attrs() -> None:
    """None values are dropped from attribute dicts."""
    from custom_components.watchfor.entity import as_attrs  # noqa: PLC0415

    assert as_attrs(a=1, b=None, c="") == {"a": 1, "c": ""}


# ------------------------------------------------------------ binary sensors


async def test_binary_sensors(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """Problem and connectivity states."""
    assert state(hass, "binary_sensor.watchfor_acme_home_overall_status") == "on"
    assert state(hass, "binary_sensor.api_status") == "on"
    assert state(hass, "binary_sensor.website_status") == "off"
    assert state(hass, "binary_sensor.nightly_job_status") == "off"
    assert state(hass, "binary_sensor.new_dns_status") == "unknown"
    api = hass.states.get("binary_sensor.api_status")
    assert api.attributes["status"] == "down"
    assert api.attributes["maintenance"] is False
    assert state(hass, "binary_sensor.server_1_online") == "on"
    assert state(hass, "binary_sensor.backup_box_online") == "off"
    offline = hass.states.get("binary_sensor.backup_box_online")
    assert offline.attributes["status"] == "offline"


async def test_org_problem_clears_and_new_monitor_appears(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    loaded: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """All fine: the organization problem turns off; new monitors get entities."""
    from custom_components.watchfor.api import Host, Monitor  # noqa: PLC0415

    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [
        Monitor.from_api({"id": "mon_web", "name": "Website", "status": "up"}),
        Monitor.from_api({"id": "mon_x", "name": "Shop", "type": "", "status": "up"}),
    ]
    mock_client.list_hosts.return_value = [
        Host.from_api({"id": "host_9", "name": "nas", "status": "never"})
    ]
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = []
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 2, "up": 2},
        incidents={},
        hosts={"total": 1, "online": 0, "offline": 0},
    )
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state(hass, "binary_sensor.watchfor_acme_home_overall_status") == "off"
    assert state(hass, "binary_sensor.shop_status") == "off"
    assert state(hass, "binary_sensor.nas_online") == "unknown"
    assert state(hass, "switch.shop_monitoring") == "on"
    assert hass.states.get("binary_sensor.api_status") is None


# -------------------------------------------------------------- switch/button


async def test_switch(
    hass: HomeAssistant, loaded: MockConfigEntry, mock_client: MockClient
) -> None:
    """Turning the switch off pauses checks; on resumes them."""
    mock_client.list_monitors.reset_mock()
    await hass.services.async_call(
        "switch",
        "turn_off",
        {ATTR_ENTITY_ID: "switch.website_monitoring"},
        blocking=True,
    )
    mock_client.pause_monitor.assert_awaited_once_with("mon_web")
    await hass.services.async_call(
        "switch",
        "turn_on",
        {ATTR_ENTITY_ID: "switch.nightly_job_monitoring"},
        blocking=True,
    )
    mock_client.resume_monitor.assert_awaited_once_with("mon_hb")
    await hass.async_block_till_done()
    # Each action asks for a full refresh.
    assert mock_client.list_monitors.await_count >= 1


async def test_switch_error(
    hass: HomeAssistant, loaded: MockConfigEntry, mock_client: MockClient
) -> None:
    """WatchFor refusing is shown to the user."""
    mock_client.pause_monitor.side_effect = WatchForError("Read-only key")
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            "switch",
            "turn_off",
            {ATTR_ENTITY_ID: "switch.website_monitoring"},
            blocking=True,
        )
    assert err.value.translation_key == "action_failed"
    assert err.value.translation_placeholders == {"error": "Read-only key"}


async def test_button(
    hass: HomeAssistant, loaded: MockConfigEntry, mock_client: MockClient
) -> None:
    """Check now runs one check; errors are shown."""
    await hass.services.async_call(
        "button", "press", {ATTR_ENTITY_ID: "button.api_check_now"}, blocking=True
    )
    mock_client.check_now.assert_awaited_once_with("mon_api")
    mock_client.check_now.side_effect = WatchForConflictError("Monitor paused")
    with pytest.raises(HomeAssistantError, match="Monitor paused"):
        await hass.services.async_call(
            "button", "press", {ATTR_ENTITY_ID: "button.api_check_now"}, blocking=True
        )


@pytest.mark.parametrize(
    ("domain", "service", "entity_id", "method"),
    [
        ("switch", "turn_off", "switch.website_monitoring", "pause_monitor"),
        ("switch", "turn_on", "switch.website_monitoring", "resume_monitor"),
        ("button", "press", "button.api_check_now", "check_now"),
    ],
)
async def test_controls_need_admin(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_admin_user: Any,
    domain: str,
    service: str,
    entity_id: str,
    method: str,
) -> None:
    """Non-admin users can't pause monitors or run checks."""
    regular = await hass.auth.async_create_user("Regular", group_ids=["system-users"])
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            domain,
            service,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
            context=Context(user_id=regular.id),
        )
    assert err.value.translation_key == "admin_required"
    getattr(mock_client, method).assert_not_called()
    await hass.services.async_call(
        domain,
        service,
        {ATTR_ENTITY_ID: entity_id},
        blocking=True,
        context=Context(user_id=hass_admin_user.id),
    )
    getattr(mock_client, method).assert_awaited_once()
    # A user id that no longer exists counts as non-admin.
    getattr(mock_client, method).reset_mock()
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            domain,
            service,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
            context=Context(user_id="deleted-user"),
        )


async def test_read_only_has_no_controls(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Read-only keys get no switches, buttons or calendar editing."""
    mock_client.get_me.return_value = make_identity(scope="read")
    await setup_entry(hass, make_config_entry())
    assert hass.states.async_entity_ids("switch") == []
    assert hass.states.async_entity_ids("button") == []
    calendar = entity_object(hass, "calendar.watchfor_acme_home_maintenance")
    assert calendar.supported_features == CalendarEntityFeature(0)


# ------------------------------------------------------------------- calendar

CALENDAR = "calendar.watchfor_acme_home_maintenance"


async def test_calendar_state_and_events(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    """The weekly window is running now; the router update is coming."""
    current = hass.states.get(CALENDAR)
    assert current.state == "on"
    assert current.attributes["message"] == "Weekly reboot"
    assert current.attributes["start_time"] == "2026-12-11 11:50:00"
    assert current.attributes["supported_features"] == 0

    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            ATTR_ENTITY_ID: CALENDAR,
            "start_date_time": NOW - timedelta(days=8),
            "end_date_time": NOW + timedelta(days=8),
        },
        blocking=True,
        return_response=True,
    )
    events = result[CALENDAR]["events"]
    assert [(e["summary"], e["start"]) for e in events] == [
        ("Weekly reboot", "2026-12-04T11:50:00+00:00"),
        ("Weekly reboot", "2026-12-11T11:50:00+00:00"),
        ("Router firmware", "2026-12-13T12:00:00+00:00"),
        ("Weekly reboot", "2026-12-18T11:50:00+00:00"),
    ]
    assert events[2]["description"] == "Updating the router"
    assert events[2]["end"] == "2026-12-13T13:00:00+00:00"


def _mw(**kwargs: Any) -> MaintenanceWindow:
    data = {
        "id": "w",
        "name": "W",
        "state": "upcoming",
        "starts_at": iso(NOW),
        "duration_minutes": 0,
        "recurrence": "once",
    }
    data.update(kwargs)
    return MaintenanceWindow.from_api(data)


def test_occurrences() -> None:
    """Recurrences expand within the asked range."""
    start, end = NOW - timedelta(days=1), NOW + timedelta(days=95)
    assert occurrences(_mw(state="disabled"), start, end) == []
    assert occurrences(_mw(starts_at=None), start, end) == []
    once = occurrences(_mw(), start, end)
    assert len(once) == 1
    assert once[0].end - once[0].start == timedelta(minutes=1)
    assert once[0].recurrence_id is None
    daily = occurrences(_mw(recurrence="daily"), start, NOW + timedelta(days=3))
    assert len(daily) == 3
    assert daily[1].recurrence_id == (NOW + timedelta(days=1)).isoformat()
    monthly = occurrences(_mw(recurrence="monthly"), start, end)
    assert [e.start.month for e in monthly] == [12, 1, 2, 3]
    assert monthly[1].start.year == 2027
    # Day 31 does not exist in every month: the series stops there.
    jan31 = datetime(2027, 1, 31, 8, tzinfo=dt_util.UTC)
    assert (
        len(occurrences(_mw(recurrence="monthly", starts_at=iso(jan31)), start, end))
        == 1
    )
    unknown = occurrences(_mw(recurrence="yearly"), start, NOW + timedelta(days=2))
    assert len(unknown) == 2  # falls back to daily
    capped = occurrences(_mw(recurrence="daily"), start, NOW + timedelta(days=1000))
    assert len(capped) == 200


async def test_calendar_is_read_only(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Any user can add calendar events, so this calendar changes nothing."""
    calendar = entity_object(hass, CALENDAR)
    assert calendar.supported_features == CalendarEntityFeature(0)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "calendar/event/delete", "entity_id": CALENDAR, "uid": "mw_1"}
    )
    response = await client.receive_json()
    assert response["success"] is False
    mock_client.delete_maintenance_window.assert_not_called()
    mock_client.create_maintenance_window.assert_not_called()


# ------------------------------------------- fresh setup and own heartbeats


async def test_fresh_setup_adds_monitor_devices_after_the_dialog(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Right after the config flow, only the organization device exists.

    HA's "Name and assign" dialog lists every device of the new entry while
    it is open; monitor and host devices come a little later.
    """
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

    from custom_components.watchfor.const import (  # noqa: PLC0415
        DATA_FRESH_SETUP,
        NEW_DEVICE_HOLD_SECONDS,
    )

    from .conftest import ORG_ID  # noqa: PLC0415

    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    entry = await setup_entry(hass, make_config_entry())
    assert hass.data[DATA_FRESH_SETUP] == set()
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert [device.model for device in devices] == ["Organization"]
    assert hass.states.get("binary_sensor.website_status") is None
    assert state(hass, "binary_sensor.watchfor_acme_home_device_health") in (
        "on",
        "off",
        "unknown",
    )

    freezer.tick(timedelta(seconds=NEW_DEVICE_HOLD_SECONDS + 1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state(hass, "binary_sensor.website_status") == "off"
    assert hass.states.get("binary_sensor.server_1_online") is not None


async def test_own_heartbeats_get_no_monitor_device(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    loaded: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """The home's own monitor shows as the watches only (0.7: no per-watch ones)."""
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

    from custom_components.watchfor.api import Monitor  # noqa: PLC0415
    from custom_components.watchfor.const import DOMAIN  # noqa: PLC0415

    registry = dr.async_get(hass)
    assert loaded.runtime_data.coordinator.own_monitor_ids == {"hb_home"}
    # A device left over from an older version is removed on the next refresh.
    registry.async_get_or_create(
        config_entry_id=loaded.entry_id,
        identifiers={(DOMAIN, "monitor_hb_home")},
        name="old home device",
    )
    loaded.runtime_data.coordinator.known_monitor_ids.add("hb_home")
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [
        Monitor.from_api({"id": "mon_web", "name": "Website", "status": "up"}),
        Monitor.from_api({"id": "hb_home", "name": "Home", "type": "heartbeat"}),
    ]
    mock_client.get_summary.return_value = make_summary(monitors={"total": 2, "up": 2})
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state(hass, "binary_sensor.website_status") == "off"
    assert hass.states.get("binary_sensor.home_status") is None
    assert (
        registry.async_get_device_by_identifier(
            (DOMAIN, "monitor_hb_home"), loaded.entry_id
        )
        is None
    )
    assert state(hass, "binary_sensor.watchfor_acme_home_backups") in ("on", "off")
