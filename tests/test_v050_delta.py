"""0.5.0 last round: the card-only note, the very sensor back, an area or
device whose sensors were all deleted, and the rest.

The delta review's probes F–L are here as regression tests.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    issue_registry as ir,
    label_registry as lr,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.const import CONF_WATCHES, DOMAIN
from custom_components.watchfor.fixes import (
    REMOVE,
    RESUME,
    Fix,
    apply_fixes,
    async_save,
)
from custom_components.watchfor.repairs import (
    NewSensorFlow,
    SensorsGoneFlow,
    WaitingWatchFlow,
)
from custom_components.watchfor.sensors import SensorMemory
from custom_components.watchfor.watches import (
    covers_more,
    integration_name,
    target_places,
)

from .conftest import MockClient
from .test_v050_gone import (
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

SENSOR = "binary_sensor.watchfor_acme_home_smoke_gas_or_co_alarm"


async def _seconds(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float
) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def _issue(hass: HomeAssistant, entry: MockConfigEntry, prefix: str) -> Any:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, f"{prefix}_{entry.entry_id}_{WATCH_KEY}"
    )


# --------------------------------------------------- 2. the card-only note


async def test_flapping_sensor_never_sends_extra_reports(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Probe I: A fails, B drops out every other minute: WatchFor hears nothing new."""
    a = zha_leak(hass, "00:15:8d:00:01:23:45:60", name="A")
    b = zha_leak(hass, "00:15:8d:00:01:23:45:61", name="B")
    hass.states.async_set(a, "on")
    hass.states.async_set(b, "off")
    entry = await start(hass, watch(a, b))
    await tick(hass, freezer, 3)
    mock_send_ping.reset_mock()
    notes = set()
    for n in range(20):
        hass.states.async_set(b, "unavailable" if n % 2 == 0 else "off")
        await tick(hass, freezer, 1)
        notes.add("Can't report right now (1): B" in (payload(entry)["reason"] or ""))
    checks = sent(mock_send_ping)
    # Only the 10-minute refreshes, all the same.
    assert len(checks) <= 2
    summaries = {check["summary"] for check in checks}
    assert len(summaries) <= 1
    assert not any("Can't report" in s for s in summaries)
    # The card tells it while it lasts.
    assert notes == {True, False}


