"""Tests for heartbeats: Home Assistant → WatchFor pings and planned restarts."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from typing import Any
from unittest.mock import ANY, AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.components.repairs import (
    process_repair_fix_flow,
    start_repair_fix_flow,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.watchfor.api import (
    AlertRule,
    MaintenanceWindow,
    Monitor,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForRateLimitError,
)
from custom_components.watchfor.const import (
    CONF_HEARTBEATS,
    DOMAIN,
    SIGNAL_WATCHES_UPDATED,
)
from custom_components.watchfor.heartbeats import (
    async_create_heartbeat,
    async_delete_entry_monitors,
    async_ensure_alive_pinger,
    async_get_alive_pinger,
    async_stop_alive_pinger,
    async_update_heartbeat,
)
from custom_components.watchfor.watches import WatchSpec

from .conftest import (
    HEARTBEATS,
    NOW,
    PING_BASE,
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
LEAK_REF = {
    "monitor_id": "hb_leak",
    "ping_url": f"{PING_BASE}leak-secret",
    "name": "Home · Leak",
}


async def advance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float
) -> None:
    """Move time forward and run what became due."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def _summary(body: str | None) -> str | None:
    """The summary line of a structured report (or the plain body)."""
    if body and body.startswith("{"):
        return str(json.loads(body)["summary"])
    return body


def pings(mock_send_ping: AsyncMock) -> list[tuple[str, str, str | None]]:
    """(url, signal, summary) of every ping sent."""
    return [
        (call.args[1].removeprefix(PING_BASE), call.args[2], _summary(call.args[3]))
        for call in mock_send_ping.await_args_list
    ]


@pytest.fixture
async def leak_entry(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> MockConfigEntry:
    """An entry with a single custom watch on a leak sensor."""
    freezer.move_to(NOW)
    hass.states.async_set("binary_sensor.leak", "off", {"friendly_name": "Leak"})
    return await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats={"watch_leak1": dict(LEAK_REF)}),
            options=entry_options(presets=NO_PRESETS, watches=[LEAK_WATCH]),
        ),
    )


# -------------------------------------------------------------------- pings


async def test_first_round(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_send_ping: AsyncMock
) -> None:
    """Start: the online ping and one result per watch."""
    assert pings(mock_send_ping) == [
        ("secret-token-alive", "success", None),
        (
            "secret-token-backups",
            "fail",
            "Automatic backups are not set up in Home Assistant",
        ),
        (
            "secret-token-device_health",
            "success",
            "0 devices online, no low batteries",
        ),
        (
            "secret-token-system_health",
            "success",
            "No pending updates, repairs or failing integrations",
        ),
        (f"secret-token-{WATCH_KEY}", "success", "1 watched, all OK"),
    ]
    heartbeats = init_integration.runtime_data.heartbeats
    # Four watch pings; the online ping is counted by the AlivePinger.
    assert heartbeats.pings_sent == 4
    pinger = async_get_alive_pinger(hass, init_integration.entry_id)
    assert pinger is not None
    assert pinger.pings_sent == 1
    assert heartbeats.watches_payload()[0] == {
        "id": "alive",
        "name": "Home Assistant online",
        "kind": "preset",
        "state": "ok",
        "reason": None,
        "monitor_id": "hb_alive",
        "severity": "critical",
        "missing": [],
        "ok_reported_at": None,
        "icon": "mdi:home-assistant",
        "icon_hint": "ha",
        "problems": 0,
        "items": [],
        "last_ping_at": ANY,
        "ping_every_s": 60,
        "alert_after_s": 300,
        "sensor_groups": None,
    }
    assert heartbeats.watches_payload()[0]["last_ping_at"] is not None
    # Other watches report every 10 minutes and alert on problems, not silence.
    assert heartbeats.watches_payload()[1]["ping_every_s"] == 600
    assert heartbeats.watches_payload()[1]["alert_after_s"] is None
    assert heartbeats.watches_payload()[1]["state"] == "failing"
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


async def test_alive_and_keepalive(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_send_ping: AsyncMock,
) -> None:
    """Online pings every minute; other watches only every ten minutes."""
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 60)
    assert pings(mock_send_ping) == [("secret-token-alive", "success", None)]
    for _ in range(9):
        await advance(hass, freezer, 60)
    sent = pings(mock_send_ping)
    assert sum(1 for p in sent if p[0] == "secret-token-alive") == 10
    assert {p[0] for p in sent} == {f"secret-token-{k}" for k in HEARTBEATS}


