"""Tests for the heartbeat manager: watches judged here, the home's report, restarts."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from typing import Any
from unittest.mock import ANY, AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.api import MaintenanceWindow, WatchForError
from custom_components.watchfor.const import (
    CONF_HOME,
    DOMAIN,
    SIGNAL_WATCHES_UPDATED,
)
from custom_components.watchfor.heartbeats import (
    async_delete_monitors,
    async_monitor_tags,
    monitor_name,
)
from custom_components.watchfor.home import (
    async_ensure_home_pinger,
    async_get_home_pinger,
    async_stop_home_pinger,
)
from custom_components.watchfor.home_report import MAX_CHECKS

from .conftest import (
    HOME_MONITOR,
    HOME_URL,
    NOW,
    WATCH_KEY,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    make_identity,
    setup_entry,
)

NO_PRESETS = {
    "alive": False,
    "backups": False,
    "device_health": False,
    "system_health": False,
}
LEAK_WATCH = {
    "id": "leak1",
    "name": "Leak",
    "target": {"entity_id": ["binary_sensor.leak"]},
    "condition": "state_is",
    "value": "on",
    "for_minutes": 0,
    "severity": "critical",
}


async def advance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float
) -> None:
    """Move time forward and run what became due."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def reports(mock_send_ping: AsyncMock) -> list[dict[str, Any]]:
    """Every home report sent (alive pings, which have no body, left out)."""
    return [
        json.loads(call.args[2])
        for call in mock_send_ping.await_args_list
        if call.args[2]
    ]


def alive_pings(mock_send_ping: AsyncMock) -> int:
    """How many alive pings (no body) went to the home."""
    return sum(1 for call in mock_send_ping.await_args_list if not call.args[2])


def checks(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """A report's checks by key."""
    return {c["key"]: c for c in report["checks"]}


@pytest.fixture
async def leak_entry(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> MockConfigEntry:
    """An entry with a single custom watch on a leak sensor (first report sent)."""
    freezer.move_to(NOW)
    hass.states.async_set("binary_sensor.leak", "off", {"friendly_name": "Leak"})
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(presets=NO_PRESETS, watches=[LEAK_WATCH])
        ),
    )
    await advance(hass, freezer, 5)
    return entry


# ------------------------------------------------------------ the home report


async def test_first_round(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_send_ping: AsyncMock,
) -> None:
    """Start: the home's alive ping, then one report with every watch's check."""
    assert alive_pings(mock_send_ping) == 1
    assert reports(mock_send_ping) == []
    await advance(hass, freezer, 5)
    (report,) = reports(mock_send_ping)
    assert mock_send_ping.await_args_list[-1].args[1] == HOME_URL
    found = checks(report)
    assert set(found) == {
        "backups",
        "devices_offline",
        "batteries_low",
        "batteries_critical",
        "system_health",
        WATCH_KEY,
    }
    assert found["backups"]["status"] == "problem"
    assert found[WATCH_KEY]["status"] == "ok"
    heartbeats = init_integration.runtime_data.heartbeats
    assert heartbeats.watches_payload()[0] == {
        "id": "alive",
        "name": "Home Assistant online",
        "kind": "preset",
        "state": "ok",
        "reason": None,
        # 0.7: WatchFor's rules for the home itself (it went silent).
        "check_names": [
            "Home Assistant unreachable",
            "Home Assistant: checks not reporting",
        ],
        "check_keys": ["alive"],
        "severity": "critical",
        "missing": [],
        "icon": "mdi:home-assistant",
        "icon_hint": "ha",
        "problems": 0,
        "items": [],
        "last_ping_at": ANY,
        "ping_every_s": 60,
        "alert_after_s": 300,
    }
    assert heartbeats.watches_payload()[0]["last_ping_at"] is not None
    # Other watches go in the home's report: every 10 minutes and on change.
    backups = heartbeats.watches_payload()[1]
    assert backups["ping_every_s"] == 600
    assert backups["alert_after_s"] is None
    assert backups["last_ping_at"] is not None
    assert backups["state"] == "failing"
    assert backups["check_names"] == ["Backups"]
    assert heartbeats.watches_payload()[-1]["kind"] == "custom"
    assert [w["icon_hint"] for w in heartbeats.watches_payload()] == [
        "ha",
        "backup",
        "devices",
        "system",
        "custom",
    ]
    assert hass.states.get("binary_sensor.watchfor_acme_home_backups").state == "on"
    assert hass.states.get("binary_sensor.watchfor_acme_home_freezer").state == "off"
    assert hass.states.get("binary_sensor.watchfor_acme_home_freezer").attributes[
        "reason"
    ] == ("1 watched, all OK")


