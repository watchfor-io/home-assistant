"""0.5.0: the edges (bad options, failures, windows, caches)."""

from __future__ import annotations

from datetime import timedelta
import json
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.api import Monitor, WatchForError
from custom_components.watchfor.const import CONF_WATCHES, DOMAIN, EVENT_TYPE_OPENED
from custom_components.watchfor.coordinator import IncidentEvent
from custom_components.watchfor.fixes import REMOVE, Fix, apply_fixes
from custom_components.watchfor.gone import PAUSED_WAITING
from custom_components.watchfor.repairs import SensorsGoneFlow, Z2mAvailabilityFlow
from custom_components.watchfor.sensors import SensorMemory, candidates, snapshot
from custom_components.watchfor.silenced import SilencedMemo, silenced_payload
from custom_components.watchfor.watches import (
    CustomEvaluator,
    DeviceHealthEvaluator,
    WatchResult,
)
from custom_components.watchfor.z2m import find_bridge

from .conftest import (
    WATCH_KEY,
    FakeMqtt,
    MockClient,
    entry_options,
    make_config_entry,
    make_incident,
    setup_entry,
)
from .test_v050_flows import _answer, _z2m_home
from .test_v050_gone import MONITOR, SMOKE, manager, pings, runner, start, tick, watch
from .test_v050_sensors import z2m_leak, zha_leak


