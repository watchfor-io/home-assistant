"""0.5.0: sensors gone from Home Assistant, end to end in the heartbeat manager."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.api import (
    Monitor,
    WatchForError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import (
    CONF_HEARTBEATS,
    CONF_WATCHES,
    DOMAIN,
    EVENT_INCIDENT,
    EVENT_TYPE_OPENED,
    EVENT_TYPE_RESOLVED,
)
from custom_components.watchfor.coordinator import IncidentEvent
from custom_components.watchfor.gone import PAUSED_WAITING
from custom_components.watchfor.heartbeats import HeartbeatManager, Runner
from custom_components.watchfor.watches import CustomEvaluator

from .conftest import (
    HEARTBEATS,
    WATCH_KEY,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    make_incident,
    setup_entry,
)
from .test_v050_sensors import z2m_leak, zha_leak

WATCH_ID = WATCH_KEY.removeprefix("watch_")
URL = HEARTBEATS[WATCH_KEY]["ping_url"]
MONITOR = HEARTBEATS[WATCH_KEY]["monitor_id"]
SMOKE = "binary_sensor.smoke_detector_1_smoke"


def watch(*ids: str, **over: Any) -> dict[str, Any]:
    return {
        "id": WATCH_ID,
        "name": "Smoke, gas or CO alarm",
        "target": {"entity_id": list(ids)},
        "condition": "state_is",
        "value": "on",
        "severity": "critical",
        **over,
    }


def pings(mock: AsyncMock, url: str = URL) -> list[tuple[str, dict[str, Any] | None]]:
    out = []
    for call in mock.await_args_list:
        if call.args[1] == url:
            raw = call.args[3]
            out.append((call.args[2], json.loads(raw) if raw else None))
    return out


async def tick(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: float
) -> None:
    """Move the clock a minute at a time (the watches' 60 s tick runs)."""
    for _ in range(int(minutes)):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)


def manager(entry: MockConfigEntry) -> HeartbeatManager:
    heartbeats: HeartbeatManager = entry.runtime_data.heartbeats
    return heartbeats


def runner(entry: MockConfigEntry, key: str = WATCH_KEY) -> Runner:
    return manager(entry).runners[key]


def payload(entry: MockConfigEntry, key: str = WATCH_KEY) -> dict[str, Any]:
    return next(w for w in manager(entry).watches_payload() if w["id"] == key)


async def start(
    hass: HomeAssistant, *watches: dict[str, Any], **options: Any
) -> MockConfigEntry:
    return await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                presets={
                    "alive": False,
                    "backups": False,
                    "device_health": False,
                    "system_health": False,
                },
                watches=list(watches),
                **options,
            )
        ),
    )


# ------------------------------------------------------------- the root cause