async def test_alive_and_refresh(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_send_ping: AsyncMock,
) -> None:
    """The alive ping every minute; the whole home again every ten minutes."""
    await advance(hass, freezer, 5)
    mock_send_ping.reset_mock()
    for _ in range(10):
        await advance(hass, freezer, 60)
    assert alive_pings(mock_send_ping) == 10
    assert [r["mode"] for r in reports(mock_send_ping)] == ["refresh"]


async def test_change_goes_in_the_next_report(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    leak_entry: MockConfigEntry,
    mock_send_ping: AsyncMock,
) -> None:
    """A change is judged after 3 s and goes in a change report."""
    assert checks(reports(mock_send_ping)[-1])["watch_leak1"]["status"] == "ok"
    mock_send_ping.reset_mock()
    hass.states.async_set("binary_sensor.leak", "on", {"friendly_name": "Leak"})
    hass.states.async_set("binary_sensor.leak", "on", {"friendly_name": "Leak", "x": 1})
    await hass.async_block_till_done()
    await advance(hass, freezer, 3)
    await advance(hass, freezer, 5)
    (report,) = reports(mock_send_ping)
    assert report["mode"] == "change"
    assert checks(report)["watch_leak1"]["status"] == "problem"
    assert hass.states.get("binary_sensor.watchfor_acme_home_leak").state == "on"

    mock_send_ping.reset_mock()
    hass.states.async_set("binary_sensor.leak", "off", {"friendly_name": "Leak"})
    await advance(hass, freezer, 3)
    await advance(hass, freezer, 5)
    assert checks(reports(mock_send_ping)[-1])["watch_leak1"]["status"] == "ok"


