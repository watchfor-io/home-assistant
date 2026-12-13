"""0.5.0: the fixes everywhere (Repairs, dashboard, options), Zigbee2MQTT, Ignored & paused."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.repairs import (
    process_repair_fix_flow,
    start_repair_fix_flow,
)
from pytest_homeassistant.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.watchfor.api import Monitor
from custom_components.watchfor.const import CONF_HEARTBEATS, CONF_WATCHES, DOMAIN
from custom_components.watchfor.repairs import (
    NewSensorFlow,
    SensorsGoneFlow,
    SensorsMovedFlow,
    Z2mAvailabilityFlow,
    async_create_fix_flow,
)
from custom_components.watchfor.silenced import SilencedMemo, silenced_payload
from custom_components.watchfor.z2m import (
    BridgeInfo,
    Z2mAvailability,
    Z2mError,
    find_bridge,
    options_request,
    parse_info,
    relevant_sensors,
)

from .conftest import (
    WATCH_KEY,
    FakeMqtt,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_v050_gone import MONITOR, SMOKE, manager, runner, start, tick, watch
from .test_v050_sensors import z2m_leak, zha_leak


async def _gone_entry(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, *ids: str, **options: Any
) -> MockConfigEntry:
    entry = await start(hass, watch(*ids), **options)
    await tick(hass, freezer, 16)
    return entry


# ---------------------------------------------------------------- Repairs


async def test_repairs_use_the_suggestion(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_client: ClientSessionGenerator,
) -> None:
    """The same device re-paired: one click in Repairs, and it's fixed."""
    old = zha_leak(hass)
    hass.states.async_set(old, "off", {"friendly_name": "Water leak detector"})
    entry = await start(hass, watch(old))
    await tick(hass, freezer, 1)
    er.async_get(hass).async_remove(old)
    hass.states.async_remove(old)
    new = z2m_leak(hass)
    await tick(hass, freezer, 16)
    issue_id = f"watch_missing_{entry.entry_id}_{WATCH_KEY}"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders["hint"].startswith(
        "Looks like you re-paired Water leak detector: use Water leak 2"
    )
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await start_repair_fix_flow(client, DOMAIN, issue_id)
    assert flow["type"] == "menu"
    assert flow["menu_options"] == ["use_suggestion", "replace", "remove", "wait"]
    assert flow["description_placeholders"]["suggestion_id"] == new
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await process_repair_fix_flow(
            client, flow["flow_id"], {"next_step_id": "use_suggestion"}
        )
        reload.assert_called_once()
    assert result["type"] == "create_entry"
    assert entry.options[CONF_WATCHES][0]["target"]["entity_id"] == [new]


@pytest.mark.parametrize(
    ("step", "check"),
    [
        ("remove", lambda w: w["waiting"] and "waiting_for" not in w),
        ("wait", lambda w: w["waiting"] and w["waiting_for"][0]["entity_id"] == SMOKE),
    ],
)
async def test_repairs_remove_or_wait(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_client: ClientSessionGenerator,
    step: str,
    check: Any,
) -> None:
    """Remove or wait: a watch with nothing left waits for a sensor."""
    entry = await _gone_entry(hass, freezer, SMOKE)
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await start_repair_fix_flow(
        client, DOMAIN, f"watch_missing_{entry.entry_id}_{WATCH_KEY}"
    )
    assert flow["menu_options"] == ["replace", "remove", "wait"]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        result = await process_repair_fix_flow(
            client, flow["flow_id"], {"next_step_id": step}
        )
    assert result["type"] == "create_entry"
    assert check(entry.options[CONF_WATCHES][0])