async def test_reloads_never_hide_a_gone_sensor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The owner's case: an entity that never appears is never "all OK".

    Before 0.5.0 every reload (a dashboard Ignore, an options change) and
    every restart started the 15 minutes over, and meanwhile the watch told
    WatchFor "1 watched, all OK".
    """
    entry = await start(hass, watch(SMOKE))
    assert payload(entry)["state"] == "unknown"
    assert (
        payload(entry)["reason"]
        == "Not in Home Assistant right now (1): Smoke detector 1 smoke"
    )
    await tick(hass, freezer, 10)
    for _ in range(4):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        await tick(hass, freezer, 1)
    assert pings(mock_send_ping) == []  # never "OK" about nothing
    assert payload(entry)["missing"] == []
    # 15 minutes after it was first seen gone, reloads or not: counted.
    await tick(hass, freezer, 1)
    assert payload(entry)["missing"] == [SMOKE]
    assert payload(entry)["state"] == "failing"
    gone = payload(entry)["sensors_gone"]
    assert gone[0]["name"] == "Smoke detector 1 smoke"
    assert gone[0]["suggestion"] is None
    # The failure waits for the rule's severity to settle, then goes out.
    await tick(hass, freezer, 2)
    [(signal, body)] = pings(mock_send_ping)
    assert signal == "fail"
    assert body is not None
    assert body["cause"] == "sensors_gone"
    assert body["severity"] == "warning"
    assert body["fix_url"] == "https://my.home-assistant.io/redirect/repairs/"
    # The card is inside Home Assistant: Repairs directly (0.6.5); WatchFor,
    # outside it, keeps the My Home Assistant redirect above.
    assert payload(entry)["fix_url"] == "/config/repairs"
    assert body["summary"].startswith(
        "Smoke detector 1 smoke was removed from Home Assistant (deleted, renamed or re-paired)."
    )
    assert body["items"][0]["kind"] == "sensor_removed"
    assert manager(entry).gone.memory.rules == {WATCH_KEY: "warning"}
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"watch_missing_{entry.entry_id}_{WATCH_KEY}"
    )
    assert issue is not None
    assert issue.is_fixable
    assert issue.severity is ir.IssueSeverity.ERROR


async def test_restart_keeps_the_clock_but_waits_for_integrations(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Gone before a restart: counted again once the restart grace is over."""
    entry = await start(hass, watch(SMOKE))
    await tick(hass, freezer, 20)
    assert payload(entry)["missing"] == [SMOKE]
    await hass.config_entries.async_unload(entry.entry_id)
    hass.set_state(CoreState.starting)
    try:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    finally:
        hass.set_state(CoreState.running)
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    # The clock is the old one; the restart grace holds it a while.
    assert evaluator.evaluate(dt_util.utcnow()).ok is None
    await tick(hass, freezer, 16)
    assert payload(entry)["missing"] == [SMOKE]


async def test_sensor_groups_count_gone_sensors_and_never_send_them(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Sensor groups: the gone ones are counted (Repairs, card) and not sent."""
    from .test_sensor_groups import groups  # noqa: PLC0415

    mock_client.get_sensor_groups.return_value = groups()
    hass.states.async_set("binary_sensor.leak_a", "off", {"device_class": "moisture"})
    entry = await start(
        hass,
        watch(
            "binary_sensor.leak_a",
            "binary_sensor.leak_gone_1",
            "binary_sensor.leak_gone_2",
        ),
    )
    await tick(hass, freezer, 1)
    assert runner(entry).values is not None
    await tick(hass, freezer, 16)
    assert payload(entry)["missing"] == [
        "binary_sensor.leak_gone_1",
        "binary_sensor.leak_gone_2",
    ]
    assert manager(entry).values_entities(runner(entry)) == ["binary_sensor.leak_a"]
    sent = [
        item["id"]
        for _, body in pings(mock_send_ping)
        if body and body.get("schema") == "watchfor.report/v2"
        for item in body.get("items", [])
        if "id" in item
    ]
    assert sent
    assert set(sent) == {"binary_sensor.leak_a"}
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"watch_missing_{entry.entry_id}_{WATCH_KEY}"
    )


# ----------------------------------------------------------------- the modes


async def test_notification_only_waits_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Notification only: the open one closed, both watches wait, one notification."""
    other = {
        **watch("binary_sensor.water_leak_gone"),
        "id": "leak2",
        "name": "Water leak",
    }
    data = entry_data(
        heartbeats={
            **HEARTBEATS,
            "watch_leak2": {
                "monitor_id": "hb_leak2",
                "ping_url": "https://watchfor.io/p/leak2",
            },
        }
    )
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=data,
            options=entry_options(watches=[watch(SMOKE), other], gone_all="notify"),
        ),
    )
    # Pretend WatchFor has an open incident for the smoke watch.
    runner(entry).sent_ok = False
    with (
        patch(
            "custom_components.watchfor.gone.persistent_notification.async_create"
        ) as create,
        patch.object(
            hass.config_entries,
            "async_schedule_reload",
            side_effect=lambda entry_id: hass.async_create_task(
                hass.config_entries.async_reload(entry_id)
            ),
        ) as reload,
    ):
        await tick(hass, freezer, 16)
        await hass.async_block_till_done(wait_background_tasks=True)
        reload.assert_called_once()  # both watches in one save
        watches = entry.options[CONF_WATCHES]
        assert [(w["waiting"], w.get("waiting_auto")) for w in watches] == [
            (True, True),
            (True, True),
        ]
        assert watches[0]["waiting_for"][0]["entity_id"] == SMOKE
        await tick(hass, freezer, 1)
        assert create.call_count == 1
        text = create.call_args.args[1]
        assert "Smoke, gas or CO alarm" in text
        assert "Water leak" in text
        # Repairs inside Home Assistant, a link (0.6.5): no My redirect.
        assert "[Settings › Repairs](/config/repairs)" in text
        assert "my.home-assistant.io" not in text
        # The smoke watch's sensor is smoke by its id, the leak one a leak.
        assert "Nothing is watching for water leaks there now." in text
        assert "Nothing is watching for smoke, gas or CO there now." in text
        await tick(hass, freezer, 3)
        assert create.call_count == 1
    # Undecided meanwhile (the open problem stood), then the open incident was
    # closed once with the reason; nothing after that.
    sent = pings(mock_send_ping)
    assert [s for s, _ in sent].count("success") == 1
    assert sent[-1][0] == "success"
    assert sent[-1][1] is not None
    assert sent[-1][1]["cause"] == "sensors_gone"
    assert pings(mock_send_ping, "https://watchfor.io/p/leak2") == []
    issues = ir.async_get(hass)
    for key in (WATCH_KEY, "watch_leak2"):
        issue = issues.async_get_issue(DOMAIN, f"watch_waiting_{entry.entry_id}_{key}")
        assert issue is not None
        assert issue.is_fixable
    state = hass.states.get("binary_sensor.watchfor_acme_home_smoke_gas_or_co_alarm")
    assert state is not None
    assert (state.state, state.attributes["waiting"]) == ("off", True)
    # Keep waiting: the reminder goes and never comes back for it.
    from custom_components.watchfor.repairs import WaitingWatchFlow  # noqa: PLC0415

    flow = WaitingWatchFlow(entry.entry_id, WATCH_KEY)
    flow.hass, flow.flow_id, flow.handler = hass, "w", DOMAIN
    assert (await flow.async_step_init())["menu_options"] == [
        "pick",
        "keep_waiting",
        "remove_delete",
        "remove_pause",
    ]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await flow.async_step_keep_waiting())["type"] == "create_entry"
    assert entry.options[CONF_WATCHES][0]["waiting_auto"] is False