async def test_watches_over_the_limit_are_judged_not_sent(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Beyond the home's 64 checks a watch is judged here, never reported."""
    freezer.move_to(NOW)
    hass.states.async_set("binary_sensor.door", "on", {"friendly_name": "Door"})
    watches = [
        {
            **LEAK_WATCH,
            "id": f"w{n}",
            "name": f"Door {n}",
            "target": {"entity_id": ["binary_sensor.door"]},
        }
        for n in range(MAX_CHECKS + 2)
    ]
    entry = await setup_entry(
        hass,
        make_config_entry(options=entry_options(presets=NO_PRESETS, watches=watches)),
    )
    await advance(hass, freezer, 5)
    heartbeats = entry.runtime_data.heartbeats
    last = f"watch_w{MAX_CHECKS + 1}"
    assert heartbeats.runners[last].state == "failing"
    assert heartbeats.home.covers(last) is False
    assert last not in heartbeats.home._latest
    (report,) = reports(mock_send_ping)
    assert len(report["checks"]) == MAX_CHECKS
    assert last not in checks(report)
    assert heartbeats.home.over_limit() == [
        f"Door {MAX_CHECKS}",
        f"Door {MAX_CHECKS + 1}",
    ]


async def test_ping_facts_without_a_home(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Nothing to report to: no "last told" and no cadence on any watch."""
    data = entry_data()
    data.pop(CONF_HOME)
    mock_client.create_home.side_effect = WatchForError("nope", status=500)
    entry = await setup_entry(hass, make_config_entry(data=data))
    payload = entry.runtime_data.heartbeats.watches_payload()
    assert {
        (w["last_ping_at"], w["ping_every_s"], w["alert_after_s"]) for w in payload
    } == {(None, None, None)}
    assert "check_names" not in payload[1]


async def test_read_only_registers_nothing(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A read-only key never registers a home; the watches are judged here."""
    mock_client.get_me.return_value = make_identity(scope="read")
    data = entry_data()
    data.pop(CONF_HOME)
    entry = await setup_entry(hass, make_config_entry(data=data))
    mock_client.create_home.assert_not_called()
    assert entry.runtime_data.heartbeats.runners["backups"].state == "failing"
    mock_send_ping.assert_not_called()


async def test_waits_for_start(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """The alive ping starts at once; the watches wait for 'started'."""
    hass.set_state(CoreState.starting)
    entry = await setup_entry(hass, make_config_entry())
    assert alive_pings(mock_send_ping) == 1
    assert entry.runtime_data.heartbeats.runners["backups"].result is None
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.heartbeats.runners["backups"].result is not None
    await advance(hass, freezer, 5)
    assert len(reports(mock_send_ping)) == 1


async def test_reload_after_startup_logs_no_listener_error(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Set up while starting, start, reload, stop: no stale listener removal."""
    hass.set_state(CoreState.starting)
    entry = await setup_entry(hass, make_config_entry())
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "Unable to remove unknown job listener" not in caplog.text


async def test_tasks_after_stop_are_dropped(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Once stopped, no new background work starts."""
    manager = init_integration.runtime_data.heartbeats
    manager.async_stop()

    async def work() -> None:
        raise AssertionError("must not run")

    manager._background(work(), "test")
    await hass.async_block_till_done(wait_background_tasks=True)


# --------------------------------------------------------- planned restarts


async def test_stop_opens_restart_window(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A clean stop silences the home and its outside checks for the grace."""
    hass.config_entries.async_update_entry(
        init_integration,
        data={**init_integration.data, "outside_monitors": ["out_http"]},
    )
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    mock_client.create_maintenance_window.assert_awaited_once()
    call = mock_client.create_maintenance_window.await_args
    assert call.args == ("test home · Home Assistant restart",)
    assert call.kwargs["duration_minutes"] == 15
    assert call.kwargs["exclude_from_sla"] is True
    assert call.kwargs["monitor_ids"] == [HOME_MONITOR, "out_http"]
    # Stopping: no more reports, no evaluations.
    mock_send_ping.reset_mock()
    hass.states.async_set("sensor.freezer_temperature", "5")
    await advance(hass, freezer, 60)
    assert reports(mock_send_ping) == []


async def test_stop_window_home_only(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Read + this home only: the window covers the home's monitor alone."""
    mock_client.get_me.return_value = make_identity(scope="homes:own")
    entry = await setup_entry(
        hass,
        make_config_entry(data=entry_data(outside_monitors=["out_http"])),
    )
    assert entry.runtime_data.heartbeats.home_only is True
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    call = mock_client.create_maintenance_window.await_args
    assert call.kwargs["monitor_ids"] == [HOME_MONITOR]


async def test_stop_without_anything_to_cover(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """No home and no outside checks: no window is opened (or cleaned up)."""
    data = entry_data()
    data.pop(CONF_HOME)
    mock_client.create_home.side_effect = WatchForError("nope", status=500)
    entry = await setup_entry(hass, make_config_entry(data=data))
    await entry.runtime_data.heartbeats._cleanup_restart_windows()
    assert all(
        "state" not in call.kwargs
        for call in mock_client.list_maintenance_windows.await_args_list
    )
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    mock_client.create_maintenance_window.assert_not_called()


@pytest.mark.parametrize("error", [WatchForError("nope"), TimeoutError()])
async def test_stop_window_errors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    error: Exception,
) -> None:
    """A failing restart window never blocks the shutdown."""
    mock_client.create_maintenance_window.side_effect = error
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    mock_client.create_maintenance_window.assert_awaited_once()


async def test_stop_read_only(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A read-only key cannot open a window."""
    mock_client.get_me.return_value = make_identity(scope="read")
    await setup_entry(hass, make_config_entry())
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    mock_client.create_maintenance_window.assert_not_called()


def _window(window_id: str, name: str, monitor_ids: list[str]) -> MaintenanceWindow:
    return MaintenanceWindow.from_api(
        {"id": window_id, "name": name, "state": "active", "monitor_ids": monitor_ids}
    )


async def test_restart_window_cleanup(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Once Home Assistant is back our restart window is removed (only ours).

    0.7.1: at the home's first alive ping that got through (here at once),
    never again at the 90 s timer.
    """
    name = "test home · Home Assistant restart"
    mock_client.list_maintenance_windows.return_value = [
        _window("mine", name, [HOME_MONITOR]),
        _window("foreign", name, [HOME_MONITOR, "someone_else"]),
        _window("other", "Router", [HOME_MONITOR]),
    ]
    await setup_entry(hass, make_config_entry())
    mock_client.list_maintenance_windows.assert_any_await(state="active", max_items=50)
    mock_client.delete_maintenance_window.assert_awaited_once_with("mine")
    await advance(hass, freezer, 91)
    mock_client.delete_maintenance_window.assert_awaited_once_with("mine")


async def test_restart_window_cleanup_errors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """Cleanup failures are ignored."""
    mock_client.list_maintenance_windows.side_effect = WatchForError("nope")
    await advance(hass, freezer, 91)
    mock_client.delete_maintenance_window.assert_not_called()


async def test_restart_window_cleanup_read_only(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A read-only key does not look for windows."""
    mock_client.get_me.return_value = make_identity(scope="read")
    entry = await setup_entry(hass, make_config_entry())
    await entry.runtime_data.heartbeats._cleanup_restart_windows()
    assert all(
        call.kwargs.get("state") != "active"
        for call in mock_client.list_maintenance_windows.await_args_list
    )


async def test_unload_cancels_restart_cleanup(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """After unload nothing of the entry keeps running."""
    assert await hass.config_entries.async_unload(init_integration.entry_id)
    mock_client.list_maintenance_windows.reset_mock()
    await advance(hass, freezer, 91)
    mock_client.list_maintenance_windows.assert_not_called()


# -------------------------------------------------------------- occurrences

EVENT_WATCH = {
    "id": "ev1",
    "name": "Backup done",
    "target": {},
    "condition": "happens_by",
    "trigger": "event",
    "event_type": "backup_done",
}


async def test_happens_by_occurrences(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """'Happens by' watches count the event, at most once a minute."""
    freezer.move_to(NOW)
    watch = {**EVENT_WATCH, "deadline": "06:00"}
    entry = await setup_entry(
        hass,
        make_config_entry(options=entry_options(presets=NO_PRESETS, watches=[watch])),
    )
    await advance(hass, freezer, 5)
    runner = entry.runtime_data.heartbeats.runners["watch_ev1"]
    assert runner.state == "unknown"
    mock_send_ping.reset_mock()
    hass.bus.async_fire("backup_done")
    hass.bus.async_fire("backup_done")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert runner.state == "ok"
    first = runner.last_occurrence
    await advance(hass, freezer, 5)
    (report,) = reports(mock_send_ping)
    assert checks(report)["watch_ev1"]["status"] == "ok"
    # A schedule has no cadence: the card shows the last report only.
    facts = entry.runtime_data.heartbeats.watches_payload()[0]
    assert facts["last_ping_at"] is not None
    assert (facts["ping_every_s"], facts["alert_after_s"]) == (None, None)
    await advance(hass, freezer, 61)
    hass.bus.async_fire("backup_done")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert runner.last_occurrence is not None
    assert runner.last_occurrence > first  # type: ignore[operator]


def _watch_entity(hass: HomeAssistant, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"org_acme_watch_{key}"
    )


async def test_watch_entities_exist_after_setup(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Every watch has its binary sensor right after setup."""
    presets = {**NO_PRESETS, "alive": True}
    await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(presets=presets, watches=[EVENT_WATCH])
        ),
    )
    assert _watch_entity(hass, "alive") is not None
    assert _watch_entity(hass, "watch_ev1") is not None


async def test_occurrence_updates_watch_entity(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """The watch's binary sensor shows OK once the event happened."""
    freezer.move_to(NOW)
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(presets=NO_PRESETS, watches=[EVENT_WATCH])
        ),
    )
    # Make sure the entity exists.
    async_dispatcher_send(hass, SIGNAL_WATCHES_UPDATED.format(entry.entry_id))
    await hass.async_block_till_done()
    entity_id = _watch_entity(hass, "watch_ev1")
    assert entity_id is not None
    assert hass.states.get(entity_id).state == "unknown"
    hass.bus.async_fire("backup_done")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(entity_id).state == "off"


# ---------------------------------------------------------------- removing


async def test_delete_monitors(mock_client: MockClient) -> None:
    """Every given monitor is deleted (or paused); failures are skipped."""
    mock_client.delete_monitor.side_effect = [WatchForError("gone"), None]
    await async_delete_monitors(_client(), ["m1", "m2"], pause_only=False)
    assert [c.args for c in mock_client.delete_monitor.await_args_list] == [
        ("m1",),
        ("m2",),
    ]
    await async_delete_monitors(_client(), ["m3"], pause_only=True)
    mock_client.pause_monitor.assert_awaited_once_with("m3")


async def test_monitor_tags_and_names(hass: HomeAssistant) -> None:
    """The from-outside checks: tagged as this install's, named after the home."""
    tags = await async_monitor_tags(
        hass, entry_options(extra_tags=["Cabin", "cabin", " ", "home-assistant"])
    )
    assert tags[0] == "home-assistant"
    assert tags[1].startswith("ha-")
    assert tags[2:] == ["cabin"]
    assert monitor_name(hass, "Website") == "test home · Website"
    assert (
        monitor_name(hass, "Website", entry_options(private_mode=True))
        == "Home · Website"
    )


def _client() -> Any:
    """A real client object (its network methods are patched by mock_client)."""
    from custom_components.watchfor.api import WatchForClient  # noqa: PLC0415

    return WatchForClient(AsyncMock(), "wf_live_x")


async def test_home_pinger_cancels_ping_in_flight(
    hass: HomeAssistant, mock_send_ping: AsyncMock
) -> None:
    """Stopping cancels an alive ping that is still being sent."""
    gate = asyncio.Event()

    async def slow(*args: Any, **kwargs: Any) -> None:
        await gate.wait()

    mock_send_ping.side_effect = slow
    entry = make_config_entry()
    entry.add_to_hass(hass)
    async_ensure_home_pinger(hass, entry)
    await asyncio.sleep(0)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    task = pinger._task
    assert task is not None
    assert not task.done()
    async_stop_home_pinger(hass, entry.entry_id)
    await asyncio.sleep(0)
    assert task.cancelled()
