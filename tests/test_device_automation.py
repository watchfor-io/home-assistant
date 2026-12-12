"""Device triggers, conditions and actions."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.auth.models import User
from homeassistant.components.device_automation import (
    DeviceAutomationType,
    InvalidDeviceAutomationConfig,
)
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_get_device_automations,
    async_mock_service,
)

from custom_components.watchfor import (
    device_action,
    device_condition,
    device_trigger,
)
from custom_components.watchfor.api import Monitor
from custom_components.watchfor.const import DOMAIN, EVENT_INCIDENT
from custom_components.watchfor.device_automation import (
    ATTR_DISK_USED,
    has_open_incident,
    loaded_entry,
    number_state,
    resolve_device,
)

from .conftest import (
    ORG_ID,
    MockClient,
    make_config_entry,
    monitor_payloads,
    setup_entry,
)


def device_id(hass: HomeAssistant, identifier: str) -> str:
    devices = dr.async_get(hass).async_get_devices(identifiers={(DOMAIN, identifier)})
    assert len(devices) == 1
    return devices[0].id


def entity_id(hass: HomeAssistant, platform: str, unique_id: str) -> str:
    found = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert found is not None
    return found


def types(items: list[dict[str, Any]]) -> list[str]:
    # Home Assistant adds the entities' own generic items; keep ours.
    return [item["type"] for item in items if item["domain"] == DOMAIN]


@pytest.fixture
def calls(hass: HomeAssistant) -> list[ServiceCall]:
    return async_mock_service(hass, "test", "automation")


async def automations(hass: HomeAssistant, *items: dict[str, Any]) -> None:
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "triggers": [item["trigger"]],
                    "conditions": item.get("conditions", []),
                    "actions": item.get(
                        "actions",
                        [{"action": "test.automation", "data": {"id": item["id"]}}],
                    ),
                }
                for item in items
            ]
        },
    )
    await hass.async_block_till_done()


def fired(calls: list[ServiceCall]) -> list[str]:
    return [call.data["id"] for call in calls]


async def test_lists_per_device(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Each device offers what fits it; disabled entities hide their items."""
    web = device_id(hass, "monitor_mon_web")
    triggers = await async_get_device_automations(
        hass, DeviceAutomationType.TRIGGER, web
    )
    assert types(triggers) == [
        "went_down",
        "recovered",
        "certificate_expires",
        "incident_opened",
        "incident_acknowledged",
        "incident_resolved",
    ]
    assert all(t["device_id"] == web for t in triggers)
    assert types(
        await async_get_device_automations(hass, DeviceAutomationType.CONDITION, web)
    ) == ["is_down", "is_up", "certificate_within", "has_open_incident"]
    assert types(
        await async_get_device_automations(hass, DeviceAutomationType.ACTION, web)
    ) == ["check_now", "pause", "resume", "acknowledge", "start_maintenance"]

    host = device_id(hass, "host_host_1")
    assert types(
        await async_get_device_automations(hass, DeviceAutomationType.TRIGGER, host)
    ) == ["went_offline", "came_online", "disk_above"]
    assert types(
        await async_get_device_automations(hass, DeviceAutomationType.CONDITION, host)
    ) == ["is_offline", "is_online", "disk_above"]
    assert (
        types(
            await async_get_device_automations(hass, DeviceAutomationType.ACTION, host)
        )
        == []
    )

    org = device_id(hass, f"org_{ORG_ID}")
    org_triggers = await async_get_device_automations(
        hass, DeviceAutomationType.TRIGGER, org
    )
    assert set(types(org_triggers)) == {"watch_problem", "watch_ok"}
    ours = [t for t in org_triggers if t["domain"] == DOMAIN]
    assert len(ours) == 2 * 5  # four presets + one custom watch
    assert all("entity_id" in t for t in ours)
    org_conditions = await async_get_device_automations(
        hass, DeviceAutomationType.CONDITION, org
    )
    assert set(types(org_conditions)) == {"watch_is_problem", "watch_is_ok"}

    # A disabled status sensor takes "went down" / "is down" with it.
    registry = er.async_get(hass)
    status = entity_id(hass, "sensor", f"{ORG_ID}_monitor_mon_web_status")
    registry.async_update_entity(status, disabled_by=er.RegistryEntryDisabler.USER)
    assert "went_down" not in types(await device_trigger.async_get_triggers(hass, web))
    assert "is_down" not in types(
        await device_condition.async_get_conditions(hass, web)
    )
    # Not one of ours, or gone.
    assert await device_trigger.async_get_triggers(hass, "nope") == []
    assert await device_condition.async_get_conditions(hass, "nope") == []
    assert await device_action.async_get_actions(hass, "nope") == []
    other = dr.async_get(hass).async_get_or_create(
        config_entry_id=init_integration.entry_id,
        identifiers={("other", "x"), (DOMAIN, "something_else")},
    )
    assert resolve_device(hass, other.id) is None