async def test_repairs_replace_with_another(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Replace…: a picker of the same kind, the best match suggested."""
    entry = await _gone_entry(hass, freezer, SMOKE)
    other = z2m_leak(hass)
    flow = SensorsGoneFlow(entry.entry_id, WATCH_KEY)
    flow.hass = hass
    flow.flow_id = "f"
    flow.handler = DOMAIN
    result = await flow.async_step_init()
    assert result["step_id"] == "sensor"
    form = await flow.async_step_replace()
    assert form["type"] == FlowResultType.FORM
    assert form["description_placeholders"]["name"] == "Smoke detector 1 smoke"
    with patch.object(hass.config_entries, "async_schedule_reload"):
        done = await flow.async_step_replace({"replacement": other})
    assert done["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_WATCHES][0]["target"]["entity_id"] == [other]
    # Asked for the suggestion when there is none: the picker instead.
    flow2 = SensorsGoneFlow(entry.entry_id, WATCH_KEY)
    flow2.hass, flow2.flow_id, flow2.handler = hass, "g", DOMAIN
    flow2.queue = [(WATCH_KEY, "binary_sensor.zzz")]
    with patch.object(manager(entry).gone, "suggestion", return_value=None):
        assert (await flow2.async_step_use_suggestion())["step_id"] == "replace"
    # Nothing gone (any more): nothing to fix; an unknown entry fails.
    hass.states.async_set(SMOKE, "off")
    await tick(hass, freezer, 1)
    flow3 = SensorsGoneFlow(entry.entry_id, WATCH_KEY)
    flow3.hass, flow3.flow_id, flow3.handler = hass, "h", DOMAIN
    assert (await flow3.async_step_init())["reason"] == "nothing_gone"
    lost = SensorsGoneFlow("nope", WATCH_KEY)
    lost.hass, lost.flow_id, lost.handler = hass, "i", DOMAIN
    assert lost._watch_name("watch_x") == "watch_x"
    assert (await lost.async_step_init())["reason"] == "nothing_gone"
    lost.queue = [(WATCH_KEY, SMOKE)]
    lost.fixes = []
    assert (await lost.async_step_sensor())["menu_options"] == [
        "replace",
        "remove",
        "wait",
    ]
    assert (await lost.async_step_replace())["step_id"] == "replace"
    assert (await lost.async_step_wait())["reason"] == "failed"


async def test_repairs_a_whole_move(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ZHA → Zigbee2MQTT: use the matches (others wait), one by one, or wait."""
    ids = []
    for n in range(3):
        entity_id = zha_leak(hass, f"00:15:8d:00:01:23:45:6{n}", name=f"Leak {n}")
        hass.states.async_set(entity_id, "off")
        ids.append(entity_id)
    entry = await start(hass, watch(*ids))
    await tick(hass, freezer, 1)
    for entity_id in ids:
        er.async_get(hass).async_remove(entity_id)
        hass.states.async_remove(entity_id)
    new = z2m_leak(hass, "0x00158d0001234560")
    await tick(hass, freezer, 16)

    def flow() -> SensorsMovedFlow:
        f = SensorsMovedFlow(entry.entry_id, "zha")
        f.hass, f.flow_id, f.handler = hass, "m", DOMAIN
        return f

    first = flow()
    menu = await first.async_step_init()
    assert menu["menu_options"] == ["use_matches", "one_by_one", "wait_all"]
    assert menu["description_placeholders"]["matched"] == "1"
    assert f"`{new}`" in menu["description_placeholders"]["rows"]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await first.async_step_use_matches())[
            "type"
        ] == FlowResultType.CREATE_ENTRY
    watch_now = entry.options[CONF_WATCHES][0]
    assert watch_now["target"]["entity_id"] == [new]
    assert {w["entity_id"] for w in watch_now["waiting_for"]} == set(ids[1:])
    # The same issue, other answers (on the old options).
    second = flow()
    await second.async_step_init()
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await second.async_step_wait_all())[
            "type"
        ] == FlowResultType.CREATE_ENTRY
    third = flow()
    await third.async_step_init()
    assert (await third.async_step_one_by_one())["step_id"] == "sensor"
    assert (await third.async_step_remove())["step_id"] == "sensor"
    assert (await third.async_step_remove())["step_id"] == "sensor"
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await third.async_step_remove())["type"] == FlowResultType.CREATE_ENTRY
    gone = SensorsMovedFlow(entry.entry_id, "deconz")
    gone.hass, gone.flow_id, gone.handler = hass, "n", DOMAIN
    assert (await gone.async_step_init())["reason"] == "nothing_gone"