async def test_change_is_debounced_and_spaced(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    leak_entry: MockConfigEntry,
    mock_send_ping: AsyncMock,
) -> None:
    """A change pings after 3 s, but never twice within 10 s."""
    assert pings(mock_send_ping) == [("leak-secret", "success", "1 watched, all OK")]
    mock_send_ping.reset_mock()
    hass.states.async_set("binary_sensor.leak", "on", {"friendly_name": "Leak"})
    hass.states.async_set("binary_sensor.leak", "on", {"friendly_name": "Leak", "x": 1})
    await hass.async_block_till_done()
    await advance(hass, freezer, 3)
    # 3 s after the last ping: wait until 10 s have passed.
    assert pings(mock_send_ping) == []
    await advance(hass, freezer, 7)
    assert pings(mock_send_ping) == [("leak-secret", "fail", "Problems (1): Leak: On")]
    assert hass.states.get("binary_sensor.watchfor_acme_home_leak").state == "on"

    mock_send_ping.reset_mock()
    hass.states.async_set("binary_sensor.leak", "off", {"friendly_name": "Leak"})
    await advance(hass, freezer, 15)
    assert pings(mock_send_ping) == [("leak-secret", "success", "1 watched, all OK")]


async def test_reason_change_while_failing(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A new reason while failing is sent again (at most once a minute)."""
    freezer.move_to(NOW)
    watch = {
        **LEAK_WATCH,
        "target": {"entity_id": ["binary_sensor.a", "binary_sensor.b"]},
    }
    hass.states.async_set("binary_sensor.a", "on", {"friendly_name": "A"})
    hass.states.async_set("binary_sensor.b", "off", {"friendly_name": "B"})
    await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats={"watch_leak1": dict(LEAK_REF)}),
            options=entry_options(presets=NO_PRESETS, watches=[watch]),
        ),
    )
    assert pings(mock_send_ping) == [("leak-secret", "fail", "Problems (1): A: On")]
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 30)
    hass.states.async_set("binary_sensor.b", "on", {"friendly_name": "B"})
    await advance(hass, freezer, 3)
    # Less than a minute since the last fail ping: no new ping yet.
    assert pings(mock_send_ping) == []
    await advance(hass, freezer, 30)
    assert pings(mock_send_ping) == [
        ("leak-secret", "fail", "Problems (2): A: On, B: On")
    ]


@pytest.mark.parametrize(
    ("error", "last_error"),
    [
        (WatchForRateLimitError("slow"), "rate_limited"),
        (WatchForConnectionError("offline"), "connection"),
        (WatchForError("teapot", status=418), "418"),
        (WatchForError("bad", status=400, code="invalid"), "invalid"),
    ],
)
async def test_ping_errors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    leak_entry: MockConfigEntry,
    mock_send_ping: AsyncMock,
    error: Exception,
    last_error: str,
) -> None:
    """Failed pings are remembered and retried on the next change."""
    runner = leak_entry.runtime_data.heartbeats.runners["watch_leak1"]
    mock_send_ping.side_effect = error
    hass.states.async_set("binary_sensor.leak", "on")
    await advance(hass, freezer, 15)
    assert runner.last_error == last_error
    assert runner.sent_ok is True
    assert runner.missing is False

    mock_send_ping.side_effect = None
    await advance(hass, freezer, 60)
    assert runner.sent_ok is False
    assert runner.last_error is None


async def test_deleted_monitor_and_repair(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    issue_registry: ir.IssueRegistry,
    hass_client: ClientSessionGenerator,
) -> None:
    """A 404 stops pinging, raises a fixable issue; the fix re-creates it."""
    entry = init_integration
    pinger = async_get_alive_pinger(hass, entry.entry_id)
    assert pinger is not None
    mock_send_ping.side_effect = WatchForError("gone", status=404, code="not_found")
    await advance(hass, freezer, 60)
    assert pinger.missing is True
    issue_id = f"heartbeat_missing_{entry.entry_id}_alive"
    issue = issue_registry.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.is_fixable is True
    assert issue.translation_placeholders == {"watch": "Home Assistant online"}

    # A missing monitor is not pinged any more.
    mock_send_ping.reset_mock()
    mock_send_ping.side_effect = None
    await advance(hass, freezer, 60)
    assert ("secret-token-alive", "success", None) not in pings(mock_send_ping)

    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await start_repair_fix_flow(client, DOMAIN, issue_id)
    assert flow["type"] == "form"
    assert flow["step_id"] == "confirm"
    assert flow["description_placeholders"] == {"watch": "Home Assistant online"}
    mock_client.create_heartbeat.reset_mock()
    result = await process_repair_fix_flow(client, flow["flow_id"])
    assert result["type"] == "create_entry"
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_client.create_heartbeat.assert_awaited_once()
    assert entry.data[CONF_HEARTBEATS]["alive"]["monitor_id"].startswith("new_")


async def test_watch_monitor_deleted(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_send_ping: AsyncMock,
    issue_registry: ir.IssueRegistry,
) -> None:
    """A watch whose monitor is gone stops pinging and raises a repair."""
    runner = init_integration.runtime_data.heartbeats.runners["system_health"]

    async def ping(session: Any, url: str, *args: Any, **kwargs: Any) -> None:
        if url.endswith("system_health"):
            raise WatchForError("gone", status=404, code="not_found")

    mock_send_ping.side_effect = ping
    hass.states.async_set("update.core", "on", {"title": "Core"})
    await advance(hass, freezer, 15 * 24 * 3600)
    assert runner.missing is True
    assert issue_registry.async_get_issue(
        DOMAIN, f"heartbeat_missing_{init_integration.entry_id}_system_health"
    )
    mock_send_ping.reset_mock()
    await init_integration.runtime_data.heartbeats._evaluate_and_ping(
        runner, force=True
    )
    assert all(
        not call.args[1].endswith("system_health")
        for call in mock_send_ping.await_args_list
    )


async def test_alive_pinger_lifecycle(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_send_ping: AsyncMock,
) -> None:
    """The online pinger follows the URL, the preset and the entry."""
    entry = init_integration
    first = async_get_alive_pinger(hass, entry.entry_id)
    assert first is not None
    # Same URL: kept.
    async_ensure_alive_pinger(hass, entry)
    assert async_get_alive_pinger(hass, entry.entry_id) is first
    # New URL (re-created monitor): restarted.
    heartbeats = dict(entry.data[CONF_HEARTBEATS])
    heartbeats["alive"] = {**heartbeats["alive"], "ping_url": f"{PING_BASE}fresh"}
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_HEARTBEATS: heartbeats}
    )
    async_ensure_alive_pinger(hass, entry)
    second = async_get_alive_pinger(hass, entry.entry_id)
    assert second is not None
    assert second is not first
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ("fresh", "success", None) in pings(mock_send_ping)
    # A missing monitor is not pinged.
    second.missing = True
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 60)
    assert ("fresh", "success", None) not in pings(mock_send_ping)
    # Disabled entry: the pinger stops itself on its next tick.
    second.missing = False
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "presets": {"alive": True}}
    )
    await hass.config_entries.async_set_disabled_by(
        entry.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()
    assert async_get_alive_pinger(hass, entry.entry_id) is None


async def test_alive_pinger_stops_when_entry_vanishes(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, mock_send_ping: AsyncMock
) -> None:
    """A pinger whose entry is gone (or disabled) stops itself."""
    entry = make_config_entry()
    entry.add_to_hass(hass)
    async_ensure_alive_pinger(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert async_get_alive_pinger(hass, entry.entry_id) is not None
    await hass.config_entries.async_remove(entry.entry_id)
    assert async_get_alive_pinger(hass, entry.entry_id) is None
    # Without the remove hook (e.g. disabled while failed): the tick stops it.
    other = make_config_entry()
    other.add_to_hass(hass)
    async_ensure_alive_pinger(hass, other)
    object.__setattr__(other, "disabled_by", ConfigEntryDisabler.USER)
    await advance(hass, freezer, 60)
    assert async_get_alive_pinger(hass, other.entry_id) is None
    # Preset switched off: no pinger.
    third = make_config_entry(options=entry_options(presets={"alive": False}))
    third.add_to_hass(hass)
    async_ensure_alive_pinger(hass, third)
    assert async_get_alive_pinger(hass, third.entry_id) is None


async def test_repair_of_custom_watch(
    hass: HomeAssistant,
    leak_entry: MockConfigEntry,
    mock_client: MockClient,
    hass_client: ClientSessionGenerator,
) -> None:
    """Re-creating a custom watch's monitor keeps its rule."""
    leak_entry.runtime_data.heartbeats._issue_missing(
        leak_entry.runtime_data.heartbeats.runners["watch_leak1"]
    )
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    issue_id = f"heartbeat_missing_{leak_entry.entry_id}_watch_leak1"
    flow = await start_repair_fix_flow(client, DOMAIN, issue_id)
    # 0.5.0: a watch's monitor: create it again, or remove the watch.
    assert flow["type"] == "menu"
    assert flow["menu_options"] == ["confirm", "remove_watch"]
    mock_client.create_heartbeat.reset_mock()
    await process_repair_fix_flow(client, flow["flow_id"], {"next_step_id": "confirm"})
    await process_repair_fix_flow(client, flow["flow_id"])
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.create_heartbeat.await_args.args[0].endswith("· Leak")
    assert "Leak" in mock_client.create_heartbeat.await_args.kwargs["description"]


@pytest.mark.parametrize("loaded", [True, False])
async def test_repair_failures(
    hass: HomeAssistant,
    leak_entry: MockConfigEntry,
    mock_client: MockClient,
    hass_client: ClientSessionGenerator,
    loaded: bool,
) -> None:
    """The fix aborts when WatchFor refuses or the entry is not loaded."""
    heartbeats = leak_entry.runtime_data.heartbeats
    heartbeats._issue_missing(heartbeats.runners["watch_leak1"])
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    issue_id = f"heartbeat_missing_{leak_entry.entry_id}_watch_leak1"
    flow = await start_repair_fix_flow(client, DOMAIN, issue_id)
    if loaded:
        mock_client.create_heartbeat.side_effect = WatchForError("Plan limit")
        expected = "Plan limit"
    else:
        await hass.config_entries.async_unload(leak_entry.entry_id)
        expected = "not loaded"
    await process_repair_fix_flow(client, flow["flow_id"], {"next_step_id": "confirm"})
    result = await process_repair_fix_flow(client, flow["flow_id"])
    assert result["type"] == "abort"
    assert result["reason"] == "failed"
    assert result["description_placeholders"] == {"error": expected}


async def test_repair_flow_factory_defaults(hass: HomeAssistant) -> None:
    """The fix flow tolerates missing issue data."""
    from custom_components.watchfor.repairs import (  # noqa: PLC0415
        RecreateHeartbeatFlow,
        async_create_fix_flow,
    )

    flow = await async_create_fix_flow(hass, "x", None)
    assert isinstance(flow, RecreateHeartbeatFlow)
    assert (flow.entry_id, flow.key, flow.watch) == ("None", "None", "None")
    flow = await async_create_fix_flow(hass, "x", {"entry_id": "e", "key": "k"})
    assert flow.watch == "k"


# ------------------------------------------------------------- provisioning


async def test_provision_missing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    issue_registry: ir.IssueRegistry,
) -> None:
    """Enabled watches without a monitor get one at start."""
    heartbeats = {k: v for k, v in HEARTBEATS.items() if k not in ("backups",)}
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats=heartbeats))
    )
    assert "backups" in entry.data[CONF_HEARTBEATS]
    assert "backups" in entry.runtime_data.heartbeats.runners
    mock_client.create_heartbeat.assert_awaited_once()
    assert (
        issue_registry.async_get_issue(DOMAIN, f"heartbeat_failed_{entry.entry_id}")
        is None
    )