async def test_capabilities(hass: HomeAssistant) -> None:
    """Days, percent and minutes are asked for where they matter."""
    for module, kind in (
        (device_trigger.async_get_trigger_capabilities, "certificate_expires"),
        (device_condition.async_get_condition_capabilities, "domain_within"),
    ):
        caps = await module(hass, {"type": kind})
        assert caps["extra_fields"]({}) == {"days": 14}
    for module in (
        device_trigger.async_get_trigger_capabilities,
        device_condition.async_get_condition_capabilities,
    ):
        caps = await module(hass, {"type": "disk_above"})
        assert caps["extra_fields"]({"percent": "85"}) == {"percent": 85}
        assert await module(hass, {"type": "is_down"}) == {}
    caps = await device_trigger.async_get_trigger_capabilities(
        hass, {"type": "went_down"}
    )
    assert caps["extra_fields"]({"for": {"minutes": 5}}) == {
        "for": timedelta(minutes=5)
    }
    caps = await device_action.async_get_action_capabilities(
        hass, {"type": "start_maintenance"}
    )
    assert caps["extra_fields"]({}) == {"duration": 30}
    assert (
        await device_action.async_get_action_capabilities(hass, {"type": "pause"}) == {}
    )


async def test_monitor_triggers(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    calls: list[ServiceCall],
) -> None:
    """Down, recovered, certificate days and incident events."""
    web = device_id(hass, "monitor_mon_web")
    base = {"trigger": "device", "domain": DOMAIN, "device_id": web}
    await automations(
        hass,
        {"id": "down", "trigger": {**base, "type": "went_down"}},
        {"id": "up", "trigger": {**base, "type": "recovered"}},
        {"id": "cert", "trigger": {**base, "type": "certificate_expires", "days": 14}},
        {"id": "opened", "trigger": {**base, "type": "incident_opened"}},
        {"id": "acked", "trigger": {**base, "type": "incident_acknowledged"}},
        {"id": "resolved", "trigger": {**base, "type": "incident_resolved"}},
        {
            "id": "down5",
            "trigger": {**base, "type": "went_down", "for": {"minutes": 5}},
        },
    )
    status = entity_id(hass, "sensor", f"{ORG_ID}_monitor_mon_web_status")
    ssl = entity_id(hass, "sensor", f"{ORG_ID}_monitor_mon_web_ssl_days_left")

    hass.states.async_set(status, "down")
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=6))
    await hass.async_block_till_done()
    hass.states.async_set(status, "up")
    await hass.async_block_till_done()
    assert fired(calls) == ["down", "down5", "up"]

    calls.clear()
    hass.states.async_set(ssl, "30")
    await hass.async_block_till_done()
    hass.states.async_set(ssl, "15")
    await hass.async_block_till_done()
    assert fired(calls) == []
    hass.states.async_set(ssl, "14")
    await hass.async_block_till_done()
    assert fired(calls) == ["cert"]

    calls.clear()
    for event_type in ("incident_opened", "incident_acknowledged", "incident_resolved"):
        hass.bus.async_fire(
            EVENT_INCIDENT, {"type": event_type, "monitor_id": "mon_web"}
        )
        # Another monitor's incident is not this device's.
        hass.bus.async_fire(
            EVENT_INCIDENT, {"type": event_type, "monitor_id": "mon_api"}
        )
    await hass.async_block_till_done()
    assert fired(calls) == ["opened", "acked", "resolved"]


async def test_host_and_watch_triggers(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    calls: list[ServiceCall],
) -> None:
    """Server offline/online/disk and Home health watch problem/OK."""
    host = device_id(hass, "host_host_1")
    org = device_id(hass, f"org_{ORG_ID}")
    online = entity_id(hass, "binary_sensor", f"{ORG_ID}_host_host_1_online")
    watch = entity_id(hass, "binary_sensor", f"{ORG_ID}_watch_backups")
    watch_ref = er.async_get(hass).async_get(watch).id  # type: ignore[union-attr]
    hass.states.async_set(watch, "off")
    base = {"trigger": "device", "domain": DOMAIN}
    await automations(
        hass,
        {
            "id": "offline",
            "trigger": {**base, "device_id": host, "type": "went_offline"},
        },
        {"id": "online", "trigger": {**base, "device_id": host, "type": "came_online"}},
        {
            "id": "disk",
            "trigger": {**base, "device_id": host, "type": "disk_above", "percent": 90},
        },
        {
            "id": "problem",
            "trigger": {
                **base,
                "device_id": org,
                "type": "watch_problem",
                "entity_id": watch_ref,
            },
        },
        {
            "id": "ok",
            "trigger": {
                **base,
                "device_id": org,
                "type": "watch_ok",
                "entity_id": watch,
            },
        },
    )
    assert hass.states.get(online).attributes[ATTR_DISK_USED] == 71  # type: ignore[union-attr]
    hass.states.async_set(online, "off", {ATTR_DISK_USED: 71})
    await hass.async_block_till_done()
    hass.states.async_set(online, "on", {ATTR_DISK_USED: 71})
    await hass.async_block_till_done()
    hass.states.async_set(online, "on", {ATTR_DISK_USED: 93})
    await hass.async_block_till_done()
    hass.states.async_set(watch, "on")
    await hass.async_block_till_done()
    hass.states.async_set(watch, "off")
    await hass.async_block_till_done()
    assert fired(calls) == ["offline", "online", "disk", "problem", "ok"]