async def test_new_sensor_flow_and_factory(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Use the new sensor; every issue gets its flow."""
    entry = await start(
        hass, watch(target={}, waiting=True, waiting_for=[{"entity_id": SMOKE}])
    )
    new = z2m_leak(hass)
    flow = NewSensorFlow(entry.entry_id, WATCH_KEY, SMOKE, new)
    flow.hass, flow.flow_id, flow.handler = hass, "n", DOMAIN
    assert (await flow.async_step_init())["type"] == FlowResultType.FORM
    with patch.object(hass.config_entries, "async_schedule_reload"):
        assert (await flow.async_step_init({}))["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_WATCHES][0]["target"]["entity_id"] == [new]
    stale = NewSensorFlow(entry.entry_id, WATCH_KEY, SMOKE, "binary_sensor.vanished")
    stale.hass, stale.flow_id, stale.handler = hass, "o", DOMAIN
    assert (await stale.async_step_init({}))["reason"] == "nothing_gone"
    assert isinstance(
        await async_create_fix_flow(
            hass, "sensors_moved_e_zha", {"entry_id": "e", "platform": "zha"}
        ),
        SensorsMovedFlow,
    )
    assert isinstance(
        await async_create_fix_flow(hass, "new_sensor_e_k", {}), NewSensorFlow
    )
    assert isinstance(
        await async_create_fix_flow(hass, "watch_missing_e_k", {}), SensorsGoneFlow
    )
    assert isinstance(
        await async_create_fix_flow(hass, "z2m_availability_zigbee2mqtt", {}),
        Z2mAvailabilityFlow,
    )


async def test_recreate_or_remove_the_watch(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_client: ClientSessionGenerator,
) -> None:
    """Its monitor was deleted in WatchFor: remove the watch (no error loops)."""
    entry = await start(hass, watch(SMOKE))
    manager(entry)._issue_missing(runner(entry))
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await start_repair_fix_flow(
        client, DOMAIN, f"heartbeat_missing_{entry.entry_id}_{WATCH_KEY}"
    )
    with patch.object(hass.config_entries, "async_schedule_reload"):
        result = await process_repair_fix_flow(
            client, flow["flow_id"], {"next_step_id": "remove_watch"}
        )
    assert result["type"] == "create_entry"
    assert entry.options[CONF_WATCHES] == []
    assert WATCH_KEY not in entry.data[CONF_HEARTBEATS]
    # The entry is gone meanwhile.
    from custom_components.watchfor.repairs import RecreateHeartbeatFlow  # noqa: PLC0415

    lost = RecreateHeartbeatFlow("nope", WATCH_KEY, "x")
    lost.hass, lost.flow_id, lost.handler = hass, "r", DOMAIN
    assert (await lost.async_step_remove_watch())["reason"] == "failed"


# --------------------------------------------------------------- dashboard


async def test_dashboard_commands(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Candidates and the three fixes from the card (administrators)."""
    entry = await _gone_entry(hass, freezer, SMOKE)
    other = z2m_leak(hass)
    client = await hass_ws_client(hass)

    async def ws(msg: dict[str, Any]) -> dict[str, Any]:
        await client.send_json_auto_id(msg)
        reply: dict[str, Any] = await client.receive_json()
        return reply

    found = await ws(
        {"type": "watchfor/sensors/candidates", "watch": WATCH_KEY, "entity_id": SMOKE}
    )
    assert [c["entity_id"] for c in found["result"]["candidates"]] == [other]
    missing = await ws(
        {"type": "watchfor/sensors/candidates", "watch": "watch_x", "entity_id": SMOKE}
    )
    assert missing["error"]["code"] == "not_found"
    bad = await ws(
        {
            "type": "watchfor/sensors/fix",
            "watch": WATCH_KEY,
            "entity_id": SMOKE,
            "action": "replace",
            "replacement": "binary_sensor.none",
        }
    )
    assert bad["error"]["code"] == "invalid_format"
    nf = await ws(
        {
            "type": "watchfor/sensors/fix",
            "watch": WATCH_KEY,
            "entity_id": "x.y",
            "action": "remove",
        }
    )
    assert nf["error"]["code"] == "not_found"
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        ok = await ws(
            {
                "type": "watchfor/sensors/fix",
                "entry_id": entry.entry_id,
                "watch": WATCH_KEY,
                "entity_id": SMOKE,
                "action": "wait",
            }
        )
        reload.assert_called_once()
    assert ok["result"]["changed"] == [
        "Smoke, gas or CO alarm: waits for a sensor instead of binary_sensor.smoke_detector_1_smoke"
    ]
    assert entry.options[CONF_WATCHES][0]["waiting"] is True
    z2m = await ws({"type": "watchfor/z2m/availability", "action": "enable"})
    assert z2m["error"]["code"] == "not_found"
    dismissed = await ws({"type": "watchfor/silenced/dismiss", "signature": "abc"})
    assert dismissed["result"] == {"dismissed": "abc"}
    await hass.config_entries.async_unload(entry.entry_id)
    nothing = await ws({"type": "watchfor/silenced/dismiss", "signature": "abc"})
    assert nothing["error"]["code"] == "not_found"


# ----------------------------------------------------------------- options


async def test_options_gone_settings_override_and_fix(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """When sensors disappear; a watch's own choice; Fix missing sensors."""
    entry = await _gone_entry(hass, freezer, SMOKE)
    flows = hass.config_entries.options
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(result["flow_id"], {"next_step_id": "gone"})
    assert result["step_id"] == "gone"
    with patch.object(hass.config_entries, "async_schedule_reload"):
        result = await flows.async_configure(
            result["flow_id"],
            {"gone_all": "critical", "gone_some": "warning", "gone_new_sensor": "auto"},
        )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert (entry.options["gone_all"], entry.options["gone_some"]) == (
        "critical",
        "warning",
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    # The watch label says it waits or names gone sensors.
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(
        result["flow_id"], {"next_step_id": "manage_watches"}
    )
    label = result["data_schema"].schema["watch"].config["options"][0]["label"]
    assert "⚠ No longer in Home Assistant (1): Smoke detector 1 smoke" in label
    result = await flows.async_configure(
        result["flow_id"], {"watch": WATCH_ID, "action": "fix_sensors"}
    )
    assert result["step_id"] == "sensor"
    result = await flows.async_configure(result["flow_id"], {"next_step_id": "wait"})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options[CONF_WATCHES][0]["waiting"] is True
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(
        result["flow_id"], {"next_step_id": "manage_watches"}
    )
    label = result["data_schema"].schema["watch"].config["options"][0]["label"]
    assert label.endswith("Waiting for a sensor: pair one and pick it in this watch")
    result = await flows.async_configure(
        result["flow_id"], {"watch": WATCH_ID, "action": "fix_sensors"}
    )
    assert result["reason"] == "nothing_gone"
    # Edit it: a sensor picked again, its own "every sensor gone" choice.
    hass.states.async_set("binary_sensor.leak_a", "off")
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(
        result["flow_id"], {"next_step_id": "manage_watches"}
    )
    result = await flows.async_configure(
        result["flow_id"], {"watch": WATCH_ID, "action": "edit"}
    )
    result = await flows.async_configure(
        result["flow_id"],
        {
            "name": "Smoke",
            "target": {"entity_id": ["binary_sensor.leak_a"]},
            "condition": "state_is",
        },
    )
    assert result["step_id"] == "watch_details"
    result = await flows.async_configure(
        result["flow_id"],
        {
            "state": "on",
            "for_minutes": 0,
            "severity": "critical",
            "gone_action": "default",
        },
    )
    result = await flows.async_configure(result["flow_id"], {})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    saved = entry.options[CONF_WATCHES][0]
    assert saved["waiting"] is False
    assert saved["gone_action"] == ""
    assert "waiting_for" not in saved
    assert "waiting_since" not in saved


WATCH_ID = WATCH_KEY.removeprefix("watch_")


# --------------------------------------------------------------- Zigbee2MQTT


def test_parse_bridge_info() -> None:
    """2.x and 1.x shapes; anything else isn't bridge/info."""
    two = parse_info(
        json.dumps(
            {
                "version": "2.14.4",
                "config": {
                    "availability": {
                        "enabled": False,
                        "active": {"timeout": 10},
                        "passive": {"timeout": 1500},
                    },
                    "frontend": {"url": "http://z2m.local:8080"},
                },
                "restart_required": False,
            }
        )
    )
    assert two == BridgeInfo(False, False, 2, 1500, "http://z2m.local:8080")
    on = parse_info(
        {
            "version": "2.0.0",
            "config": {"availability": {"enabled": True, "passive": {"timeout": 60}}},
            "restart_required": True,
        }
    )
    assert on is not None
    assert on.enabled
    assert on.restart_required
    assert on.passive_timeout == 60
    assert parse_info({"version": "1.40.2", "config": {"availability": True}}).enabled  # type: ignore[union-attr]
    assert parse_info(
        {"version": "1.40.2", "config": {"availability": {"active": {}}}}
    ).enabled  # type: ignore[union-attr]
    assert not parse_info({"version": "1.33.0", "config": {}}).enabled  # type: ignore[union-attr]
    assert parse_info({"version": "dev", "config": {}}).major == 2  # type: ignore[union-attr]
    assert parse_info("not json") is None
    assert parse_info({"config": 3}) is None
    assert parse_info(7) is None
    assert options_request(2) == {"options": {"availability": {"enabled": True}}}
    assert options_request(1) == {"options": {"availability": True}}


def _z2m_home(hass: HomeAssistant, mqtt_entry: Any, *, battery: bool = True) -> str:
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    bridge = devices.async_get_or_create(
        config_entry_id=mqtt_entry.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_bridge_0x00124b0012345678")},
        manufacturer="Zigbee2MQTT",
        model="Bridge",
        name="Zigbee2MQTT Bridge",
        configuration_url="http://z2m.local:8080",
    )
    conn = entities.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "bridge_0x00124b0012345678_connection_state_home/z2m",
        device_id=bridge.id,
        config_entry=mqtt_entry,
        original_device_class="connectivity",
    )
    hass.states.async_set(conn.entity_id, "on")
    leak_device = devices.async_get_or_create(
        config_entry_id=mqtt_entry.entry_id,
        identifiers={("mqtt", "zigbee2mqtt_0x00158d0001234567")},
        name="Bathroom leak",
        via_device_id=bridge.id,
    )
    leak = entities.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "leak_z2m",
        device_id=leak_device.id,
        original_device_class="moisture",
    )
    if battery:
        entities.async_get_or_create(
            "sensor",
            "mqtt",
            "leak_z2m_battery",
            device_id=leak_device.id,
            original_device_class="battery",
        )
    return leak.entity_id


async def _answer(
    fake: FakeMqtt, name: str, response: dict[str, Any]
) -> dict[str, Any]:
    """Zigbee2MQTT answering the last request on bridge/request/<name>."""
    calls: list[tuple[str, str]] = []
    for _ in range(50):
        await asyncio.sleep(0)
        calls = [c for c in fake.published if c[0].endswith(f"bridge/request/{name}")]
        if (
            calls
            and f"home/z2m/bridge/response/{name}" in fake.subs
            and fake.subs[f"home/z2m/bridge/response/{name}"]
        ):
            break
    request: dict[str, Any] = json.loads(calls[-1][1])
    fake.published.clear()
    fake.fire(
        f"home/z2m/bridge/response/{name}",
        json.dumps({**response, "transaction": request["transaction"]}),
    )
    return request


async def test_z2m_tip_turn_on_and_restart(
    hass: HomeAssistant,
    fake_mqtt: FakeMqtt,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Off + a leak sensor on battery: the tip; Turn on; it needs a restart; Restart now."""
    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    leak = _z2m_home(hass, mqtt_entry)
    assert find_bridge(hass) == ("home/z2m", "http://z2m.local:8080")
    entry = await start(hass, watch(SMOKE))
    tip = manager(entry).z2m
    assert tip.base_topic == "home/z2m"
    assert tip.state is None
    assert tip.facts() is None
    fake_mqtt.fire(
        "home/z2m/bridge/info",
        json.dumps(
            {
                "version": "2.14.4",
                "config": {
                    "availability": {"enabled": False, "passive": {"timeout": 1500}}
                },
            }
        ),
    )
    await hass.async_block_till_done()
    fake_mqtt.fire("home/z2m/bridge/info", "garbage")
    await hass.async_block_till_done()
    assert relevant_sensors(hass, entry.options) == [leak]
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "z2m_availability_home/z2m")
    assert issue is not None
    assert issue.translation_key == "z2m_availability"
    assert issue.translation_placeholders == {"hours": "25", "count": "1"}
    assert tip.facts() == {
        "state": "off",
        "dismissed": False,
        "hours": 25,
        "sensors": 1,
        "url": "http://z2m.local:8080",
    }
    # The Repairs flow: the menu, then "Turn on" says what changes.
    flow = Z2mAvailabilityFlow(entry.entry_id)
    flow.hass, flow.flow_id, flow.handler, flow.context = (
        hass,
        "z",
        DOMAIN,
        {"user_id": "u1"},
    )
    menu = await flow.async_step_init()
    assert menu["menu_options"] == ["turn_on", "in_z2m", "not_now"]
    assert menu["description_placeholders"]["url"] == "http://z2m.local:8080"
    assert (await flow.async_step_turn_on())["type"] == FlowResultType.FORM
    task = hass.async_create_task(flow.async_step_turn_on({}))
    request = await _answer(
        fake_mqtt, "options", {"status": "ok", "data": {"restart_required": True}}
    )
    assert request["options"] == {"availability": {"enabled": True}}
    result = await task
    assert result["step_id"] == "restart"
    assert tip.state == "restart"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "z2m_availability_home/z2m")
    assert issue is not None
    assert issue.translation_key == "z2m_restart"
    assert (await flow.async_step_init())["step_id"] == "restart"
    assert (await flow.async_step_later())["reason"] == "z2m_restart_later"
    # Restart now: planned, so nothing that goes offline is news for a while.
    task = hass.async_create_task(flow.async_step_restart_now())
    await _answer(fake_mqtt, "restart", {"status": "ok", "data": {}})
    assert (await task)["type"] == FlowResultType.CREATE_ENTRY
    assert manager(entry).quiet_until is not None
    assert manager(entry).quiet_until > dt_util.utcnow() + timedelta(minutes=4)
    # Zigbee2MQTT says it's on: the tip and the issue go.
    fake_mqtt.fire(
        "home/z2m/bridge/info",
        json.dumps(
            {"version": "2.14.4", "config": {"availability": {"enabled": True}}}
        ),
    )
    await hass.async_block_till_done()
    assert tip.state == "on"
    assert tip.facts() is None
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, "z2m_availability_home/z2m") is None
    )


async def test_z2m_errors_and_not_now(
    hass: HomeAssistant,
    fake_mqtt: FakeMqtt,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Refused, no answer, Not now (kept dismissed), I'll do it myself, version 1."""
    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    _z2m_home(hass, mqtt_entry)
    entry = await start(hass, watch(SMOKE))
    tip = manager(entry).z2m
    fake_mqtt.fire(
        "home/z2m/bridge/info",
        json.dumps({"version": "1.40.0", "config": {"availability": False}}),
    )
    await hass.async_block_till_done()
    flow = Z2mAvailabilityFlow(entry.entry_id)
    flow.hass, flow.flow_id, flow.handler, flow.context = hass, "z", DOMAIN, {}
    task = hass.async_create_task(flow.async_step_turn_on({}))
    request = await _answer(
        fake_mqtt, "options", {"status": "error", "error": "Invalid options"}
    )
    assert request["options"] == {"availability": True}
    result = await task
    assert result["reason"] == "z2m_failed"
    assert result["description_placeholders"] == {"error": "Invalid options"}
    with (
        patch("custom_components.watchfor.z2m.RESPONSE_TIMEOUT", 0.01),
        pytest.raises(Z2mError, match="didn't answer"),
    ):
        await tip.async_restart("t")
    task = hass.async_create_task(flow.async_step_restart_now())
    await _answer(fake_mqtt, "restart", {"status": "error", "error": "busy"})
    assert (await task)["reason"] == "z2m_failed"
    # Not a JSON answer, someone else's transaction: ignored until the real one.
    fake_mqtt.fire("home/z2m/bridge/response/options", "nope")
    fake_mqtt.fire("home/z2m/bridge/response/options", "[1]")
    assert (await flow.async_step_in_z2m())["reason"] == "z2m_in_z2m"
    # The card: enable over the websocket.
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "watchfor/z2m/availability", "action": "enable"}
    )
    await _answer(
        fake_mqtt, "options", {"status": "ok", "data": {"restart_required": False}}
    )
    assert (await client.receive_json())["result"] == {"restart_required": False}
    tip.info = BridgeInfo(False, False, 1, 1500, None)
    tip.sync_issue()
    await client.send_json_auto_id(
        {"type": "watchfor/z2m/availability", "action": "restart"}
    )
    await _answer(fake_mqtt, "restart", {"status": "error", "error": "busy"})
    assert (await client.receive_json())["error"]["code"] == "z2m_failed"
    await client.send_json_auto_id(
        {"type": "watchfor/z2m/availability", "action": "dismiss"}
    )
    assert (await client.receive_json())["result"] == {"restart_required": False}
    assert tip.dismissed()
    assert tip.facts()["dismissed"] is True  # type: ignore[index]
    # Not now from Repairs: stays dismissed (an Ignore that sticks).
    assert (await flow.async_step_not_now())["reason"] == "z2m_not_now"
    tip.sync_issue()
    assert tip.dismissed()
    # Nothing known: the flow can't help; the tip without a bridge does nothing.
    lost = Z2mAvailabilityFlow("nope")
    lost.hass, lost.flow_id, lost.handler, lost.context = hass, "y", DOMAIN, {}
    for step in (
        lost.async_step_init,
        lost.async_step_turn_on,
        lost.async_step_restart_now,
        lost.async_step_in_z2m,
    ):
        assert (await step())["reason"] == "z2m_unknown"
    assert (await lost.async_step_not_now())["reason"] == "z2m_not_now"
    bare = Z2mAvailability(hass, entry.entry_id)
    with pytest.raises(Z2mError):
        await bare.async_enable("t")
    with pytest.raises(Z2mError):
        await bare._request("options", {})
    bare.dismiss()
    bare.async_stop()


