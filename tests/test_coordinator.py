"""Tests for the polling coordinator (WatchFor → Home Assistant)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.watchfor.api import (
    Monitor,
    WatchForAuthenticationError,
    WatchForError,
    WatchForForbiddenError,
    WatchForRateLimitError,
    WatchForServerError,
)
from custom_components.watchfor.const import DOMAIN, EVENT_INCIDENT

from .conftest import (
    HOME_MONITOR,
    NOW,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    make_incident,
    make_monitors,
    make_summary,
    setup_entry,
)

QUIET_OPTIONS = entry_options(
    presets={
        "alive": False,
        "backups": False,
        "device_health": False,
        "system_health": False,
    },
    watches=[],
)


async def poll(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float = 61
) -> None:
    """Let one poll interval pass."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.fixture
async def quiet_entry(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> MockConfigEntry:
    """An entry with no Home Assistant watches (only polling)."""
    freezer.move_to(NOW)
    return await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats={}), options=QUIET_OPTIONS)
    )


def _reset(mock_client: MockClient) -> None:
    for mock in mock_client.mocks.values():
        mock.reset_mock()


async def test_first_refresh_reads_everything(
    hass: HomeAssistant, quiet_entry: MockConfigEntry, mock_client: MockClient
) -> None:
    """The first poll reads lists, metrics and maintenance windows."""
    data = quiet_entry.runtime_data.coordinator.data
    assert set(data.monitors) == {"mon_web", "mon_api", "mon_ssl", "mon_hb", "mon_new"}
    assert data.problem_monitors == {}
    assert set(data.hosts) == {"host_1", "host_2"}
    assert set(data.incidents) == {101}
    # Metrics are kept only for monitors in Home Assistant.
    assert set(data.metrics) == {"mon_web", "mon_ssl", "mon_hb"}
    assert len(data.maintenance) == 2
    assert data.monitors_in_scope_total == 5
    assert data.monitors_truncated is False
    assert data.events == ()
    mock_client.get_monitor_metrics.assert_awaited_once_with(tags=None)
    mock_client.list_hosts.assert_awaited_once_with(max_items=50)


async def test_unchanged_summary_skips_lists(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Same fingerprint: only the summary is read until five minutes pass."""
    coordinator = quiet_entry.runtime_data.coordinator
    before = coordinator.data
    _reset(mock_client)
    await poll(hass, freezer)
    mock_client.get_summary.assert_awaited_once()
    mock_client.list_monitors.assert_not_called()
    mock_client.list_hosts.assert_not_called()
    # Only the home's open incidents (the summary never counts them).
    assert [c.kwargs for c in mock_client.list_incidents.await_args_list] == [
        {"monitor_id": HOME_MONITOR, "status": "firing", "max_items": 1000},
        {"monitor_id": HOME_MONITOR, "status": "acknowledged", "max_items": 1000},
    ]
    mock_client.get_monitor_metrics.assert_not_called()
    mock_client.list_maintenance_windows.assert_not_called()
    mock_client.get_plan.assert_not_called()
    assert coordinator.data.monitors is before.monitors

    # After five minutes everything is read again even without a change.
    for _ in range(4):
        await poll(hass, freezer)
    assert mock_client.list_monitors.await_count == 1
    mock_client.get_monitor_metrics.assert_awaited_once()


async def test_changed_summary_refetches(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A changed fingerprint re-reads the lists right away."""
    _reset(mock_client)
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 5, "up": 1, "down": 2, "paused": 1, "unknown": 1}
    )
    await poll(hass, freezer)
    assert mock_client.list_monitors.await_count == 1
    mock_client.list_hosts.assert_awaited_once()
    # Metrics/maintenance are not due yet.
    mock_client.get_monitor_metrics.assert_not_called()
    mock_client.list_maintenance_windows.assert_not_called()