@pytest.mark.parametrize(
    ("error", "translation_key", "attempts"),
    [
        (WatchForForbiddenError("Plan limit reached"), "plan_limit", 1),
        (WatchForForbiddenError("read-only key"), "heartbeat_failed", 1),
        (WatchForError("server error"), "heartbeat_failed", 2),
    ],
)
async def test_provision_failures(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    issue_registry: ir.IssueRegistry,
    error: Exception,
    translation_key: str,
    attempts: int,
) -> None:
    """Refusals raise a repair issue; a refusal stops further attempts."""
    mock_client.create_heartbeat.side_effect = error
    heartbeats = {
        k: v for k, v in HEARTBEATS.items() if k not in ("backups", "system_health")
    }
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(heartbeats=heartbeats))
    )
    assert mock_client.create_heartbeat.await_count == attempts
    issue = issue_registry.async_get_issue(DOMAIN, f"heartbeat_failed_{entry.entry_id}")
    assert issue is not None
    assert issue.translation_key == translation_key
    assert issue.translation_placeholders["organization"] == "Acme Home"
    assert "backups" not in entry.runtime_data.heartbeats.runners


async def test_read_only_creates_nothing(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A read-only key never creates monitors."""
    mock_client.get_me.return_value = make_identity(scope="read")
    entry = await setup_entry(hass, make_config_entry(data=entry_data(heartbeats={})))
    mock_client.create_heartbeat.assert_not_called()
    assert entry.runtime_data.heartbeats.runners == {}
    mock_send_ping.assert_not_called()


async def test_waits_for_start(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """The online ping starts at once; the watches wait for 'started'."""
    hass.set_state(CoreState.starting)
    await setup_entry(hass, make_config_entry())
    assert pings(mock_send_ping) == [("secret-token-alive", "success", None)]
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_send_ping.await_count == 5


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
    """A clean stop silences alerts for the restart grace period."""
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
    assert sorted(call.kwargs["monitor_ids"]) == sorted(
        [ref["monitor_id"] for ref in HEARTBEATS.values()] + ["out_http"]
    )
    # Stopping: no more pings, no evaluations.
    mock_send_ping.reset_mock()
    hass.states.async_set("sensor.freezer_temperature", "5")
    await advance(hass, freezer, 60)
    mock_send_ping.assert_not_called()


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
    init_integration: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """Once pings flow again our restart window is removed (only ours)."""
    name = "test home · Home Assistant restart"
    mock_client.list_maintenance_windows.return_value = [
        _window("mine", name, ["hb_alive", "hb_backups"]),
        _window("foreign", name, ["hb_alive", "someone_else"]),
        _window("other", "Router", ["hb_alive"]),
    ]
    await advance(hass, freezer, 91)
    mock_client.list_maintenance_windows.assert_any_await(state="active", max_items=50)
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


async def test_happens_by_occurrences(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """'Happens by' watches ping on the event, at most once a minute."""
    freezer.move_to(NOW)
    watch = {
        "id": "ev1",
        "name": "Backup done",
        "target": {},
        "condition": "happens_by",
        "trigger": "event",
        "event_type": "backup_done",
        "deadline": "06:00",
    }
    ref = {"monitor_id": "hb_ev", "ping_url": f"{PING_BASE}ev-secret", "name": "x"}
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats={"watch_ev1": ref}),
            options=entry_options(presets=NO_PRESETS, watches=[watch]),
        ),
    )
    # No keepalive: the schedule itself is the heartbeat. One /start arms it
    # (WatchFor only expects pings after the first one; /start is no check-in).
    assert pings(mock_send_ping) == [("ev-secret", "start", None)]
    mock_send_ping.reset_mock()
    runner = entry.runtime_data.heartbeats.runners["watch_ev1"]
    assert runner.state == "unknown"
    hass.bus.async_fire("backup_done")
    hass.bus.async_fire("backup_done")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert pings(mock_send_ping) == [("ev-secret", "success", "Happened: backup_done")]
    assert runner.state == "ok"
    # A schedule has no keepalive: the card shows the last check-in only.
    facts = entry.runtime_data.heartbeats.watches_payload()[0]
    assert facts["last_ping_at"] is not None
    assert (facts["ping_every_s"], facts["alert_after_s"]) == (None, None)
    await advance(hass, freezer, 61)
    hass.bus.async_fire("backup_done")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(pings(mock_send_ping)) == 2


async def test_happens_by_integration_change_is_ignored(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Re-resolving an integration target of a schedule sends no ping."""
    freezer.move_to(NOW)
    watch = {
        "id": "int1",
        "name": "Any Zigbee change",
        "target": {},
        "integration": "zha",
        "condition": "happens_by",
    }
    ref = {"monitor_id": "hb_i", "ping_url": f"{PING_BASE}int-secret", "name": "x"}
    await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats={"watch_int1": ref}),
            options=entry_options(presets=NO_PRESETS, watches=[watch]),
        ),
    )
    await advance(hass, freezer, 5)
    assert pings(mock_send_ping) == [("int-secret", "start", None)]


