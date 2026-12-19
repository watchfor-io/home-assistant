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

from custom_components.watchfor.const import CONF_WATCHES, DOMAIN
from custom_components.watchfor.heartbeats import HeartbeatManager, Runner
from custom_components.watchfor.watches import CustomEvaluator

from .conftest import (
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_v050_sensors import z2m_leak, zha_leak

WATCH_ID = WATCH_KEY.removeprefix("watch_")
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


def sent(mock: AsyncMock, key: str = WATCH_KEY) -> list[dict[str, Any]]:
    """The check ``key`` in every home report sent, in order."""
    out = []
    for call in mock.await_args_list:
        if call.args[2]:
            for check in json.loads(call.args[2])["checks"]:
                if check["key"] == key:
                    out.append(check)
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
    # Never "OK" about nothing.
    assert sent(mock_send_ping)
    assert {c["status"] for c in sent(mock_send_ping)} == {"unknown"}
    assert payload(entry)["missing"] == []
    # 15 minutes after it was first seen gone, reloads or not: counted.
    await tick(hass, freezer, 1)
    assert payload(entry)["missing"] == [SMOKE]
    assert payload(entry)["state"] == "failing"
    gone = payload(entry)["sensors_gone"]
    assert gone[0]["name"] == "Smoke detector 1 smoke"
    assert gone[0]["suggestion"] is None
    # The home's report says so: sensors gone, where to fix it.
    await tick(hass, freezer, 1)
    check = sent(mock_send_ping)[-1]
    assert check["status"] == "problem"
    assert check["cause"] == "sensors_gone"
    assert check["severity"] == "warning"
    assert check["fix_url"] == "https://my.home-assistant.io/redirect/repairs/"
    # The card is inside Home Assistant: Repairs directly (0.6.5); WatchFor,
    # outside it, keeps the My Home Assistant redirect above.
    assert payload(entry)["fix_url"] == "/config/repairs"
    assert check["summary"].startswith(
        "Smoke detector 1 smoke was removed from Home Assistant (deleted, renamed or re-paired)."
    )
    assert check["items"][0]["kind"] == "sensor_removed"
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


# ----------------------------------------------------------------- the modes


async def test_notification_only_waits_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Notification only: both watches wait (paused in the home), one notification."""
    other = {
        **watch("binary_sensor.water_leak_gone"),
        "id": "leak2",
        "name": "Water leak",
    }
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(watches=[watch(SMOKE), other], gone_all="notify"),
        ),
    )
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
    # Never a problem about removed sensors: undecided, then paused while
    # the watches wait (their checks' history kept in WatchFor).
    for key in (WATCH_KEY, "watch_leak2"):
        statuses = [c["status"] for c in sent(mock_send_ping, key)]
        assert "problem" not in statuses
        assert statuses[-1] == "paused"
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
        "remove",
    ]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await flow.async_step_keep_waiting())["type"] == "create_entry"
    assert entry.options[CONF_WATCHES][0]["waiting_auto"] is False
    # Remove: the watch goes (its check leaves the home), nothing in WatchFor
    # is deleted or paused from here.
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await flow.async_step_remove())["type"] == "create_entry"
    assert [w["id"] for w in entry.options[CONF_WATCHES]] == ["leak2"]
    mock_client.delete_monitor.assert_not_awaited()
    mock_client.pause_monitor.assert_not_awaited()
    # Gone meanwhile: nothing to remove.
    assert (await flow.async_step_remove())["reason"] == "nothing_gone"


async def test_critical_override_and_partial_warning(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A watch's own choice wins; "some gone" can be a warning problem."""
    entry = await start(
        hass,
        watch(SMOKE, gone_action="critical", severity="warning"),
        gone_all="notify",
    )
    await tick(hass, freezer, 18)
    check = sent(mock_send_ping)[-1]
    assert (check["status"], check["cause"], check["severity"]) == (
        "problem",
        "sensors_gone",
        "critical",
    )
    # Its own choice beats "notification only": it doesn't wait.
    assert entry.options[CONF_WATCHES][0].get("waiting") is not True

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
    assert sent(mock_send_ping)[-1]["severity"] == "warning"


async def test_a_real_problem_reports_at_the_watch_severity(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A leak while some sensors are gone: a real problem at the watch's severity."""
    hass.states.async_set("binary_sensor.leak_a", "off")
    await start(
        hass,
        watch("binary_sensor.leak_a", "binary_sensor.leak_gone"),
        gone_some="warning",
    )
    await tick(hass, freezer, 18)
    check = sent(mock_send_ping)[-1]
    assert (check["cause"], check["severity"]) == ("sensors_gone", "warning")
    hass.states.async_set("binary_sensor.leak_a", "on")
    await tick(hass, freezer, 2)
    check = sent(mock_send_ping)[-1]
    assert check["status"] == "problem"
    assert "cause" not in check
    assert check["severity"] == "critical"
    assert check["summary"].startswith("Leak a: on")


# ------------------------------------------------------------------ waiting


async def test_waiting_watch_is_paused_in_the_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Waiting: its check paused in the home; nothing in WatchFor is touched."""
    entry = await start(
        hass,
        watch(
            waiting=True,
            waiting_since="2026-12-01T10:00:00+00:00",
            waiting_for=[{"entity_id": SMOKE, "name": "Kitchen smoke"}],
            target={},
        ),
    )
    await tick(hass, freezer, 30)
    assert {c["status"] for c in sent(mock_send_ping)} == {"paused"}
    put = mock_client.put_home_checks.await_args.args[1]
    assert next(c for c in put if c["key"] == WATCH_KEY)["paused"] is True
    mock_client.pause_monitor.assert_not_awaited()
    mock_client.resolve_incident.assert_not_awaited()
    facts = payload(entry)
    assert facts["waiting"] is True
    assert facts["waiting_for"] == [{"entity_id": SMOKE, "name": "Kitchen smoke"}]
    assert "paused_in_watchfor" not in facts
    state = hass.states.get("binary_sensor.watchfor_acme_home_smoke_gas_or_co_alarm")
    assert state is not None
    assert (state.state, state.attributes["waiting"]) == (
        "off",
        True,
    )
    # A sensor is picked: checked and reported again, its check goes on.
    new = z2m_leak(hass)
    hass.states.async_set(new, "off")
    with patch.object(hass.config_entries, "async_schedule_reload"):
        from custom_components.watchfor.fixes import REPLACE, Fix, apply_fixes  # noqa: PLC0415

        options, _ = apply_fixes(entry.options, [Fix(WATCH_KEY, SMOKE, REPLACE, new)])
        hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await tick(hass, freezer, 1)
    assert sent(mock_send_ping)[-1]["status"] == "ok"
    mock_client.resume_monitor.assert_not_awaited()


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
    # 0.7: it can't check: WatchFor hears "sensors gone" (never the alarm).
    assert (later.ok, later.pending, later.cant_only) == (
        False,
        "sensors_unavailable",
        True,
    )
    assert later.reason.startswith("Water leak detector offline")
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
    await manager(entry)._evaluate(run)
    assert run.result is not None
    assert run.result.ok is True
    assert manager(entry).home._latest[WATCH_KEY].status != "problem"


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