async def test_maintenance_refetched_when_count_changes(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A new open maintenance window is read on the next poll."""
    _reset(mock_client)
    mock_client.get_summary.return_value = make_summary(open_maintenance_windows=1)
    await poll(hass, freezer)
    mock_client.list_maintenance_windows.assert_awaited_once_with(max_items=50)


async def test_request_full_refresh(
    hass: HomeAssistant, quiet_entry: MockConfigEntry, mock_client: MockClient
) -> None:
    """After an action the lists (and maintenance) are read again."""
    coordinator = quiet_entry.runtime_data.coordinator
    _reset(mock_client)
    await coordinator.async_request_full_refresh(maintenance=True)
    await coordinator.async_refresh()
    mock_client.list_monitors.assert_awaited()
    mock_client.list_maintenance_windows.assert_awaited()


async def test_incident_events(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Opened, acknowledged and resolved incidents fire events."""
    events = async_capture_events(hass, EVENT_INCIDENT)
    incidents: list[Any] = [
        make_incident(status="acknowledged"),
        make_incident(incident_id=102, monitor_id="mon_web", monitor_name="Website"),
    ]

    async def list_incidents(**kwargs: Any) -> list[Any]:
        return [i for i in incidents if i.status == kwargs["status"]]

    mock_client.list_incidents.side_effect = list_incidents
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 1, "acknowledged": 1, "started_24h": 2}
    )
    await poll(hass, freezer)
    # Firing incidents are read first, then acknowledged ones.
    assert [(e.data["type"], e.data["incident_id"]) for e in events] == [
        ("incident_opened", 102),
        ("incident_acknowledged", 101),
    ]
    data = events[1].data
    assert data == {
        "config_entry_id": quiet_entry.entry_id,
        "organization_id": "org_acme",
        "type": "incident_acknowledged",
        "status": "acknowledged",
        "incident_id": 101,
        "monitor_id": "mon_api",
        "monitor_name": "API",
        "title": "API: Status code",
        "message": "HTTP 500",
        # 0.6.7: the raw response body is never passed on.
        "detected": "HTTP 500 from origin",
        "reason": None,
        "severity": "critical",
        "started_at": "2026-12-11T09:00:00+00:00",
        "url": "https://watchfor.io/dashboard/organization/incidents/101",
    }
    state = hass.states.get("event.api_incident")
    assert state.attributes["event_type"] == "incident_acknowledged"
    assert state.attributes["incident_id"] == 101
    assert state.attributes["url"].endswith("/incidents/101")
    # The organization entity fires for every incident; the last one stays.
    org_state = hass.states.get("event.watchfor_acme_home_incident")
    assert org_state.attributes["event_type"] == "incident_acknowledged"
    assert org_state.attributes["incident_id"] == 101
    assert hass.states.get("event.website_incident").attributes["incident_id"] == 102

    # Both incidents disappear from the open list: resolved.
    events.clear()
    incidents.clear()
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 0, "acknowledged": 0, "started_24h": 2}
    )
    await poll(hass, freezer)
    assert sorted((e.data["type"], e.data["incident_id"]) for e in events) == [
        ("incident_resolved", 101),
        ("incident_resolved", 102),
    ]
    assert all(e.data["status"] == "resolved" for e in events)
    assert hass.states.get("event.api_incident").attributes["event_type"] == (
        "incident_resolved"
    )