async def test_happens_by_arming_errors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A failed arming ping is remembered; a deleted monitor is not armed."""
    freezer.move_to(NOW)
    watch = {
        "id": "arm1",
        "name": "Bins out",
        "target": {},
        "condition": "happens_by",
        "trigger": "event",
        "event_type": "bins_out",
    }
    ref = {"monitor_id": "hb_a", "ping_url": f"{PING_BASE}arm-secret", "name": "x"}
    mock_send_ping.side_effect = WatchForError("gone", status=404, code="not_found")
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats={"watch_arm1": ref}),
            options=entry_options(presets=NO_PRESETS, watches=[watch]),
        ),
    )
    runner = entry.runtime_data.heartbeats.runners["watch_arm1"]
    assert runner.last_error == "not_found"
    runner.missing = True
    mock_send_ping.reset_mock()
    await entry.runtime_data.heartbeats._arm(runner)
    mock_send_ping.assert_not_called()


# ---------------------------------------------------------------- creating


async def test_create_heartbeat_variants(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Presets, watches and schedules get the right heartbeat and rules."""
    options = entry_options(silence_minutes=10, extra_tags=["Cabin", "cabin", " "])
    ref = await async_create_heartbeat(hass, _client(), options, key="alive")
    assert ref["name"] == "test home · Home Assistant online"
    kwargs = mock_client.create_heartbeat.await_args.kwargs
    assert kwargs["period_seconds"] == 60
    assert kwargs["grace_seconds"] == 540
    assert kwargs["tags"][0] == "home-assistant"
    assert kwargs["tags"][2:] == ["cabin"]
    # The online monitor keeps the default rules.
    mock_client.list_alert_rules.assert_not_called()

    spec = WatchSpec.from_dict({**LEAK_WATCH, "severity": "critical"})
    await async_create_heartbeat(hass, _client(), options, key=spec.key, spec=spec)
    kwargs = mock_client.create_heartbeat.await_args.kwargs
    assert kwargs["period_seconds"] == 600
    assert kwargs["grace_seconds"] == 3600
    assert kwargs["description"].startswith("Created by Home Assistant")
    updates = [c.args[1:] for c in mock_client.update_alert_rule.await_args_list]
    assert updates == [
        ("r_missed", {"enabled": False}),
        ("r_failed", {"severity": "critical"}),
    ]

    schedule = WatchSpec.from_dict(
        {"id": "s", "name": "Morning", "condition": "happens_by", "deadline": "7:5"}
    )
    mock_client.list_alert_rules.reset_mock()
    await async_create_heartbeat(
        hass, _client(), options, key=schedule.key, spec=schedule
    )
    kwargs = mock_client.create_heartbeat.await_args.kwargs
    assert kwargs["cron_expression"] == "5 7 * * *"
    assert kwargs["grace_seconds"] == 60
    assert kwargs["timezone"] == str(hass.config.time_zone)
    mock_client.list_alert_rules.assert_not_called()