async def test_z2m_not_here(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """No MQTT, or MQTT without Zigbee2MQTT: nothing happens."""
    entry = await start(hass, watch(SMOKE))
    assert manager(entry).z2m.base_topic is None
    hass.config.components.add("mqtt")
    tip = Z2mAvailability(hass, entry.entry_id)
    await tip.async_start()
    assert tip.base_topic is None
    assert find_bridge(hass) is None
    assert relevant_sensors(hass, entry.options) == []
    tip.async_stop()


# --------------------------------------------------------- Ignored & paused


async def test_silenced_groups_stale_and_reminder(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Muted, ignored, waiting, paused; stale after 7 / 30 days; one calm reminder."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    devices = dr.async_get(hass)
    plug = devices.async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", "plug")}, name="Plug"
    )
    plug_switch = er.async_get(hass).async_get_or_create(
        "switch", "zha", "plug", device_id=plug.id
    )
    lamp = devices.async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", "lamp")}, name="Lamp"
    )
    lamp_light = er.async_get(hass).async_get_or_create(
        "light", "zha", "lamp", device_id=lamp.id
    )
    hass.states.async_set(plug_switch.entity_id, "unavailable")
    hass.states.async_set(lamp_light.entity_id, "on")
    hass.states.async_set("sensor.lock_battery", "5", {"friendly_name": "Lock battery"})
    hass.states.async_set("binary_sensor.leak_a", "off")
    leak2 = {**watch("binary_sensor.leak_a"), "id": "leak2", "name": "Water leak"}
    data_heartbeats = {
        WATCH_KEY: {"monitor_id": MONITOR, "ping_url": "https://watchfor.io/p/a"},
        "watch_leak2": {
            "monitor_id": "hb_leak2",
            "ping_url": "https://watchfor.io/p/b",
        },
    }
    from .conftest import entry_data  # noqa: PLC0415

    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=data_heartbeats),
            options=entry_options(
                watches=[
                    watch(
                        target={},
                        waiting=True,
                        waiting_since="2026-10-01T00:00:00+00:00",
                    ),
                    leak2,
                ],
                snoozed_devices={plug.id: "until_online", lamp.id: "until_online"},
                snoozed_batteries={"sensor.lock_battery": "until_replaced"},
                exclude_devices=[lamp.id],
                exclude_entities=["sensor.lock_battery"],
            ),
        ),
    )
    coordinator = entry.runtime_data.coordinator
    coordinator.data.monitors["hb_leak2"] = Monitor.from_api(
        {"id": "hb_leak2", "name": "x", "type": "heartbeat", "status": "paused"}
    )
    now = dt_util.utcnow()
    first = silenced_payload(hass, entry, now)
    groups = [(r["group"], r["kind"], r["name"], r["action"]) for r in first["rows"]]
    assert groups == [
        ("muted", "device", "Plug", "unsnooze_device"),
        ("muted", "device", "Lamp", "unsnooze_device"),
        ("muted", "battery", "Lock battery", "unsnooze_battery"),
        ("ignored", "device", "Lamp", "include_device"),
        ("ignored", "entity", "Lock battery", "include_entity"),
        ("waiting", "watch", "Smoke, gas or CO alarm", "pick"),
        ("paused", "monitor", "Water leak", "resume"),
    ]
    waiting = next(r for r in first["rows"] if r["group"] == "waiting")
    assert waiting["since"] == "2026-10-01T00:00:00+00:00"
    assert waiting["stale"]
    assert first["reminder"] == {
        "count": 1,
        "signature": first["reminder"]["signature"],
    }
    # A week later the plug is still offline: highlighted, and in the reminder.
    week = silenced_payload(hass, entry, now + timedelta(days=8))
    plug_row = next(r for r in week["rows"] if r["name"] == "Plug")
    assert plug_row["still_offline"]
    assert plug_row["stale"]
    assert not next(r for r in week["rows"] if r["name"] == "Lamp")["still_offline"]
    assert week["reminder"]["count"] == 2
    # Dismissed: hidden until the stale set changes, or 30 days at most.
    memo = SilencedMemo(entry.runtime_data.extras)
    memo.dismiss_reminder(week["reminder"]["signature"], now + timedelta(days=8))
    assert silenced_payload(hass, entry, now + timedelta(days=9))["reminder"] is None
    month = silenced_payload(hass, entry, now + timedelta(days=31))
    assert month["reminder"] is not None
    assert month["reminder"]["count"] == 7
    memo2 = SilencedMemo(entry.runtime_data.extras)
    memo2.dismiss_reminder(month["reminder"]["signature"], now + timedelta(days=31))
    assert silenced_payload(hass, entry, now + timedelta(days=40))["reminder"] is None
    assert (
        silenced_payload(hass, entry, now + timedelta(days=62))["reminder"] is not None
    )
    # Who left it out, from the dashboard.
    client = await hass_ws_client(hass)
    with patch.object(hass.config_entries, "async_schedule_reload"):
        await client.send_json_auto_id(
            {"type": "watchfor/settings/set", "changes": {"exclude_device": plug.id}}
        )
        await client.receive_json()
    rows = silenced_payload(hass, entry, now)["rows"]
    assert next(r for r in rows if r["key"] == f"exd:{plug.id}")["by"]
    # Unsnoozed: forgotten (the memo keeps only what is listed).
    assert SilencedMemo(None).by("x") is None
    SilencedMemo(None).note_by("x", "y")
    assert not SilencedMemo(None).reminder_dismissed("s", now)