async def test_one_firing_per_outage(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    calls: list[ServiceCall],
) -> None:
    """A failed poll, a reload or a re-added entity mid-outage is the same outage."""
    api = device_id(hass, "monitor_mon_api")
    org = device_id(hass, f"org_{ORG_ID}")
    status = entity_id(hass, "sensor", f"{ORG_ID}_monitor_mon_api_status")
    watch = entity_id(hass, "binary_sensor", f"{ORG_ID}_watch_backups")
    base = {"trigger": "device", "domain": DOMAIN}
    await automations(
        hass,
        {"id": "down", "trigger": {**base, "device_id": api, "type": "went_down"}},
        {
            "id": "problem",
            "trigger": {
                **base,
                "device_id": org,
                "type": "watch_problem",
                "entity_id": watch,
            },
        },
    )
    assert hass.states.get(status).state == "down"  # type: ignore[union-attr]

    # Reloading the integration while the monitor is down: unavailable → down.
    assert await hass.config_entries.async_reload(init_integration.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(status).state == "down"  # type: ignore[union-attr]
    # A failed poll, and the entity removed and added back, mid-outage.
    for interim in ("unavailable", None):
        if interim is None:
            hass.states.async_remove(status)
        else:
            hass.states.async_set(status, interim)
        await hass.async_block_till_done()
        hass.states.async_set(status, "down")
        await hass.async_block_till_done()
    assert fired(calls) == []

    # A real outage fires once, however it flickers afterwards.
    hass.states.async_set(status, "up")
    hass.states.async_set(watch, "off")
    await hass.async_block_till_done()
    for state in ("down", "unavailable", "down"):
        hass.states.async_set(status, state)
        await hass.async_block_till_done()
    for state in ("on", "unavailable", "on"):
        hass.states.async_set(watch, state)
        await hass.async_block_till_done()
    hass.states.async_remove(watch)
    await hass.async_block_till_done()
    hass.states.async_set(watch, "on")
    await hass.async_block_till_done()
    assert fired(calls) == ["down", "problem"]


async def test_trigger_errors(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """A gone device, a disabled entity or a watch trigger without its watch."""
    info: Any = {"name": "t", "home_assistant_start": False, "variables": {}}
    action = AsyncMock()
    with pytest.raises(InvalidDeviceAutomationConfig):
        await device_trigger.async_attach_trigger(
            hass, {"device_id": "gone", "type": "went_down"}, action, info
        )
    ssl_device = device_id(hass, "monitor_mon_ssl")
    with pytest.raises(InvalidDeviceAutomationConfig):
        await device_trigger.async_attach_trigger(
            hass, {"device_id": ssl_device, "type": "domain_expires"}, action, info
        )
    org = device_id(hass, f"org_{ORG_ID}")
    with pytest.raises(InvalidDeviceAutomationConfig):
        await device_trigger.async_attach_trigger(
            hass, {"device_id": org, "type": "watch_ok"}, action, info
        )


async def test_conditions(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Every condition reads Home Assistant's own state."""
    web = device_id(hass, "monitor_mon_web")
    api = device_id(hass, "monitor_mon_api")
    host = device_id(hass, "host_host_1")
    org = device_id(hass, f"org_{ORG_ID}")
    watch = entity_id(hass, "binary_sensor", f"{ORG_ID}_watch_backups")
    status = entity_id(hass, "sensor", f"{ORG_ID}_monitor_mon_web_status")
    ssl = entity_id(hass, "sensor", f"{ORG_ID}_monitor_mon_web_ssl_days_left")
    online = entity_id(hass, "binary_sensor", f"{ORG_ID}_host_host_1_online")

    def check(device: str, kind: str, **extra: Any) -> bool:
        checker = device_condition.async_condition_from_config(
            hass,
            device_condition.CONDITION_SCHEMA(
                {
                    "condition": "device",
                    "domain": DOMAIN,
                    "device_id": device,
                    "type": kind,
                    **extra,
                }
            ),
        )
        return checker(hass, None)

    hass.states.async_set(status, "down")
    assert check(web, "is_down")
    assert not check(web, "is_up")
    hass.states.async_set(status, "up")
    assert check(web, "is_up")
    assert not check(web, "is_down")
    hass.states.async_set(ssl, "10")
    assert check(web, "certificate_within", days=10)
    assert not check(web, "certificate_within", days=9)
    hass.states.async_set(ssl, "unknown")
    assert not check(web, "certificate_within")
    assert not check(web, "domain_within")
    assert check(api, "has_open_incident")
    assert not check(web, "has_open_incident")
    assert not check("gone", "has_open_incident")
    assert check(host, "is_online")
    assert not check(host, "is_offline")
    hass.states.async_set(online, "off", {ATTR_DISK_USED: 95})
    assert check(host, "is_offline")
    assert check(host, "disk_above", percent=90)
    assert not check(host, "disk_above", percent=95)
    hass.states.async_set(online, "off", {})
    assert not check(host, "disk_above")
    hass.states.async_set(watch, "on")
    assert check(org, "watch_is_problem", entity_id=watch)
    assert not check(org, "watch_is_ok", entity_id=watch)
    assert not check("gone", "is_down")
    with pytest.raises(InvalidDeviceAutomationConfig):
        check(org, "watch_is_ok")


async def test_open_incident_from_the_monitor_itself(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Without the incident list the monitor's own current incident counts."""
    target = resolve_device(hass, device_id(hass, "monitor_mon_api"))
    assert target is not None
    init_integration.runtime_data.coordinator.data.incidents = {}
    assert has_open_incident(hass, target)
    init_integration.runtime_data.coordinator.data = None  # type: ignore[assignment]
    assert not has_open_incident(hass, target)
    assert number_state(hass, None) is None
    assert number_state(hass, "sensor.nothing") is None


async def test_actions(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """Each action runs the integration's own action for the monitor."""
    api = device_id(hass, "monitor_mon_api")
    base = {"domain": DOMAIN, "device_id": api}
    for kind in ("check_now", "pause", "resume", "acknowledge"):
        await device_action.async_call_action_from_config(
            hass, {**base, "type": kind}, {}, None
        )
    await device_action.async_call_action_from_config(
        hass, {**base, "type": "start_maintenance", "duration": 45}, {}, None
    )
    mock_client.check_now.assert_awaited_with("mon_api")
    mock_client.pause_monitor.assert_awaited_with("mon_api")
    mock_client.resume_monitor.assert_awaited_with("mon_api")
    mock_client.acknowledge_incident.assert_awaited_with(101)
    window = mock_client.create_maintenance_window.await_args
    assert window is not None
    assert "mon_api" in str(window)

    host = device_id(hass, "host_host_1")
    with pytest.raises(InvalidDeviceAutomationConfig):
        await device_action.async_call_action_from_config(
            hass, {"domain": DOMAIN, "device_id": host, "type": "pause"}, {}, None
        )
    target = resolve_device(hass, api)
    assert target is not None
    await hass.config_entries.async_unload(init_integration.entry_id)
    assert loaded_entry(hass, target) is None
    with pytest.raises(InvalidDeviceAutomationConfig):
        await device_action.async_call_action_from_config(
            hass, {**base, "type": "pause"}, {}, None
        )


async def test_actions_need_an_admin(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    hass_read_only_user: User,
) -> None:
    """A device action run as a non-admin user changes nothing in WatchFor."""
    api = device_id(hass, "monitor_mon_api")
    with pytest.raises(Unauthorized):
        await device_action.async_call_action_from_config(
            hass,
            {"domain": DOMAIN, "device_id": api, "type": "pause"},
            {},
            Context(user_id=hass_read_only_user.id),
        )
    mock_client.pause_monitor.assert_not_awaited()


async def test_domain_monitor_and_foreign_entities(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Domain (RDAP) monitors offer the domain items; other integrations' entities are ignored."""
    payloads = [
        *monitor_payloads(),
        {
            "id": "mon_dom",
            "name": "Domain",
            "type": "rdap",
            "target": "example.com",
            "status": "up",
        },
    ]

    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        return [Monitor.from_api(p) for p in payloads]

    mock_client.list_monitors.side_effect = list_monitors
    entry = await setup_entry(hass, make_config_entry())
    dom = device_id(hass, "monitor_mon_dom")
    assert "domain_expires" in types(await device_trigger.async_get_triggers(hass, dom))
    assert "domain_within" in types(
        await device_condition.async_get_conditions(hass, dom)
    )
    er.async_get(hass).async_get_or_create(
        "sensor", "other", "x1", device_id=dom, config_entry=entry
    )
    target = resolve_device(hass, dom)
    assert target is not None
    assert all(not e.startswith("sensor.other") for e in target.entities.values())