async def test_a_moment_of_doubt_keeps_the_state(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Probe K: a single sensor away for 10 of every 11 minutes: no off/unknown flicker."""
    a = zha_leak(hass)
    hass.states.async_set(a, "off")
    entry = await start(hass, watch(a))
    await tick(hass, freezer, 2)
    mock_send_ping.reset_mock()
    states, shown = set(), set()
    for _ in range(11):
        hass.states.async_set(a, "unavailable")
        await tick(hass, freezer, 10)
        states.add(payload(entry)["state"])
        state = hass.states.get(SENSOR)
        assert state is not None
        shown.add(state.state)
        hass.states.async_set(a, "off")
        await tick(hass, freezer, 1)
    assert states == {"ok"}
    assert shown == {"off"}
    assert {c["status"] for c in sent(mock_send_ping)} == {"ok"}


async def test_cant_report_waits_15_minutes_at_most(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A watch with "for 60 minutes": a sensor that can't report counts after 15."""
    a = zha_leak(hass)
    hass.states.async_set(a, "off")
    entry = await start(hass, watch(a, for_minutes=60))
    await tick(hass, freezer, 2)
    hass.states.async_set(a, "unavailable")
    await tick(hass, freezer, 14)
    assert payload(entry)["cant_report"] == []
    await tick(hass, freezer, 2)
    assert [x["entity_id"] for x in payload(entry)["cant_report"]] == [a]
    # 0.7: it can't check (never a failure of what it watches).
    assert payload(entry)["state"] == "unknown"
    assert payload(entry)["reason"].startswith("Water leak detector offline")


async def test_cant_report_clock_survives_a_reload(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A sensor without any state (integration stopped): a reload never starts it over."""
    a = zha_leak(hass)
    hass.states.async_set(a, "off")
    entry = await start(hass, watch(a))
    await tick(hass, freezer, 2)
    hass.states.async_remove(a)
    await tick(hass, freezer, 10)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await tick(hass, freezer, 6)
    assert [x["entity_id"] for x in payload(entry)["cant_report"]] == [a]
    # Back: the clock goes.
    hass.states.async_set(a, "off")
    await tick(hass, freezer, 1)
    assert manager(entry).gone.memory.unavailable == {}


# ---------------------------------------------------- 3. the very sensor back


async def test_waiting_watch_takes_back_the_same_sensor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Probe F: it waits for X, and X itself comes back (same id): used."""
    leak = z2m_leak(hass)
    er.async_get(hass).async_remove(leak)
    hass.states.async_remove(leak)
    waiting = watch(
        target={},
        waiting=True,
        waiting_for=[
            {
                "entity_id": leak,
                "domain": "binary_sensor",
                "device_class": "moisture",
                "hardware": ["ieee:00158d0001234567"],
            }
        ],
    )
    entry = await start(hass, waiting, gone_new_sensor="auto")
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        again = z2m_leak(hass)
        await tick(hass, freezer, 1)
    assert again == leak
    reload.assert_called_once()
    saved = entry.options[CONF_WATCHES][0]
    assert saved["target"] == {"entity_id": [leak]}
    assert saved["waiting"] is False
    assert "waiting_for" not in saved


async def test_waiting_watch_asks_about_the_same_sensor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Asked: "X is back in Home Assistant", the strongest match; yes uses it."""
    leak = z2m_leak(hass)
    er.async_get(hass).async_remove(leak)
    hass.states.async_remove(leak)
    waiting = watch(
        target={},
        waiting=True,
        waiting_for=[{"entity_id": leak, "domain": "binary_sensor"}],
    )
    entry = await start(hass, waiting)
    z2m_leak(hass)
    await tick(hass, freezer, 1)
    issue = _issue(hass, entry, "new_sensor")
    assert issue is not None
    assert issue.translation_key == "sensor_back"
    assert issue.translation_placeholders["old"] == "Water leak 2 water leak"
    best = manager(entry).gone.candidates(WATCH_KEY, leak)[0]
    assert (best.entity_id, best.reason, best.strong) == (leak, "same_sensor", True)
    flow = NewSensorFlow(entry.entry_id, WATCH_KEY, leak, leak)
    flow.hass, flow.flow_id, flow.handler = hass, "n", DOMAIN
    form = await flow.async_step_init()
    assert form["description_placeholders"]["old"] == "Water leak 2 water leak"
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await flow.async_step_init({}))["type"] == "create_entry"
    assert entry.options[CONF_WATCHES][0]["target"] == {"entity_id": [leak]}


# ------------------------------------------------ 4. an area emptied by deletes


async def _bathroom(hass: HomeAssistant, state: str = "on") -> tuple[str, str, str]:
    area = ar.async_get(hass).async_create("Bathroom")
    leak = zha_leak(hass)
    device_id = er.async_get(hass).async_get(leak).device_id  # type: ignore[union-attr]
    assert device_id is not None
    dr.async_get(hass).async_update_device(device_id, area_id=area.id)
    hass.states.async_set(leak, state, {"friendly_name": "Leak"})
    return area.id, leak, device_id


async def test_area_watch_all_deleted_is_never_ok(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Probe L: the area's only leak sensor (leaking) is deleted.

    The home's report keeps the leak (0.7: never "sensors gone", never
    "Nothing to check" or OK) and Repairs says the area is empty. Removing it makes the watch wait; a
    sensor in the area again ends that by itself.
    """
    area_id, leak, device_id = await _bathroom(hass)
    entry = await start(hass, watch(target={"area_id": [area_id]}))
    await tick(hass, freezer, 3)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    mock_send_ping.reset_mock()
    dr.async_get(hass).async_remove_device(device_id)
    hass.states.async_remove(leak)
    await tick(hass, freezer, 40)
    checks = sent(mock_send_ping)
    summaries = [check.get("summary", "") for check in checks]
    assert not any("Nothing to check" in s for s in summaries)
    assert "ok" not in {check["status"] for check in checks}
    assert checks[-1]["status"] == "problem"
    # 0.7 (contract v3.2): its last reading was the leak, so the alarm stands
    # (never "sensors gone": WatchFor would resolve the leak); it says gone.
    assert checks[-1].get("cause", "") == ""
    assert checks[-1]["summary"].startswith("Leak: on when last seen · offline since")
    assert "No longer in Home Assistant (1): Leak" in checks[-1]["summary"]
    assert payload(entry)["state"] == "failing"
    assert payload(entry)["missing"] == [leak]
    issue = _issue(hass, entry, "watch_missing")
    assert issue is not None
    assert (
        "Bathroom: no sensors left for this watch."
        in (issue.translation_placeholders["hint"])
    )
    # Remove it from the watch: nothing left, so the watch waits.
    flow = SensorsGoneFlow(entry.entry_id, WATCH_KEY)
    flow.hass, flow.flow_id, flow.handler = hass, "g", DOMAIN
    assert (await flow.async_step_init())["step_id"] == "sensor"
    with patch.object(
        hass.config_entries,
        "async_schedule_reload",
        side_effect=lambda entry_id: hass.async_create_task(
            hass.config_entries.async_reload(entry_id)
        ),
    ):
        assert (await flow.async_step_remove())["type"] == "create_entry"
        await hass.async_block_till_done(wait_background_tasks=True)
        assert entry.options[CONF_WATCHES][0]["waiting"] is True
        assert manager(entry).gone.memory.covered == {}
        await tick(hass, freezer, 2)
        # Waiting: its check is paused in the home.
        assert sent(mock_send_ping)[-1]["status"] == "paused"
        # A leak sensor moved into the bathroom: the watch checks it again.
        new = z2m_leak(hass)
        await tick(hass, freezer, 1)
        assert entry.options[CONF_WATCHES][0]["waiting"] is True
        new_device = er.async_get(hass).async_get(new).device_id  # type: ignore[union-attr]
        assert new_device is not None
        dr.async_get(hass).async_update_device(new_device, area_id=area_id)
        await tick(hass, freezer, 1)
        await hass.async_block_till_done(wait_background_tasks=True)
    saved = entry.options[CONF_WATCHES][0]
    assert saved["waiting"] is False
    assert saved["target"] == {"area_id": [area_id]}


async def test_area_watch_all_deleted_notification_only_waits(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ "Notification only": the emptied area's watch waits; a labelled sensor resumes it."""
    area_id, leak, device_id = await _bathroom(hass, "off")
    entry = await start(hass, watch(target={"area_id": [area_id]}), gone_all="notify")
    await tick(hass, freezer, 2)
    dr.async_get(hass).async_remove_device(device_id)
    hass.states.async_remove(leak)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        await tick(hass, freezer, 17)
        reload.assert_called_once()
        saved = entry.options[CONF_WATCHES][0]
        assert (saved["waiting"], saved["waiting_auto"]) == (True, True)
        assert saved["waiting_for"][0]["entity_id"] == leak
    assert "problem" not in {c["status"] for c in sent(mock_send_ping)}
    # An entity put in the area by itself (not its device): resumed too.
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    other = z2m_leak(hass, "0x00158d0009999999", name="Other")
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        er.async_get(hass).async_update_entity(
            other, area_id=area_id, name="Other leak"
        )
        await tick(hass, freezer, 1)
        reload.assert_called_once()
    saved = entry.options[CONF_WATCHES][0]
    assert saved["waiting"] is False
    assert "waiting_for" not in saved
    assert "waiting_auto" not in saved


async def test_area_watch_shrinks_quietly_while_something_is_left(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """One of two deleted, or the device moved away: as before (no gone sensors)."""
    area_id, leak, device_id = await _bathroom(hass, "off")
    second = z2m_leak(hass, suggested_area="Bathroom")
    entry = await start(hass, watch(target={"area_id": [area_id]}))
    await tick(hass, freezer, 2)
    assert payload(entry)["reason"] == "2 watched, all OK"
    dr.async_get(hass).async_remove_device(device_id)
    hass.states.async_remove(leak)
    await tick(hass, freezer, 20)
    assert payload(entry)["missing"] == []
    assert payload(entry)["reason"] == "1 watched, all OK"
    # The last one moved to another room (still in Home Assistant): nothing
    # to check here, never "removed".
    kitchen = ar.async_get(hass).async_create("Kitchen")
    device = er.async_get(hass).async_get(second).device_id  # type: ignore[union-attr]
    assert device is not None
    dr.async_get(hass).async_update_device(device, area_id=kitchen.id)
    await tick(hass, freezer, 20)
    assert payload(entry)["missing"] == []
    assert payload(entry)["reason"] == "Nothing to check"
    assert manager(entry).gone.memory.covered == {}


async def test_removing_a_sensor_of_an_emptied_area_beside_a_named_one(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: Any,
) -> None:
    """A named sensor and an area: Remove forgets the area's deleted one (a reload)."""
    area_id, leak, device_id = await _bathroom(hass, "off")
    hass.states.async_set("binary_sensor.leak_a", "off")
    entry = await start(
        hass,
        watch(
            target={"entity_id": ["binary_sensor.leak_a"], "area_id": [area_id]},
            waiting=False,
        ),
    )
    entry_watch = entry.options[CONF_WATCHES][0]
    assert entry_watch["target"]["area_id"] == [area_id]
    await tick(hass, freezer, 2)
    dr.async_get(hass).async_remove_device(device_id)
    hass.states.async_remove(leak)
    await tick(hass, freezer, 17)
    assert payload(entry)["missing"] == [leak]
    client = await hass_ws_client(hass)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        await client.send_json_auto_id(
            {
                "type": "watchfor/sensors/fix",
                "entry_id": entry.entry_id,
                "watch": WATCH_KEY,
                "entity_id": leak,
                "action": "remove",
            }
        )
        result = await client.receive_json()
        assert result["success"], result
        # The options stay as they were; only the memory forgot it.
        reload.assert_called_once()
    assert entry.options[CONF_WATCHES][0] == entry_watch
    assert manager(entry).gone.memory.covered == {}
    # Nothing to forget, nothing changed: no reload.
    assert not async_save(hass, entry, dict(entry.options), ["x"], who="t")


async def test_options_flow_forgets_a_deleted_area_sensor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Fix missing sensors in the options: Remove reloads although options don't change."""
    area_id, leak, device_id = await _bathroom(hass, "off")
    hass.states.async_set("binary_sensor.leak_a", "off")
    entry = await start(
        hass,
        watch(
            target={"entity_id": ["binary_sensor.leak_a"], "area_id": [area_id]},
            waiting=False,
        ),
    )
    entry_watch = entry.options[CONF_WATCHES][0]
    await tick(hass, freezer, 2)
    dr.async_get(hass).async_remove_device(device_id)
    hass.states.async_remove(leak)
    await tick(hass, freezer, 17)
    flows = hass.config_entries.options
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(
        result["flow_id"], {"next_step_id": "manage_watches"}
    )
    result = await flows.async_configure(
        result["flow_id"], {"watch": entry_watch["id"], "action": "fix_sensors"}
    )
    assert result["step_id"] == "sensor"
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await flows.async_configure(
            result["flow_id"], {"next_step_id": "remove"}
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        reload.assert_called_once()
    assert entry.options[CONF_WATCHES][0] == entry_watch
    assert manager(entry).gone.memory.covered == {}


async def test_places_and_fixes_helpers(hass: HomeAssistant) -> None:
    """The names an emptied target reads with; "nothing left" knows the registries."""
    floor = fr.async_get(hass).async_create("Upstairs")
    label = lr.async_get(hass).async_create("Safety")
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", "1")}, name="Hub"
    )
    target = {
        "area_id": ["nope"],
        "floor_id": [floor.floor_id, "gone_floor"],
        "device_id": [device.id, "gone_device"],
        "label_id": label.label_id,
    }
    assert target_places(hass, target, "zha") == [
        "nope",
        "Upstairs",
        "gone_floor",
        "Hub",
        "gone_device",
        "Safety",
        integration_name(hass, "zha"),
    ]
    assert covers_more({"label_id": ["x"]})
    assert not covers_more({"entity_id": ["a.b"]})
    options = {
        CONF_WATCHES: [
            {
                "id": "a",
                "name": "A",
                "target": {"area_id": ["empty"]},
                "waiting_for": [{"entity_id": "binary_sensor.x"}],
                "waiting": True,
            }
        ]
    }
    # Without Home Assistant to ask, an area always counts as something left.
    resumed, done = apply_fixes(options, [Fix("watch_a", "", RESUME)])
    assert resumed[CONF_WATCHES][0]["waiting"] is False
    assert done == ["A: checks again (a sensor is back)"]
    # Asked: the empty area has nothing, so it still waits.
    still, _ = apply_fixes(
        options, [Fix("watch_a", "binary_sensor.x", REMOVE)], hass=hass
    )
    assert still[CONF_WATCHES][0]["waiting"] is True


async def test_memory_keeps_covered_and_cant_report(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """What a watch covered and since when sensors can't report: kept, then dropped."""
    memory = SensorMemory(hass, "d1")
    await memory.async_load()
    now = dt_util.utcnow()
    memory.set_watch_facts("watch_a", {"x.a"}, {"x.b": now})
    memory.set_watch_facts("watch_a", {"x.a"}, {"x.b": now})  # unchanged
    assert memory.covered == {"watch_a": ["x.a"]}
    assert memory.clock(memory.unavailable, "watch_a") == {"x.b": now}
    assert not memory.drop_covered([("watch_a", "x.z"), ("watch_b", "x.a")])
    assert memory.drop_covered([("watch_a", "x.a")])
    assert memory.covered == {}
    memory.set_watch_facts("watch_b", {"x.c"}, {})
    memory.set_watch_facts("watch_a", set(), {})
    assert memory.unavailable == {}
    memory.forget(["x.c"], ["watch_a"])
    assert memory.covered == {}
    hass_storage["watchfor.d2.sensors"] = {
        "version": 1,
        "key": "watchfor.d2.sensors",
        "data": {
            "covered": {"watch_a": ["x.a"], "bad": 3},
            "unavailable": {
                "watch_a": {"x.b": "2026-12-13T10:00:00+00:00", "x.c": "?"},
                "bad": [],
            },
        },
    }
    loaded = SensorMemory(hass, "d2")
    await loaded.async_load()
    assert loaded.covered == {"watch_a": ["x.a"]}
    assert list(loaded.clock(loaded.unavailable, "watch_a")) == ["x.b"]


async def test_guessed_class_is_wording_only(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Probe J: a 0.4.x temperature sensor named *water*: the same device is still found."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    ieee = "00:15:8d:00:01:23:45:69"
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", ieee)}, name="Tank"
    )
    old = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "zha",
            f"{ieee}-1-1026",
            device_id=device.id,
            config_entry=zha,
            original_device_class="temperature",
            suggested_object_id="water_tank_temperature",
        )
        .entity_id
    )
    er.async_get(hass).async_remove(old)
    mqtt = MockConfigEntry(domain="mqtt")
    mqtt.add_to_hass(hass)
    d2 = dr.async_get(hass).async_get_or_create(
        config_entry_id=mqtt.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_0x00158d0001234569")},
        name="Tank z2m",
    )
    new = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "mqtt",
            "0x00158d0001234569_temperature_zigbee2mqtt",
            device_id=d2.id,
            original_device_class="temperature",
            suggested_object_id="tank_z2m_temperature",
        )
        .entity_id
    )
    hass.states.async_set(new, "20", {"device_class": "temperature"})
    entry = await start(hass, dict(watch(old), condition="above", value="30"))
    await tick(hass, freezer, 17)
    gone = manager(entry).gone
    snap = gone.memory.snapshots[old]
    assert (snap.get("device_class"), snap["class_guess"]) == (None, "moisture")
    best = gone.suggestion(WATCH_KEY, old)
    assert best is not None
    assert (best.entity_id, best.strong) == (new, True)
    run = runner(entry)
    assert run.result is not None
    removed = [i for i in run.result.items if i.kind == "sensor_removed"]
    assert [i.device_class for i in removed] == [None]


# ------------------------------- 4b. an integration turned off under an area


async def _zha_off(hass: HomeAssistant, entity_id: str) -> None:
    entry = er.async_get(hass).async_get(entity_id)
    assert entry is not None
    assert entry.config_entry_id is not None
    await hass.config_entries.async_set_disabled_by(
        entry.config_entry_id, ConfigEntryDisabler.USER
    )
    hass.states.async_remove(entity_id)
    await hass.async_block_till_done()


async def test_area_watch_integration_turned_off_never_ok(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Probe M: an area's leak sensor can't report, then ZHA is turned off.

    Home Assistant leaves the disabled sensor out of the area, yet it can't
    report: the watch keeps failing ("… is turned off"), never "Nothing to
    check", and the open incident stays open.

    0.7: it can't check: WatchFor hears "sensors gone" (its gone rule, never
    the watch's alarm), never "Nothing to check", never "OK".
    """
    area_id, leak, _ = await _bathroom(hass, "unavailable")
    entry = await start(hass, watch(target={"area_id": [area_id]}))
    await tick(hass, freezer, 20)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    assert sent(mock_send_ping)[-1]["cause"] == "sensors_gone"
    mock_send_ping.reset_mock()
    await _zha_off(hass, leak)
    await tick(hass, freezer, 30)
    checks = sent(mock_send_ping)
    assert {(c["status"], c["cause"]) for c in checks} == {("problem", "sensors_gone")}
    assert not any("Nothing to check" in c.get("summary", "") for c in checks)
    assert payload(entry)["state"] == "unknown"
    assert payload(entry)["pending"] == "sensors_unavailable"
    assert payload(entry)["cant_report"][0]["entity_id"] == leak
    assert payload(entry)["cant_report"][0]["turned_off"] is True
    assert "is turned off" in payload(entry)["reason"]
    assert manager(entry).gone.memory.covered == {WATCH_KEY: [leak]}
    # Kept across a reload too.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await tick(hass, freezer, 1)
    assert payload(entry)["state"] == "unknown"


async def test_integration_watch_turned_off_never_ok(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Probe M2: a watch over the ZHA integration, then ZHA is turned off."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable", {"friendly_name": "Leak"})
    entry = await start(hass, watch(target={}, integration="zha"))
    await tick(hass, freezer, 20)
    assert sent(mock_send_ping)[-1]["cause"] == "sensors_gone"
    mock_send_ping.reset_mock()
    await _zha_off(hass, leak)
    await tick(hass, freezer, 30)
    assert {c["status"] for c in sent(mock_send_ping)} == {"problem"}
    assert {c["cause"] for c in sent(mock_send_ping)} == {"sensors_gone"}
    assert payload(entry)["state"] == "unknown"
    assert [x["entity_id"] for x in payload(entry)["cant_report"]] == [leak]


async def test_area_with_another_sensor_keeps_the_switched_off_one(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A ZHA sensor next to a Zigbee2MQTT one: ZHA off never drops it quietly.

    One you turn off yourself does leave quietly, as before.
    """
    area_id, leak, _ = await _bathroom(hass, "off")
    other = z2m_leak(hass, suggested_area="Bathroom")
    entry = await start(hass, watch(target={"area_id": [area_id]}))
    await tick(hass, freezer, 2)
    assert payload(entry)["reason"] == "2 watched, all OK"
    await _zha_off(hass, leak)
    await tick(hass, freezer, 5)
    # Not long enough yet: undecided for it, told on the card only.
    assert "Can't report right now (1): Leak" in payload(entry)["reason"]
    await tick(hass, freezer, 12)
    # 0.7: the other one still checks; this one is said apart, never quietly.
    assert payload(entry)["state"] == "ok"
    assert "Leak offline" in payload(entry)["reason"]
    assert [x["entity_id"] for x in payload(entry)["cant_report"]] == [leak]
    assert sorted(manager(entry).gone.memory.covered[WATCH_KEY]) == sorted(
        [leak, other]
    )
    # Turned off by you: leaves the watch quietly.
    er.async_get(hass).async_update_entity(
        other, disabled_by=er.RegistryEntryDisabler.USER
    )
    er.async_get(hass).async_update_entity(
        leak, disabled_by=er.RegistryEntryDisabler.USER
    )
    await tick(hass, freezer, 2)
    assert payload(entry)["cant_report"] == []
    assert payload(entry)["state"] != "failing"


# ------------------------------------------- 9. removing a waiting watch


async def test_waiting_watch_removed(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Remove: the watch goes from the options; WatchFor is left as it is."""
    waiting = watch(target={}, waiting=True, waiting_auto=True)
    entry = await start(hass, waiting)
    flow = WaitingWatchFlow(entry.entry_id, WATCH_KEY)
    flow.hass, flow.flow_id, flow.handler = hass, "a", DOMAIN
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        assert (await flow.async_step_remove())["type"] == "create_entry"
        reload.assert_called_once()
    assert entry.options[CONF_WATCHES] == []
    mock_client.delete_monitor.assert_not_awaited()
    mock_client.pause_monitor.assert_not_awaited()