async def test_update_heartbeat_reconciles_rules(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Editing changes schedule and rules both ways, keeping the monitor."""
    ref = {"monitor_id": "hb_e", "ping_url": f"{PING_BASE}e", "name": "old"}
    plain = WatchSpec.from_dict({**LEAK_WATCH, "severity": "warning"})
    new_ref = await async_update_heartbeat(
        hass, _client(), entry_options(), key=plain.key, spec=plain, ref=ref
    )
    assert new_ref == {
        "monitor_id": "hb_e",
        "ping_url": f"{PING_BASE}e",
        "name": "test home · Leak",
    }
    updates = [c.args[1:] for c in mock_client.update_alert_rule.await_args_list]
    assert updates == [("r_missed", {"enabled": False})]

    # A schedule needs Missed Schedule back on; Run Failed is already a warning.
    mock_client.update_alert_rule.reset_mock()
    disabled = [
        AlertRule.from_api(
            {"id": "r_missed", "metric": "heartbeat.missed", "enabled": False}
        ),
        AlertRule.from_api(
            {"id": "r_failed", "metric": "heartbeat.run_failed", "severity": "warning"}
        ),
    ]
    mock_client.list_alert_rules.return_value = disabled
    schedule = WatchSpec.from_dict(
        {"id": "s", "name": "Morning", "condition": "happens_by", "deadline": "06:30"}
    )
    await async_update_heartbeat(
        hass, _client(), entry_options(), key=schedule.key, spec=schedule, ref=ref
    )
    body = mock_client.update_monitor.await_args.args[1]
    assert body["config"]["scheduleMode"] == "cron"
    assert body["config"]["cronExpression"] == "30 6 * * *"
    updates = [c.args[1:] for c in mock_client.update_alert_rule.await_args_list]
    assert updates == [("r_missed", {"enabled": True})]


async def test_create_heartbeat_fetches_ping_url(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """When the create answer lacks the ping URL it is read back."""
    mock_client.create_heartbeat.side_effect = None
    mock_client.create_heartbeat.return_value = Monitor.from_api({"id": "hb_x"})
    mock_client.list_alert_rules.side_effect = WatchForError("rules unavailable")
    spec = WatchSpec.from_dict(LEAK_WATCH)
    ref = await async_create_heartbeat(
        hass, _client(), entry_options(), key=spec.key, spec=spec
    )
    mock_client.get_monitor.assert_awaited_once_with("hb_x")
    assert ref == {
        "monitor_id": "hb_x",
        "ping_url": f"{PING_BASE}fetched-hb_x",
        "name": "test home · Leak",
    }


async def test_delete_entry_monitors(mock_client: MockClient) -> None:
    """Every stored monitor is deleted; failures and junk are skipped."""
    mock_client.delete_monitor.side_effect = [WatchForError("gone"), None]
    await async_delete_entry_monitors(
        _client(),
        {"a": {"monitor_id": "m1"}, "b": "junk", "c": {}, "d": {"monitor_id": "m2"}},
        pause_only=False,
    )
    assert [c.args for c in mock_client.delete_monitor.await_args_list] == [
        ("m1",),
        ("m2",),
    ]


def _client() -> Any:
    """A real client object (its network methods are patched by mock_client)."""
    from custom_components.watchfor.api import WatchForClient  # noqa: PLC0415

    return WatchForClient(AsyncMock(), "wf_live_x")


EVENT_WATCH = {
    "id": "ev1",
    "name": "Backup done",
    "target": {},
    "condition": "happens_by",
    "trigger": "event",
    "event_type": "backup_done",
}
EVENT_REF = {"monitor_id": "hb_ev", "ping_url": f"{PING_BASE}ev-secret", "name": "x"}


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
            data=entry_data(
                heartbeats={"alive": HEARTBEATS["alive"], "watch_ev1": EVENT_REF}
            ),
            options=entry_options(presets=presets, watches=[EVENT_WATCH]),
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
            data=entry_data(heartbeats={"watch_ev1": EVENT_REF}),
            options=entry_options(presets=NO_PRESETS, watches=[EVENT_WATCH]),
        ),
    )
    # Make sure the entity exists (see the bug above).
    async_dispatcher_send(hass, SIGNAL_WATCHES_UPDATED.format(entry.entry_id))
    await hass.async_block_till_done()
    entity_id = _watch_entity(hass, "watch_ev1")
    assert entity_id is not None
    assert hass.states.get(entity_id).state == "unknown"
    hass.bus.async_fire("backup_done")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(entity_id).state == "off"


async def test_alive_pinger_cancels_ping_in_flight(
    hass: HomeAssistant, mock_send_ping: AsyncMock
) -> None:
    """Stopping cancels a ping that is still being sent."""
    gate = asyncio.Event()

    async def slow(*args: Any, **kwargs: Any) -> None:
        await gate.wait()

    mock_send_ping.side_effect = slow
    entry = make_config_entry()
    entry.add_to_hass(hass)
    async_ensure_alive_pinger(hass, entry)
    await asyncio.sleep(0)
    pinger = async_get_alive_pinger(hass, entry.entry_id)
    assert pinger is not None
    task = pinger._task
    assert task is not None
    assert not task.done()
    async_stop_alive_pinger(hass, entry.entry_id)
    await asyncio.sleep(0)
    assert task.cancelled()