async def test_new_acknowledged_incident(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An incident first seen acknowledged fires opened + acknowledged."""
    events = async_capture_events(hass, EVENT_INCIDENT)
    acknowledged = make_incident(incident_id=103, status="acknowledged")

    async def list_incidents(**kwargs: Any) -> list[Any]:
        if kwargs["status"] == "firing":
            return [make_incident()]
        return [acknowledged]

    mock_client.list_incidents.side_effect = list_incidents
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 1, "acknowledged": 1}
    )
    await poll(hass, freezer)
    assert [(e.data["type"], e.data["incident_id"]) for e in events] == [
        ("incident_opened", 103),
        ("incident_acknowledged", 103),
    ]


async def test_rate_limit_backoff(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
) -> None:
    """429 and server errors back off up to 15 minutes, then recover."""
    coordinator = quiet_entry.runtime_data.coordinator
    mock_client.get_summary.side_effect = WatchForRateLimitError(
        "slow down", retry_after=30
    )
    await poll(hass, freezer)
    assert coordinator.last_update_success is False
    assert coordinator.update_interval == timedelta(seconds=120)
    assert hass.states.get("sensor.watchfor_acme_home_open_incidents").state == (
        "unavailable"
    )

    mock_client.get_summary.side_effect = WatchForServerError("502", status=502)
    for _ in range(5):
        await poll(hass, freezer, coordinator.update_interval.total_seconds() + 1)
    assert coordinator.update_interval == timedelta(minutes=15)

    mock_client.get_summary.side_effect = None
    await poll(hass, freezer, 15 * 60 + 1)
    assert coordinator.last_update_success is True
    assert coordinator.update_interval == timedelta(seconds=60)


async def test_auth_failure_starts_reauth(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A key revoked while running asks to sign in again."""
    mock_client.get_summary.side_effect = WatchForAuthenticationError("revoked")
    await poll(hass, freezer)
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == SOURCE_REAUTH for f in flows)


async def test_plan_and_extras_forbidden(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without plan, metrics or maintenance access the integration still runs."""
    freezer.move_to(NOW)
    mock_client.get_monitor_metrics.side_effect = WatchForForbiddenError("Pro plan")
    mock_client.list_maintenance_windows.side_effect = WatchForForbiddenError("no")
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats={}), options=QUIET_OPTIONS)
    )
    coordinator = entry.runtime_data.coordinator
    assert coordinator.data.metrics == {}
    assert coordinator.data.maintenance == ()
    assert coordinator._want_metrics is False
    assert coordinator._want_maintenance is False

    # The plan is read again hourly (an upgrade shows up); forbidden stays
    # None, any other failure keeps the plan read last.
    known = coordinator.plan
    assert known is not None
    mock_client.get_plan.side_effect = WatchForError("busy", status=503)
    _reset(mock_client)
    await poll(hass, freezer, 6 * 60)
    mock_client.get_plan.assert_not_awaited()
    await poll(hass, freezer, 60 * 60)
    mock_client.get_plan.assert_awaited_once()
    assert coordinator.plan is known
    mock_client.get_plan.side_effect = WatchForForbiddenError("no")
    _reset(mock_client)
    await poll(hass, freezer, 61 * 60)
    assert coordinator.plan is None
    mock_client.get_plan.assert_awaited_once()
    mock_client.get_monitor_metrics.assert_not_called()
    mock_client.list_maintenance_windows.assert_not_called()


async def test_scope_tags_and_problems(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Tag scope: tagged monitors are devices, other problems still show."""
    freezer.move_to(NOW)
    options = {
        **QUIET_OPTIONS,
        "monitor_scope": "tags",
        "monitor_tags": ["home-assistant", "prod"],
        "show_hosts": False,
    }
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats={}), options=options)
    )
    data = entry.runtime_data.coordinator.data
    assert set(data.monitors) == {"mon_web", "mon_ssl", "mon_api"}
    assert data.monitors_in_scope_total == 3
    assert data.hosts == {}
    tags = [c.kwargs.get("tag") for c in mock_client.list_monitors.await_args_list]
    assert tags[:2] == ["home-assistant", "prod"]
    mock_client.list_hosts.assert_not_called()
    mock_client.get_monitor_metrics.assert_awaited_once_with(
        tags=["home-assistant", "prod"]
    )
    # mon_api is in scope, so there is no extra problem monitor.
    assert data.problem_monitors == {}


