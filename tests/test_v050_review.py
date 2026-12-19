"""0.5.0 review fixes: each finding of the PR #24 review, as a regression test."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.const import CONF_WATCHES, DOMAIN
from custom_components.watchfor.repairs import NewSensorFlow, WaitingWatchFlow
from custom_components.watchfor.sensors import (
    DISABLED,
    UNAVAILABLE,
    display_name,
    sensor_status,
    snapshot_from_registry,
)
from custom_components.watchfor.watches import CustomEvaluator
from custom_components.watchfor.z2m import Z2mAvailability, Z2mError

from .conftest import FakeMqtt, MockClient
from .test_v050_flows import _z2m_home
from .test_v050_gone import (
    SMOKE,
    WATCH_KEY,
    manager,
    payload,
    runner,
    sent,
    start,
    tick,
    watch,
)
from .test_v050_sensors import z2m_leak, zha_leak


def flow_of(cls: Any, *args: Any) -> Any:
    flow = cls(*args)
    flow.hass_set = True
    return flow


# --------------------------------------------------------------------- P1


async def test_integration_turned_off_is_cant_report_not_turned_off(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ZHA switched off (to free the stick): never an OK; "sensors gone", never the alarm."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable", {"friendly_name": "Leak"})
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 20)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    assert sent(mock_send_ping)[-1]["cause"] == "sensors_gone"
    mock_send_ping.reset_mock()
    zha_id = er.async_get(hass).async_get(leak).config_entry_id  # type: ignore[union-attr]
    assert zha_id
    with patch.object(hass.config_entries, "async_unload", return_value=True):
        await hass.config_entries.async_set_disabled_by(
            zha_id, ConfigEntryDisabler.USER
        )
    hass.states.async_remove(leak)
    await hass.async_block_till_done()
    assert sensor_status(hass, leak) == UNAVAILABLE
    await tick(hass, freezer, 30)
    checks = sent(mock_send_ping)
    assert checks
    assert all(check["status"] == "problem" for check in checks)
    assert all(check["cause"] == "sensors_gone" for check in checks)
    assert checks[-1]["summary"].endswith("is turned off (1 can't report)")
    facts = payload(entry)
    assert facts["cant_report"] == [
        {
            "entity_id": leak,
            "name": "Leak",
            "integration": facts["cant_report"][0]["integration"],
            "turned_off": True,
        }
    ]
    state = hass.states.get("binary_sensor.watchfor_acme_home_smoke_gas_or_co_alarm")
    assert state is not None
    # 0.7: it can't tell (never "on", as if the alarm went off).
    assert state.state == "unknown"


async def test_only_you_turn_a_sensor_off(hass: HomeAssistant) -> None:
    """Disabled by you (or your device): turned off. By its integration: can't report."""
    leak = zha_leak(hass)
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    device_id = registry.async_get(leak).device_id  # type: ignore[union-attr]
    assert device_id
    registry.async_update_entity(leak, disabled_by=er.RegistryEntryDisabler.USER)
    assert sensor_status(hass, leak) == DISABLED
    registry.async_update_entity(leak, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    assert sensor_status(hass, leak) == UNAVAILABLE
    devices.async_update_device(device_id, disabled_by=dr.DeviceEntryDisabler.USER)
    registry.async_update_entity(leak, disabled_by=er.RegistryEntryDisabler.DEVICE)
    assert sensor_status(hass, leak) == DISABLED
    devices.async_update_device(device_id, disabled_by=None)
    devices.async_update_device(
        device_id, disabled_by=dr.DeviceEntryDisabler.CONFIG_ENTRY
    )
    registry.async_update_entity(leak, disabled_by=er.RegistryEntryDisabler.DEVICE)
    assert sensor_status(hass, leak) == UNAVAILABLE
    lone = registry.async_get_or_create(
        "binary_sensor", "zha", "lone", disabled_by=er.RegistryEntryDisabler.DEVICE
    )
    assert sensor_status(hass, lone.entity_id) == UNAVAILABLE


# ---------------------------------------------------------------------- P2


async def test_upgrade_from_0_4_rebuilds_snapshots_and_finds_the_move(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ZHA sensors deleted before 0.5.0 ran: the registry still knows them."""
    ids = []
    for n in range(3):
        entity_id = zha_leak(hass, f"00:15:8d:00:01:23:45:6{n}", name=f"Leak {n}")
        ids.append(entity_id)
        er.async_get(hass).async_remove(entity_id)  # before 0.5.0: no snapshot
    news = [
        z2m_leak(hass, f"0x00158d000123456{n}", name=f"Leak {n} z2m") for n in range(3)
    ]
    created: list[str] = []
    hass.bus.async_listen(
        ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED,
        lambda e: (
            created.append(e.data["issue_id"]) if e.data["action"] == "create" else None
        ),
    )
    entry = await start(
        hass, *[dict(watch(e), id=f"w{i}", name=f"W{i}") for i, e in enumerate(ids)]
    )
    gone = manager(entry).gone
    snap = gone.memory.snapshots[ids[0]]
    assert (snap["platform"], snap["hardware"]) == ("zha", ["ieee:00158d0001234560"])
    # The owner's ids say what they were: the leak and smoke wording stays.
    from custom_components.watchfor.sensors import guess_class  # noqa: PLC0415

    assert (
        guess_class("binary_sensor.lumi_lumi_sensor_wleak_aq1_ias_zone") == "moisture"
    )
    assert guess_class("binary_sensor.smoke_detector_1_smoke") == "smoke"
    assert guess_class("binary_sensor.kitchen_co") == "carbon_monoxide"
    assert guess_class("binary_sensor.boiler_gas") == "gas"
    assert guess_class("binary_sensor.motionsensorpir1_opening") is None
    await tick(hass, freezer, 17)
    assert list(gone.moves()) == ["zha"]
    for i, entity_id in enumerate(ids):
        best = gone.suggestion(f"watch_w{i}", entity_id)
        assert best is not None
        assert best.entity_id == news[i]
        assert best.strong
    issues = [i for i in created if i.startswith(("watch_missing", "sensors_moved"))]
    # One move issue; per-watch issues never flash up first.
    assert issues == [f"sensors_moved_{entry.entry_id}_zha"]


async def test_new_only_is_never_the_suggestion(hass: HomeAssistant) -> None:
    """Added recently, nothing else alike: offered in Replace…, not one click."""
    z2m_leak(hass, "0x00158d00099999999"[:18], name="Garden thing")
    snap = {"domain": "binary_sensor", "device_class": "moisture"}
    from custom_components.watchfor.sensors import candidates  # noqa: PLC0415

    found = candidates(hass, snap, "binary_sensor.old_leak")
    assert found
    assert found[0].reason == "new"
    assert not found[0].suggestable
    alike = candidates(
        hass, {**snap, "name": "Garden thing water leak"}, "binary_sensor.old"
    )
    assert alike[0].suggestable


async def test_registry_snapshot_names_and_device_name(hass: HomeAssistant) -> None:
    """A removed entity's names set by hand and its device's name by hand."""
    entity_id = zha_leak(hass, name="Bath")
    registry = er.async_get(hass)
    registry.async_update_entity(entity_id, name="Bathroom leak")
    device_id = registry.async_get(entity_id).device_id  # type: ignore[union-attr]
    dr.async_get(hass).async_update_device(device_id, name_by_user="Bath sensor")  # type: ignore[arg-type]
    registry.async_remove(entity_id)
    dr.async_get(hass).async_remove_device(device_id)  # type: ignore[arg-type]
    snap = snapshot_from_registry(hass, entity_id)
    assert snap is not None
    assert snap["name"] == "Bathroom leak"
    assert "device_name" not in snap  # removed devices are no longer read (0.5.2)
    assert snapshot_from_registry(hass, "binary_sensor.never") is None
    # The person's names: "Bath sensor" (the device) is how it reads.
    assert display_name(hass, entity_id, snap) == "Bathroom leak"
    assert (
        display_name(
            hass,
            entity_id,
            {
                "name": "Kitchen leak sensor Water leak",
                "device_name": "Kitchen leak sensor",
            },
        )
        == "Kitchen leak sensor"
    )


async def test_a_real_problem_stands_when_its_sensor_goes(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A leak is reported; then the sensor is removed: the leak stands (0.7).

    Contract v3.2: "sensors gone" resolves the alarm in WatchFor, so a sensor
    whose last reading was the leak keeps it until a real dry reading or
    until it is taken out of the watch (0.5.0 said "sensors gone" here).
    """
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on", {"friendly_name": "Leak"})
    await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    check = sent(mock_send_ping)[-1]
    assert (check["status"], check.get("cause")) == ("problem", None)
    er.async_get(hass).async_remove(leak)
    hass.states.async_remove(leak)
    await tick(hass, freezer, 20)
    check = sent(mock_send_ping)[-1]
    assert (check["status"], check.get("cause", "")) == ("problem", "")
    assert check["summary"].startswith("Leak: on when last seen · offline since")


async def test_a_real_problem_beside_a_gone_sensor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Some sensors gone, then a real problem: reported as the real one."""
    a = zha_leak(hass, "00:15:8d:00:01:23:45:60", name="A")
    b = zha_leak(hass, "00:15:8d:00:01:23:45:61", name="B")
    hass.states.async_set(a, "off")
    hass.states.async_set(b, "off")
    entry = await start(hass, watch(a, b, severity="warning"), gone_some="warning")
    await tick(hass, freezer, 2)
    er.async_get(hass).async_remove(a)
    hass.states.async_remove(a)
    await tick(hass, freezer, 18)
    assert sent(mock_send_ping)[-1]["cause"] == "sensors_gone"
    # Survives a reload.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    hass.states.async_set(b, "on")
    await tick(hass, freezer, 2)
    check = sent(mock_send_ping)[-1]
    assert check["status"] == "problem"
    assert check["summary"].startswith("B: on")


async def test_z2m_answer_never_lost_to_a_late_subscription(
    hass: HomeAssistant,
    fake_mqtt: FakeMqtt,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A broker that confirms subscriptions late: the answer is still caught."""
    from homeassistant.components import mqtt  # noqa: PLC0415

    late: list[tuple[str, Any]] = []

    async def subscribe(
        hass: HomeAssistant, topic: str, callback: Any, *a: Any, **k: Any
    ) -> Any:
        late.append((topic, callback))

        async def activate() -> None:
            for _ in range(5):
                await asyncio.sleep(0)
            fake_mqtt.subs.setdefault(topic, []).append(callback)

        hass.async_create_task(activate())
        return lambda: None

    async def publish(
        hass: HomeAssistant, topic: str, payload: str, *a: Any, **k: Any
    ) -> None:
        # Zigbee2MQTT answers at once.
        request = json.loads(payload)
        name = topic.rsplit("/", 1)[1]
        fake_mqtt.fire(
            f"home/z2m/bridge/response/{name}",
            json.dumps(
                {
                    "status": "ok",
                    "data": {"restart_required": False},
                    "transaction": request["transaction"],
                }
            ),
        )

    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    _z2m_home(hass, mqtt_entry)
    with (
        patch.object(mqtt, "async_subscribe", subscribe),
        patch.object(mqtt, "async_publish", publish),
    ):
        entry = await start(hass, watch(SMOKE))
        await hass.async_block_till_done()
        fake_mqtt.fire(
            "home/z2m/bridge/info",
            json.dumps(
                {"version": "2.14.4", "config": {"availability": {"enabled": False}}}
            ),
        )
        tip = manager(entry).z2m
        assert tip.state == "off"
        assert await tip.async_enable("test") is False
    # Only the answers it asks for, never every device's on a busy mesh.
    assert [t for t, _ in late if "/response/" in t] == [
        "home/z2m/bridge/response/options",
        "home/z2m/bridge/response/restart",
    ]


async def test_z2m_never_breaks_setup_and_says_what_failed(
    hass: HomeAssistant,
    fake_mqtt: FakeMqtt,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """MQTT loaded but not set up; publishing refused; the tip goes with the last entry."""
    from homeassistant.components import mqtt  # noqa: PLC0415

    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    _z2m_home(hass, mqtt_entry)

    async def not_set_up(*_: Any, **__: Any) -> Any:
        raise HomeAssistantError("MQTT integration is not set up")

    with patch.object(mqtt, "async_subscribe", not_set_up):
        entry = await start(hass, watch(SMOKE))
    assert entry.state is ConfigEntryState.LOADED
    assert manager(entry).z2m._unsub is None
    assert await hass.config_entries.async_remove(entry.entry_id)
    entry2 = await start(hass, watch(SMOKE))
    tip = manager(entry2).z2m
    fake_mqtt.fire(
        "home/z2m/bridge/info",
        json.dumps(
            {"version": "2.14.4", "config": {"availability": {"enabled": False}}}
        ),
    )
    with (
        patch.object(mqtt, "async_publish", not_set_up),
        pytest.raises(Z2mError, match="Couldn't send"),
    ):
        await tip.async_enable("test")
    issue_id = tip.issue_id
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert await hass.config_entries.async_remove(entry2.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert isinstance(Z2mAvailability(hass, "x")._options(), dict)


# ---------------------------------------------------------------------- P3


async def test_slow_migration_is_still_one_move(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Gone 1.5 h apart each (3 h in all): one move; a late one joins it."""
    entry = await start(
        hass,
        watch(
            "binary_sensor.a", "binary_sensor.b", "binary_sensor.c", "binary_sensor.d"
        ),
    )
    gone = manager(entry).gone
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    now = dt_util.utcnow()
    for n, entity_id in enumerate(
        ("binary_sensor.a", "binary_sensor.b", "binary_sensor.c")
    ):
        gone.memory.snapshots[entity_id] = {"platform": "zha"}
        evaluator.gone_since[entity_id] = now + timedelta(minutes=90 * n)
    evaluator.missing = ["binary_sensor.a", "binary_sensor.b", "binary_sensor.c"]
    assert len(gone.moves()["zha"]) == 3
    gone.memory.snapshots["binary_sensor.d"] = {"platform": "zha"}
    evaluator.gone_since["binary_sensor.d"] = now + timedelta(hours=4)
    evaluator.missing.append("binary_sensor.d")
    assert len(gone.moves()["zha"]) == 4
    evaluator.gone_since["binary_sensor.d"] = now + timedelta(hours=9)
    assert len(gone.moves()["zha"]) == 3


async def test_offers_only_while_still_waiting_and_for_partial_watches(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The offer is checked when used; a watch that waits for one of its sensors gets one."""
    hass.states.async_set("binary_sensor.leak_a", "off")
    partial = watch(
        "binary_sensor.leak_a",
        waiting_for=[
            {
                "entity_id": "binary_sensor.old_leak",
                "domain": "binary_sensor",
                "hardware": ["ieee:00158d0001234567"],
            }
        ],
    )
    entry = await start(hass, partial)
    new = z2m_leak(hass)
    await tick(hass, freezer, 1)
    issue_id = f"new_sensor_{entry.entry_id}_{WATCH_KEY}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    stale = NewSensorFlow(entry.entry_id, WATCH_KEY, "binary_sensor.not_waited", new)
    stale.hass, stale.flow_id, stale.handler = hass, "s", DOMAIN
    assert (await stale.async_step_init({}))["reason"] == "nothing_gone"
    ok = NewSensorFlow(entry.entry_id, WATCH_KEY, "binary_sensor.old_leak", new)
    ok.hass, ok.flow_id, ok.handler = hass, "o", DOMAIN
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await ok.async_step_init({}))["type"] == "create_entry"
    assert entry.options[CONF_WATCHES][0]["target"]["entity_id"] == [
        "binary_sensor.leak_a",
        new,
    ]


async def test_people_and_places_stay_private_when_gone_or_quiet(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A removed phone and a tracker that can't report: name and outcome only."""
    tracker = er.async_get(hass).async_get_or_create(
        "device_tracker", "mobile_app", "p1"
    )
    hass.states.async_set(tracker.entity_id, "unavailable")
    entry = await start(hass, watch("device_tracker.anna_phone", tracker.entity_id))
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    removed = evaluator._removed_item("device_tracker.anna_phone")
    assert (removed.id, removed.area, removed.integration) == (None, None, None)
    now = dt_util.utcnow()
    result = evaluator.evaluate(now + timedelta(minutes=20))
    rows = [i for i in result.items if not i.ok]
    assert rows
    assert all(i.id is None for i in rows)


async def test_a_removed_entity_leaves_the_ignore_lists_at_once(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Removed from the registry: out of the lists, also without a deleted record."""
    entry = await start(hass, watch(SMOKE), exclude_entities=["sensor.old_plug_power"])
    hass.bus.async_fire(
        er.EVENT_ENTITY_REGISTRY_UPDATED,
        {"action": "remove", "entity_id": "sensor.old_plug_power"},
    )
    await hass.async_block_till_done()
    assert entry.options["exclude_entities"] == []


async def test_waiting_watch_repair_pick_and_remove(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """The waiting watch's issue: pick a sensor, or remove the watch."""
    waiting = watch(
        target={},
        waiting=True,
        waiting_auto=True,
        waiting_for=[
            {"entity_id": SMOKE, "domain": "binary_sensor", "device_class": "smoke"}
        ],
    )
    entry = await start(hass, waiting)
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"watch_waiting_{entry.entry_id}_{WATCH_KEY}"
    )
    new = z2m_leak(hass)
    flow = WaitingWatchFlow(entry.entry_id, WATCH_KEY)
    flow.hass, flow.flow_id, flow.handler = hass, "w", DOMAIN
    form = await flow.async_step_pick()
    assert form["data_schema"].schema["replacement"].config["device_class"] == ["smoke"]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await flow.async_step_pick({"replacement": new}))[
            "type"
        ] == "create_entry"
    assert entry.options[CONF_WATCHES][0]["target"]["entity_id"] == [new]
    assert entry.options[CONF_WATCHES][0]["waiting"] is False
    # Back to waiting (a fresh setup), then removed.
    await hass.config_entries.async_unload(entry.entry_id)
    entry2 = await start(hass, waiting)
    flow2 = WaitingWatchFlow(entry2.entry_id, WATCH_KEY)
    flow2.hass, flow2.flow_id, flow2.handler = hass, "x", DOMAIN
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await flow2.async_step_remove())["type"] == "create_entry"
    assert entry2.options[CONF_WATCHES] == []
    # Nothing in WatchFor is paused or deleted from here: the check leaves
    # the home's list.
    mock_client.pause_monitor.assert_not_awaited()
    mock_client.delete_monitor.assert_not_awaited()
    lost = WaitingWatchFlow("nope", WATCH_KEY)
    lost.hass, lost.flow_id, lost.handler = hass, "y", DOMAIN
    for step in (
        lost.async_step_init,
        lost.async_step_pick,
        lost.async_step_keep_waiting,
        lost.async_step_remove,
    ):
        assert (await step())["reason"] == "nothing_gone"


async def test_owner_case_door_watch_with_pir_opening_entities(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ZHA PIR "opening" entities swept into the door preset: gone, Remove offered."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    pir = er.async_get(hass).async_get_or_create(
        "binary_sensor",
        "zha",
        "00:15:8d:00:05:55:55:55-1-1280",
        config_entry=zha,
        original_device_class="opening",
        suggested_object_id="motionsensorpir1_opening",
    )
    er.async_get(hass).async_remove(pir.entity_id)
    hass.states.async_set("binary_sensor.front_door", "off", {"device_class": "door"})
    entry = await start(
        hass,
        watch(
            "binary_sensor.front_door", pir.entity_id, name="Door or window left open"
        ),
    )
    await tick(hass, freezer, 17)
    facts = payload(entry)
    assert [g["name"] for g in facts["sensors_gone"]] == ["Motionsensorpir1 opening"]
    assert facts["sensors_gone"][0]["suggestion"] is None
    from custom_components.watchfor.repairs import SensorsGoneFlow  # noqa: PLC0415

    flow = SensorsGoneFlow(entry.entry_id, WATCH_KEY)
    flow.hass, flow.flow_id, flow.handler = hass, "d", DOMAIN
    menu = await flow.async_step_init()
    assert "remove" in menu["menu_options"]
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"watch_missing_{entry.entry_id}_{WATCH_KEY}"
    )
    assert issue is not None
    assert issue.translation_key == "watch_sensors_gone"
    assert issue.translation_placeholders["entities"] == "Motionsensorpir1 opening"


def test_unused_fixture() -> None:
    """SimpleNamespace and json are used by the helpers above."""
    assert SimpleNamespace(a=1).a == 1
    assert async_fire_time_changed is not None


async def test_review_edges(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_storage: dict[str, Any],
    area_registry: Any,
) -> None:
    """Stale waiting issues, a forgotten notification, one wait per watch, the factory."""
    from custom_components.watchfor.repairs import async_create_fix_flow  # noqa: PLC0415
    from custom_components.watchfor.sensors import SensorMemory  # noqa: PLC0415

    entry = await start(hass, watch(SMOKE))
    gone = manager(entry).gone
    stale = f"watch_waiting_{entry.entry_id}_watch_old"
    ir.async_create_issue(
        hass,
        DOMAIN,
        stale,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="watch_waiting",
        translation_placeholders={"watch": "x", "entities": "y"},
    )
    gone.memory.notified = {"watch_old|x"}
    gone._notified_seen = None
    gone.sync_round()
    assert ir.async_get(hass).async_get_issue(DOMAIN, stale) is None
    assert gone.memory.notified == set()
    evaluator = runner(entry).evaluator
    assert isinstance(evaluator, CustomEvaluator)
    evaluator.missing = [SMOKE]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        gone._auto_wait(runner(entry), evaluator)
        gone._auto_wait(runner(entry), evaluator)  # once
    assert isinstance(
        await async_create_fix_flow(hass, "watch_waiting_e_k", {}), WaitingWatchFlow
    )
    # A removed entity's area; what 0.6 kept for its per-watch monitors
    # ("open", "rules") is read past, never kept.
    kitchen = area_registry.async_create("Kitchen")
    leak = zha_leak(hass, "00:15:8d:00:09:09:09:09", name="Leak")
    er.async_get(hass).async_update_entity(leak, name="Leak", area_id=kitchen.id)
    er.async_get(hass).async_remove(leak)
    assert snapshot_from_registry(hass, leak)["area"] == "Kitchen"  # type: ignore[index]
    hass_storage["watchfor.e9.sensors"] = {
        "version": 1,
        "key": "watchfor.e9.sensors",
        "data": {"open": ["watch_a"], "rules": {"watch_a": "warning"}},
    }
    memory = SensorMemory(hass, "e9")
    await memory.async_load()
    assert "open" not in memory._data()
    assert "rules" not in memory._data()
    # Unavailable, then gone altogether: its unavailable clock is dropped.
    from custom_components.watchfor.watches import WatchSpec  # noqa: PLC0415

    hass.states.async_set("binary_sensor.flaky", "unavailable")
    flaky = CustomEvaluator(hass, WatchSpec.from_dict(watch("binary_sensor.flaky")))
    await flaky.async_start(lambda: None)
    now = dt_util.utcnow()
    assert flaky.evaluate(now).ok is None
    assert flaky.unavailable_since
    hass.states.async_remove("binary_sensor.flaky")
    flaky.evaluate(now)
    assert flaky.unavailable_since == {}
    flaky.stop()


async def test_malformed_deleted_device_pairs_never_stop_setup(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """0.5.1: a removed device whose registry pairs are not two strings.

    A real install had a deleted device with a one-item identifier; reading
    it raised "not enough values to unpack" and the integration failed to
    start. Malformed pairs are skipped, and the remembered name is optional.
    """
    entity_id = zha_leak(hass, "00:15:8d:00:01:23:45:99", name="Old leak")
    er.async_get(hass).async_remove(entity_id)
    snap = snapshot_from_registry(hass, entity_id)
    assert snap is not None
    assert "device_name" not in snap  # removed devices are no longer read (0.5.2)
    entry = await start(hass, dict(watch(entity_id), id="w0", name="W0"))
    assert entry.state is ConfigEntryState.LOADED


async def test_snapshot_rebuild_error_never_stops_setup(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """0.5.1: any error while rebuilding a snapshot is skipped, not fatal."""
    entity_id = zha_leak(hass, "00:15:8d:00:01:23:45:98", name="Gone leak")
    er.async_get(hass).async_remove(entity_id)
    with patch(
        "custom_components.watchfor.gone.snapshot_from_registry",
        side_effect=ValueError("not enough values to unpack"),
    ):
        entry = await start(hass, dict(watch(entity_id), id="w0", name="W0"))
    assert entry.state is ConfigEntryState.LOADED
    assert entity_id not in manager(entry).gone.memory.snapshots