async def test_critical_override_and_partial_warning(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A watch's own choice wins; "some gone" can be a warning incident."""
    entry = await start(
        hass,
        watch(SMOKE, gone_action="critical", severity="warning"),
        gone_all="notify",
    )
    await tick(hass, freezer, 18)
    # Critical for a warning watch: its rule goes to critical first.
    mock_client.update_alert_rule.assert_any_await(
        MONITOR, "r_failed", {"severity": "critical"}
    )
    assert manager(entry).gone.memory.rules == {WATCH_KEY: "critical"}
    [(signal, body)] = pings(mock_send_ping)
    assert (signal, body["severity"]) == ("fail", "critical")
    # Critical incidents are announced as before: not quiet.
    runner(entry).gone_fail_open = True
    assert manager(entry).gone.quiet_monitor(MONITOR) is False
    assert manager(entry).gone.quiet_monitor("other") is False

    await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_set("binary_sensor.leak_a", "off")
    partial = await start(
        hass,
        watch("binary_sensor.leak_a", "binary_sensor.leak_gone"),
        gone_some="warning",
    )
    await tick(hass, freezer, 18)
    result = runner(partial).result
    assert result is not None
    assert result.ok is False
    assert result.gone_only
    assert result.severity == "warning"
    assert pings(mock_send_ping)[-1][0] == "fail"


async def test_a_real_problem_reopens_at_the_watch_severity(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A leak while a gone-sensors warning incident is open: closed, then critical."""
    hass.states.async_set("binary_sensor.leak_a", "off")
    entry = await start(
        hass,
        watch("binary_sensor.leak_a", "binary_sensor.leak_gone"),
        gone_some="warning",
    )
    await tick(hass, freezer, 18)
    assert runner(entry).gone_fail_open
    assert manager(entry).gone.quiet_monitor(MONITOR) is True
    mock_client.update_alert_rule.reset_mock()
    hass.states.async_set("binary_sensor.leak_a", "on")
    await tick(hass, freezer, 1)
    signals = [s for s, _ in pings(mock_send_ping)]
    assert signals[-1] == "success"  # the gone-sensors incident closed
    mock_client.update_alert_rule.assert_any_await(
        MONITOR, "r_failed", {"severity": "critical"}
    )
    await tick(hass, freezer, 2)
    assert pings(mock_send_ping)[-1][0] == "fail"
    assert pings(mock_send_ping)[-1][1]["summary"].startswith("Leak a: on")
    # The rule couldn't be set: a gone-only failure is not sent at all.
    mock_client.update_alert_rule.side_effect = WatchForError("nope")
    hass.states.async_set("binary_sensor.leak_a", "off")
    await tick(hass, freezer, 2)
    mock_send_ping.reset_mock()
    await tick(hass, freezer, 3)
    assert all(s != "fail" for s, _ in pings(mock_send_ping))


async def test_quiet_incidents_fire_no_event(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A gone-sensors incident at warning: no watchfor_incident, no event entity."""
    entry = await start(hass, watch(SMOKE))
    coordinator = entry.runtime_data.coordinator
    coordinator.quiet_monitor = lambda monitor_id: monitor_id == "mon_api"
    events: list[Any] = []
    hass.bus.async_listen(EVENT_INCIDENT, events.append)
    incident = make_incident()
    coordinator._fire_events((IncidentEvent(EVENT_TYPE_OPENED, incident),))
    assert events == []
    assert coordinator.quiet_events == {(incident.id, EVENT_TYPE_OPENED)}
    coordinator._fire_events((IncidentEvent(EVENT_TYPE_RESOLVED, incident),))
    assert events == []
    assert incident.id not in coordinator.quiet_incidents
    coordinator._fire_events(
        (
            IncidentEvent(
                EVENT_TYPE_OPENED, make_incident(incident_id=7, monitor_id="x")
            ),
        )
    )
    await hass.async_block_till_done()
    assert len(events) == 1


# ------------------------------------------------------------ waiting, paused


async def test_waiting_watch_never_reports_and_pauses_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Waiting: open incidents resolved through the API, the monitor paused, silence."""
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [
        make_incident(incident_id=5, monitor_id=MONITOR),
        make_incident(incident_id=6, monitor_id=MONITOR, status="resolved"),
    ]
    entry = await start(
        hass,
        watch(
            waiting=True,
            waiting_since="2026-12-01T10:00:00+00:00",
            waiting_for=[{"entity_id": SMOKE, "name": "Kitchen smoke"}],
            target={},
        ),
    )
    mock_client.resolve_incident.assert_awaited_once_with(5)
    mock_client.pause_monitor.assert_awaited_once_with(MONITOR)
    assert entry.data[CONF_HEARTBEATS][WATCH_KEY]["paused"] == PAUSED_WAITING
    await tick(hass, freezer, 30)
    assert pings(mock_send_ping) == []
    mock_client.pause_monitor.assert_awaited_once()
    mock_client.resume_monitor.assert_not_awaited()
    facts = payload(entry)
    assert facts["waiting"] is True
    assert facts["waiting_for"] == [{"entity_id": SMOKE, "name": "Kitchen smoke"}]
    assert facts["paused_in_watchfor"] is False
    state = hass.states.get("binary_sensor.watchfor_acme_home_smoke_gas_or_co_alarm")
    assert state is not None
    assert (state.state, state.attributes["waiting"]) == (
        "off",
        True,
    )
    # A sensor is picked: resumed, then reported.
    new = z2m_leak(hass)
    with patch.object(hass.config_entries, "async_schedule_reload"):
        from custom_components.watchfor.fixes import REPLACE, Fix, apply_fixes  # noqa: PLC0415

        options, _ = apply_fixes(entry.options, [Fix(WATCH_KEY, SMOKE, REPLACE, new)])
        hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_client.resume_monitor.assert_awaited_once_with(MONITOR)
    assert "paused" not in entry.data[CONF_HEARTBEATS][WATCH_KEY]
    assert pings(mock_send_ping)[-1][0] == "success"


async def test_waiting_failures_retry_quietly(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Can't read, pause or resume: nothing is sent, it tries again later."""
    mock_client.get_monitor.side_effect = WatchForError("down")
    entry = await start(hass, watch(waiting=True, target={}))
    mock_client.pause_monitor.assert_not_awaited()
    mock_client.get_monitor.side_effect = None
    mock_client.pause_monitor.side_effect = WatchForError("no")
    await tick(hass, freezer, 2)  # tried again after a minute
    mock_client.pause_monitor.assert_awaited_once()
    assert "paused" not in entry.data[CONF_HEARTBEATS][WATCH_KEY]
    await tick(hass, freezer, 1)  # then after two minutes more
    assert mock_client.pause_monitor.await_count == 2
    mock_client.get_monitor.side_effect = WatchForNotFoundError("gone")
    await tick(hass, freezer, 5)  # the next try is four minutes later
    assert runner(entry).missing
    assert pings(mock_send_ping) == []
    # Resuming fails: still nothing is reported.
    gone = manager(entry).gone
    run = runner(entry)
    run.missing = False
    gone._set_ref(WATCH_KEY, paused=PAUSED_WAITING)
    mock_client.resume_monitor.side_effect = WatchForError("no")
    assert not await gone._async_resume(run)
    mock_client.resume_monitor.side_effect = WatchForNotFoundError("gone")
    assert not await gone._async_resume(run)
    assert run.missing


async def test_monitor_paused_by_someone_gets_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Paused in WatchFor by a person: no report of any kind, never resumed by us."""
    hass.states.async_set("binary_sensor.leak_a", "on")
    mock_client.get_monitor.side_effect = None
    mock_client.get_monitor.return_value = Monitor.from_api(
        {"id": MONITOR, "name": "x", "type": "heartbeat", "status": "paused"}
    )
    entry = await start(hass, watch("binary_sensor.leak_a"))
    await tick(hass, freezer, 15)
    assert pings(mock_send_ping) == []
    assert payload(entry)["paused_in_watchfor"] is True
    # Read again at most every 5 minutes, not every report.
    assert mock_client.get_monitor.await_count <= 5
    # Resumed there: reports start again.
    mock_client.get_monitor.return_value = Monitor.from_api(
        {"id": MONITOR, "name": "x", "type": "heartbeat", "status": "up"}
    )
    await tick(hass, freezer, 11)
    assert pings(mock_send_ping)[-1][0] == "fail"
    mock_client.resume_monitor.assert_not_awaited()
    # From the coordinator's data when it has the monitor.
    coordinator = entry.runtime_data.coordinator
    coordinator.data.monitors[MONITOR] = Monitor.from_api(
        {"id": MONITOR, "name": "x", "type": "heartbeat", "status": "paused"}
    )
    assert await manager(entry).gone.async_paused(runner(entry))
    assert manager(entry).gone.paused_in_watchfor(runner(entry))
    # Waiting while a person has it paused: left as it is.
    mock_client.get_monitor.return_value = coordinator.data.monitors[MONITOR]
    await manager(entry).gone._async_wait(runner(entry), {})
    mock_client.pause_monitor.assert_not_awaited()
    # A read that fails keeps the last answer.
    del coordinator.data.monitors[MONITOR]
    manager(entry).gone._status.clear()
    mock_client.get_monitor.side_effect = WatchForError("down")
    assert not await manager(entry).gone.async_paused(runner(entry))


# ------------------------------------------------------------------ renames


async def test_renamed_entities_are_followed(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Renamed in Home Assistant (or found under a new id): the watch follows."""
    old = zha_leak(hass)
    hass.states.async_set(old, "off")
    entry = await start(hass, watch(old))
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        er.async_get(hass).async_update_entity(
            old, new_entity_id="binary_sensor.kitchen_leak"
        )
        await hass.async_block_till_done()
        reload.assert_not_called()  # renames of one device are saved together
        freezer.tick(timedelta(seconds=3))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        reload.assert_called_once()
    assert entry.options[CONF_WATCHES][0]["target"]["entity_id"] == [
        "binary_sensor.kitchen_leak"
    ]
    # A gone id whose snapshot names a sensor the registry has now.
    gone = manager(entry).gone
    gone.memory.snapshots["binary_sensor.ghost"] = {
        "domain": "binary_sensor",
        "platform": "zha",
        "unique_id": "00:15:8d:00:01:23:45:67-1-1280",
    }
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    evaluator.gone_since["binary_sensor.ghost"] = dt_util.utcnow()
    with patch("custom_components.watchfor.gone.async_save") as save:
        gone._follow_renames(evaluator)
        assert save.call_count == 0  # not named by any watch: nothing to do
    # Not a watched entity: a rename elsewhere changes nothing.
    with patch.object(gone, "_apply_renames") as apply:
        hass.bus.async_fire(
            er.EVENT_ENTITY_REGISTRY_UPDATED,
            {"action": "update", "entity_id": "light.x", "old_entity_id": "light.y"},
        )
        await hass.async_block_till_done()
        apply.assert_not_called()


# ------------------------------------------------- moves and matching sensors


async def test_move_from_zha_is_one_issue(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Three ZHA sensors gone together: one issue; per-watch issues stay out."""
    ids = []
    for n in range(3):
        ieee = f"00:15:8d:00:01:23:45:6{n}"
        entity_id = zha_leak(hass, ieee, name=f"Leak {n}")
        hass.states.async_set(entity_id, "off", {"friendly_name": f"Leak {n}"})
        ids.append(entity_id)
    entry = await start(hass, watch(*ids))
    await tick(hass, freezer, 1)
    for entity_id in ids:
        er.async_get(hass).async_remove(entity_id)
        hass.states.async_remove(entity_id)
    hex0 = "0x00158d0001234560"
    new = z2m_leak(hass, hex0, name="Leak 0 z2m", manufacturer="Zigbee2MQTT")
    await tick(hass, freezer, 17)
    gone = manager(entry).gone
    assert set(gone.moves()) == {"zha"}
    issues = ir.async_get(hass)
    moved = issues.async_get_issue(DOMAIN, f"sensors_moved_{entry.entry_id}_zha")
    assert moved is not None
    assert moved.translation_placeholders == {
        "count": "3",
        "from": "zha",
        "to": "Zigbee2MQTT",
        "matched": "1",
    }
    assert (
        issues.async_get_issue(DOMAIN, f"watch_missing_{entry.entry_id}_{WATCH_KEY}")
        is None
    )
    assert gone.suggestion(WATCH_KEY, ids[0]).entity_id == new  # type: ignore[union-attr]
    # Sensors back: the issue goes (once nothing is still being counted).
    for entity_id in ids:
        hass.states.async_set(entity_id, "off")
    await tick(hass, freezer, 2)
    assert issues.async_get_issue(DOMAIN, f"sensors_moved_{entry.entry_id}_zha") is None


async def test_waiting_watch_and_the_same_sensor_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Ask me: a Repairs offer. Automatically: taken, with a notification."""
    waiting = watch(
        target={},
        waiting=True,
        waiting_for=[
            {
                "entity_id": "binary_sensor.old_leak",
                "domain": "binary_sensor",
                "device_class": "moisture",
                "hardware": ["ieee:00158d0001234567"],
            }
        ],
    )
    entry = await start(hass, waiting)
    issue_id = f"new_sensor_{entry.entry_id}_{WATCH_KEY}"
    new = z2m_leak(hass)
    await tick(hass, freezer, 1)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders["entity_id"] == new
    manager(entry).gone.offer_new_sensors()  # same offer: not raised again
    # It goes away again (removed before it was used): the offer goes.
    er.async_get(hass).async_remove(new)
    hass.states.async_remove(new)
    manager(entry).gone._suggested.clear()
    manager(entry).gone.offer_new_sensors()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None

    await hass.config_entries.async_unload(entry.entry_id)
    auto = await start(hass, waiting, gone_new_sensor="auto")
    with (
        patch.object(hass.config_entries, "async_schedule_reload") as reload,
        patch(
            "custom_components.watchfor.gone.persistent_notification.async_create"
        ) as create,
    ):
        new = z2m_leak(hass, "0x00158d0001234567")
        await tick(hass, freezer, 1)
        reload.assert_called()
        create.assert_called_once()
    assert auto.options[CONF_WATCHES][0]["target"]["entity_id"] == [new]


# --------------------------------------------- the four states and clean-ups


async def test_cant_report_and_turned_off(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Can't report: a problem after the grace. Turned off: quiet, offered to drop."""
    entity_id = zha_leak(hass)
    hass.states.async_set(entity_id, "unavailable")
    entry = await start(hass, watch(entity_id))
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    now = dt_util.utcnow()
    # Not long enough yet: undecided, never "all OK" about it.
    early = evaluator.evaluate(now)
    assert (early.ok, early.reason) == (
        None,
        "Can't report right now (1): Water leak detector",
    )
    later = evaluator.evaluate(now + timedelta(minutes=16))
    assert later.ok is False
    assert later.reason.startswith("Water leak detector: can't report")
    assert later.reason.endswith("zha isn't running (1 can't report)")
    manager(entry).plan_quiet(now + timedelta(minutes=30))
    assert evaluator.evaluate(now + timedelta(minutes=16)).ok is None
    manager(entry).plan_quiet(now)
    hass.set_state(CoreState.stopping)
    try:
        assert evaluator.evaluate(now + timedelta(minutes=16)).ok is None
    finally:
        hass.set_state(CoreState.running)
    # Back: OK again, the clock forgotten.
    hass.states.async_set(entity_id, "off")
    assert evaluator.evaluate(now + timedelta(minutes=17)).ok is True
    hass.states.async_set(entity_id, "unavailable")
    runner(entry).result = later
    assert payload(entry)["cant_report"] == []
    er.async_get(hass).async_update_entity(
        entity_id, disabled_by=er.RegistryEntryDisabler.USER
    )
    off = evaluator.evaluate(now)
    assert (off.ok, off.silent, off.reason) == (
        None,
        True,
        "Turned off (1): Water leak detector",
    )
    assert evaluator.disabled == [entity_id]
    runner(entry).result = off
    assert payload(entry)["sensors_off"] == [
        {"entity_id": entity_id, "name": "Water leak detector"}
    ]


async def test_planned_quiet_keeps_the_last_report(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """During a restart started from here a new problem isn't reported."""
    hass.states.async_set("binary_sensor.leak_a", "off")
    entry = await start(hass, watch("binary_sensor.leak_a"))
    run = runner(entry)
    manager(entry).plan_quiet(dt_util.utcnow() + timedelta(minutes=5))
    hass.states.async_set("binary_sensor.leak_a", "on")
    mock_send_ping.reset_mock()
    await manager(entry)._evaluate_and_ping(run, force=True)
    assert pings(mock_send_ping) == []
    assert run.result is not None
    assert run.result.ok is True


async def test_deleted_devices_leave_the_ignore_lists(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Gone for good: out of Ignored / Count anyway, silently, without a reload."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    devices = dr.async_get(hass)
    plug = devices.async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", "plug")}
    )
    lamp = devices.async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", "lamp")}
    )
    battery = er.async_get(hass).async_get_or_create(
        "sensor", "zha", "bat1", device_id=lamp.id
    )
    entry = await start(
        hass,
        watch(SMOKE),
        exclude_devices=[plug.id, lamp.id],
        exclude_entities=[battery.entity_id, "sensor.yaml_only"],
        snoozed_devices={plug.id: "until_online"},
        snoozed_batteries={battery.entity_id: "until_replaced"},
        media_counted_devices=[plug.id],
    )
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        er.async_get(hass).async_remove(battery.entity_id)
        devices.async_remove_device(plug.id)
        await hass.async_block_till_done()
        reload.assert_not_called()
    options = entry.options
    assert options["exclude_devices"] == [lamp.id]
    assert options["exclude_entities"] == ["sensor.yaml_only"]
    assert options["snoozed_devices"] == {}
    assert options["snoozed_batteries"] == {}
    assert options["media_counted_devices"] == []
    assert manager(entry)._held is False