async def test_scope_tags_problem_outside(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A down monitor outside the tags is kept as a problem monitor."""
    freezer.move_to(NOW)
    options = {**QUIET_OPTIONS, "monitor_scope": "tags", "monitor_tags": []}
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats={}), options=options)
    )
    data = entry.runtime_data.coordinator.data
    assert set(data.monitors) == {"mon_web", "mon_ssl"}
    assert set(data.problem_monitors) == {"mon_api"}


async def test_monitors_hidden(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Scope 'none' shows no monitors (and no hosts)."""
    freezer.move_to(NOW)
    options = {**QUIET_OPTIONS, "monitor_scope": "none", "show_monitors": False}
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats={}), options=options)
    )
    coordinator = entry.runtime_data.coordinator
    assert coordinator.show_monitors is False
    assert coordinator.show_hosts is False
    assert coordinator.data.monitors == {}
    assert set(coordinator.data.problem_monitors) == {"mon_api"}
    mock_client.list_hosts.assert_not_called()


async def test_too_many_monitors_issue(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
) -> None:
    """More than 200 monitors: show the first 200 and raise a repair issue."""
    freezer.move_to(NOW)
    many = [
        Monitor.from_api(
            {"id": f"m{n:03d}", "name": f"Monitor {n:03d}", "status": "up"}
        )
        for n in range(205)
    ]
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = many
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 205, "up": 205}
    )
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats={}), options=QUIET_OPTIONS)
    )
    data = entry.runtime_data.coordinator.data
    assert len(data.monitors) == 200
    assert data.monitors_truncated is True
    issue = issue_registry.async_get_issue(
        DOMAIN, f"too_many_monitors_{entry.entry_id}"
    )
    assert issue is not None
    assert issue.translation_placeholders == {
        "limit": "200",
        "total": "205",
        "organization": "Acme Home",
    }

    mock_client.list_monitors.return_value = many[:10]
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 10, "up": 10}
    )
    await poll(hass, freezer)
    assert (
        issue_registry.async_get_issue(DOMAIN, f"too_many_monitors_{entry.entry_id}")
        is None
    )


async def test_stale_devices_removed(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Monitors and hosts that disappear lose their devices."""
    entry_id = quiet_entry.entry_id
    assert device_registry.async_get_device_by_identifier(
        (DOMAIN, "monitor_mon_new"), entry_id
    )
    monitors = [m for m in make_monitors() if m.id != "mon_new"]
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = monitors
    mock_client.list_hosts.return_value = []
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 4, "up": 2, "down": 1, "paused": 1},
        hosts={"total": 0},
    )
    await poll(hass, freezer)
    assert (
        device_registry.async_get_device_by_identifier(
            (DOMAIN, "monitor_mon_new"), entry_id
        )
        is None
    )
    assert (
        device_registry.async_get_device_by_identifier(
            (DOMAIN, "host_host_1"), entry_id
        )
        is None
    )
    assert device_registry.async_get_device_by_identifier(
        (DOMAIN, "monitor_mon_web"), entry_id
    )
    coordinator = quiet_entry.runtime_data.coordinator
    assert "mon_new" not in coordinator.known_monitor_ids
    assert coordinator.known_host_ids == set()


async def test_devices_from_earlier_run_removed(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    device_registry: dr.DeviceRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Devices left from an earlier run are cleaned up on start."""
    freezer.move_to(NOW)
    entry = make_config_entry(data=entry_data(heartbeats={}), options=QUIET_OPTIONS)
    entry.add_to_hass(hass)
    for identifier in ("monitor_gone", "host_gone", "org_old"):
        device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(DOMAIN, identifier)}
        )
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("other", "monitor_x")}
    )
    await setup_entry(hass, entry)
    coordinator = entry.runtime_data.coordinator
    assert "gone" not in coordinator.known_monitor_ids
    assert "gone" not in coordinator.known_host_ids
    for identifier in ("monitor_gone", "host_gone"):
        assert (
            device_registry.async_get_device_by_identifier(
                (DOMAIN, identifier), entry.entry_id
            )
            is None
        )


async def test_stale_device_removal_uses_current_api(
    hass: HomeAssistant,
    quiet_entry: MockConfigEntry,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Removing stale devices must not use deprecated registry calls."""
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = make_monitors()[:1]
    mock_client.get_summary.return_value = make_summary(monitors={"total": 1})
    caplog.clear()
    await poll(hass, freezer)
    assert "deprecated" not in caplog.text