async def test_bad_modes_and_string_targets(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Unknown mode values fall back to the defaults; a single-id target works."""
    entry = await start(
        hass, watch(SMOKE, gone_action="bogus"), gone_all="bogus", gone_some="bogus"
    )
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    assert manager(entry).gone.modes(evaluator.spec) == ("warning", "notice")
    options, _ = apply_fixes(
        {CONF_WATCHES: [{"id": "a", "name": "A", "target": {"entity_id": "b.old"}}]},
        [Fix("watch_a", "b.old", REMOVE)],
    )
    assert options[CONF_WATCHES][0]["waiting"] is True


async def test_event_entities_skip_quiet_incidents(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """The monitor and organization event entities fire nothing for quiet ones."""
    entry = await start(hass, watch(SMOKE))
    coordinator = entry.runtime_data.coordinator
    states = {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if e.domain == "event"
    }
    before = {e: hass.states.get(e).state for e in states}  # type: ignore[union-attr]
    incident = make_incident(monitor_id="mon_api")
    coordinator.quiet_events = {(incident.id, EVENT_TYPE_OPENED)}
    coordinator.data.events = (IncidentEvent(EVENT_TYPE_OPENED, incident),)
    coordinator.async_update_listeners()
    await hass.async_block_till_done()
    assert {e: hass.states.get(e).state for e in states} == before  # type: ignore[union-attr]


async def test_snapshot_renames_and_moves_out_of_window(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A gone id found under a new id is followed; sensors gone hours apart aren't a move."""
    target = zha_leak(hass)
    hass.states.async_set(target, "off")
    entry = await start(
        hass, watch("binary_sensor.old_name", "binary_sensor.b", "binary_sensor.c")
    )
    gone = manager(entry).gone
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    gone.memory.snapshots["binary_sensor.old_name"] = snapshot(hass, target) or {}
    evaluator.gone_since["binary_sensor.old_name"] = dt_util.utcnow()
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        gone._follow_renames(evaluator)
        gone._follow_renames(evaluator)  # already pending: one save
        freezer.tick(timedelta(seconds=3))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        reload.assert_called_once()
    assert target in entry.options[CONF_WATCHES][0]["target"]["entity_id"]
    gone._pending_renames = {"binary_sensor.not_watched": "binary_sensor.x"}
    gone._flush_renames()  # nothing to do
    # Three ZHA sensors gone, but hours apart: not one move.
    now = dt_util.utcnow()
    for n, entity_id in enumerate(
        ("binary_sensor.b", "binary_sensor.c", "binary_sensor.old_name")
    ):
        gone.memory.snapshots[entity_id] = {"platform": "zha"}
        evaluator.gone_since[entity_id] = now - timedelta(hours=3 * n)
    evaluator.missing = ["binary_sensor.b", "binary_sensor.c", "binary_sensor.old_name"]
    assert gone.moves() == {}


async def test_paused_waiting_and_failing_rules(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Paused for waiting is paused; a resume that fails holds the report; no rule, no gone incident."""
    hass.states.async_set("binary_sensor.leak_a", "off")
    entry = await start(hass, watch("binary_sensor.leak_a"))
    gone = manager(entry).gone
    run = runner(entry)
    gone._set_ref(WATCH_KEY, paused=PAUSED_WAITING)
    assert await gone.async_paused(run)
    mock_client.resume_monitor.side_effect = WatchForError("no")
    assert not await gone.async_before_report(run, WatchResult(True, "ok"))
    gone._set_ref(WATCH_KEY, paused=None)
    mock_client.list_alert_rules.side_effect = WatchForError("no")
    result = WatchResult(
        False, "gone", 1, gone="all", gone_only=True, severity="warning"
    )
    assert not await gone.async_before_report(run, result)
    assert await gone.async_before_report(run, WatchResult(False, "real", 1))


async def test_notification_not_repeated_after_a_reload(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Told once: a reload (or a dismissed notification) doesn't tell again."""
    entry = await start(hass, watch(SMOKE), gone_all="notify")
    with patch(
        "custom_components.watchfor.gone.persistent_notification.async_create"
    ) as create:
        await tick(hass, freezer, 17)
        assert create.call_count == 1
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        await tick(hass, freezer, 2)
        assert create.call_count == 1


async def test_flow_edges(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An empty queue finishes; the picker filters by the gone sensor's class."""
    entry = await start(hass, watch(SMOKE))
    await tick(hass, freezer, 16)
    manager(entry).gone.memory.snapshots[SMOKE] = {
        "domain": "binary_sensor",
        "device_class": "smoke",
    }
    flow = SensorsGoneFlow(entry.entry_id, WATCH_KEY)
    flow.hass, flow.flow_id, flow.handler = hass, "f", DOMAIN
    flow.queue = [(WATCH_KEY, SMOKE)]
    form = await flow.async_step_replace()
    selector = form["data_schema"].schema["replacement"].config
    assert (selector["domain"], selector["device_class"]) == (
        ["binary_sensor"],
        ["smoke"],
    )
    flow.queue = []
    assert (await flow.async_step_sensor())["type"] == "create_entry"


async def test_candidate_scores_age_and_area(
    hass: HomeAssistant, area_registry: ar.AreaRegistry, freezer: FrozenDateTimeFactory
) -> None:
    """Added a few days ago counts a little; the same area too."""
    kitchen = area_registry.async_create("Kitchen")
    week_old = z2m_leak(hass, "0x00158d0001111111", name="Kitchen leak")
    device_id = er.async_get(hass).async_get(week_old).device_id  # type: ignore[union-attr]
    dr.async_get(hass).async_update_device(device_id, area_id=kitchen.id)  # type: ignore[arg-type]
    freezer.tick(timedelta(days=5))
    fresh = z2m_leak(hass, "0x00158d0002222222", name="Hall leak")
    snap = {
        "domain": "binary_sensor",
        "device_class": "moisture",
        "area": "Kitchen",
        "name": "Leak",
    }
    scores = {
        c.entity_id: c.score for c in candidates(hass, snap, "binary_sensor.gone")
    }
    assert scores[week_old] > 0
    assert scores[fresh] > 0
    memory = SensorMemory(hass, None)
    memory.gone = {"watch_old": {"x": "2026-12-01T00:00:00+00:00"}}
    memory.forget([], [])
    assert memory.gone == {}


async def test_silenced_media_and_forgetting(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """TVs not counted are listed; rows that went are forgotten."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                watches=[watch(SMOKE)],
                presets={
                    "device_health": True,
                    "alive": False,
                    "backups": False,
                    "system_health": False,
                },
            )
        ),
    )
    health = manager(entry).runners["device_health"].evaluator
    assert isinstance(health, DeviceHealthEvaluator)
    health.media_left_out = [("dev_tv", "Living room TV", "tv")]
    rows = silenced_payload(hass, entry)["rows"]
    assert [(r["group"], r["kind"], r["action"], r["hint"]) for r in rows] == [
        ("ignored", "media", "count_media_device", "tv")
    ]
    health.media_left_out = []
    assert silenced_payload(hass, entry)["rows"] == []
    assert SilencedMemo(entry.runtime_data.extras).data["since"] == {}


async def test_values_wait_while_paused(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Sensor groups: nothing goes to a paused monitor either."""
    from .test_sensor_groups import groups  # noqa: PLC0415

    mock_client.get_sensor_groups.return_value = groups()
    hass.states.async_set("binary_sensor.leak_a", "off", {"device_class": "moisture"})
    mock_client.get_monitor.return_value = Monitor.from_api(
        {"id": MONITOR, "name": "x", "type": "heartbeat", "status": "paused"}
    )
    mock_client.get_monitor.side_effect = None
    entry = await start(hass, watch("binary_sensor.leak_a"))
    await tick(hass, freezer, 6)
    assert runner(entry).values is not None
    assert pings(mock_send_ping) == []


async def test_z2m_edges(
    hass: HomeAssistant,
    fake_mqtt: FakeMqtt,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """ZHA isn't Zigbee2MQTT; junk answers are skipped; on without a restart."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    assert find_bridge(hass) is None
    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    _z2m_home(hass, mqtt_entry)
    entry = await start(hass, watch(SMOKE))
    fake_mqtt.fire(
        "home/z2m/bridge/info",
        json.dumps(
            {"version": "2.0.0", "config": {"availability": {"enabled": False}}}
        ),
    )
    flow = Z2mAvailabilityFlow(entry.entry_id)
    flow.hass, flow.flow_id, flow.handler, flow.context = hass, "z", DOMAIN, {}
    task = hass.async_create_task(flow.async_step_turn_on({}))
    for _ in range(20):
        if fake_mqtt.subs.get("home/z2m/bridge/response/options"):
            break
        await __import__("asyncio").sleep(0)
    fake_mqtt.fire("home/z2m/bridge/response/options", "nope")
    fake_mqtt.fire("home/z2m/bridge/response/options", "[1]")
    fake_mqtt.fire(
        "home/z2m/bridge/response/options",
        json.dumps({"transaction": "other", "status": "ok"}),
    )
    await _answer(
        fake_mqtt, "options", {"status": "ok", "data": {"restart_required": False}}
    )
    assert (await task)["type"] == "create_entry"
    await hass.async_block_till_done()
