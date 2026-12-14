"""0.6.0: newly paired safety sensors, battery options, removal of the home."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.api import WatchForError
from custom_components.watchfor.const import (
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_CRITICAL_SAFETY,
    CONF_BATTERY_THRESHOLD,
    CONF_HOME,
    CONF_NEW_SAFETY_SENSOR,
    CONF_PRESETS,
    CONF_WATCHES,
    DOMAIN,
)
from custom_components.watchfor.repairs import async_create_fix_flow
from custom_components.watchfor.safety import family, sensor_name, watch_family
from custom_components.watchfor.watches import WatchSpec

from .conftest import MockClient, entry_options, make_config_entry, setup_entry
from .test_home import home_entry_data, home_ping  # noqa: F401

LEAK_WATCH: dict[str, Any] = {
    "id": "aaaaaaaaaaaa",
    "name": "Water leak",
    "condition": "state_is",
    "value": "on",
    "severity": "critical",
    "group": "safety",
}


def _leak(hass: HomeAssistant, uid: str, platform: str = "shelly") -> str:
    entity_id = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor", platform, uid, original_device_class="moisture"
        )
        .entity_id
    )
    hass.states.async_set(entity_id, "off")
    return entity_id


async def _entry(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    first = _leak(hass, "leak_one")
    watch = {**LEAK_WATCH, "target": {"entity_id": [first]}}
    return await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [watch], **options}
            )
        ),
    )


async def _pair(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, uid: str, **kw: Any
) -> str:
    entity_id = _leak(hass, uid, **kw)
    freezer.tick(timedelta(seconds=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entity_id


async def test_a_new_leak_sensor_joins_by_itself(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Acceptance (auto): paired → in the Safety watch, a notification."""
    entry = await _entry(hass)
    with patch(
        "custom_components.watchfor.safety.persistent_notification.async_create"
    ) as notify:
        new = await _pair(hass, freezer, "leak_two")
    targets = entry.options[CONF_WATCHES][0]["target"]["entity_id"]
    assert new in targets
    assert len(targets) == 2
    assert "Water leak" in notify.call_args.args[1]
    # Another kind of sensor, a disabled one, a diagnostic one: left alone.
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "binary_sensor", "shelly", "door", original_device_class="door"
    )
    registry.async_get_or_create(
        "binary_sensor",
        "shelly",
        "off",
        original_device_class="moisture",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    registry.async_get_or_create(
        "sensor", "shelly", "temp", original_device_class="temperature"
    )
    freezer.tick(timedelta(seconds=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(entry.options[CONF_WATCHES][0]["target"]["entity_id"]) == 2


async def test_ask_first_through_repairs(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Acceptance (ask): a Repairs issue; Submit adds it."""
    entry = await _entry(hass, **{CONF_NEW_SAFETY_SENSOR: "ask"})
    new = await _pair(hass, freezer, "leak_two")
    issue_id = f"new_safety_sensor_{entry.entry_id}_{new}"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {
        "sensor": sensor_name(hass, new),
        "watch": "Water leak",
    }
    assert new not in entry.options[CONF_WATCHES][0]["target"]["entity_id"]
    flow = await async_create_fix_flow(hass, issue_id, issue.data)
    flow.hass = hass
    result = await flow.async_step_init()
    assert result["type"] == FlowResultType.FORM
    assert result["description_placeholders"]["entity_id"] == new
    result = await flow.async_step_init({})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert new in entry.options[CONF_WATCHES][0]["target"]["entity_id"]
    # Twice: nothing new.
    flow = await async_create_fix_flow(hass, issue_id, issue.data)
    flow.hass = hass
    assert (await flow.async_step_init({}))["type"] == FlowResultType.ABORT


async def test_home_mode_resends_the_checks(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """In home mode the check list goes to WatchFor again (PUT /checks)."""
    first = _leak(hass, "leak_one")
    watch = {**LEAK_WATCH, "target": {"entity_id": [first]}}
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(),
            options=entry_options(
                **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [watch]}
            ),
        ),
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    puts = mock_client.put_home_checks.await_count
    await _pair(hass, freezer, "leak_two")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.put_home_checks.await_count == puts + 1
    assert entry.data[CONF_HOME]["checks_sig"]


async def test_which_watches_take_new_sensors(hass: HomeAssistant) -> None:
    """One kind of sensor, named one by one, not waiting: only those."""
    leak = _leak(hass, "a")
    door = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor", "shelly", "d", original_device_class="door"
        )
        .entity_id
    )

    def spec(**kw: Any) -> WatchSpec:
        return WatchSpec.from_dict({**LEAK_WATCH, **kw})

    assert watch_family(hass, spec(target={"entity_id": [leak]})) == "leak"
    assert watch_family(hass, spec(target={"entity_id": [leak, door]})) is None
    assert watch_family(hass, spec(target={"area_id": ["kitchen"]})) is None
    assert watch_family(hass, spec(target={"entity_id": [leak]}, waiting=True)) is None
    assert (
        watch_family(hass, spec(target={"entity_id": [leak]}, group="watches")) is None
    )
    assert family(hass, "sensor.x") is None
    assert family(hass, "binary_sensor.unknown") is None
    assert sensor_name(hass, "binary_sensor.nowhere") == "binary_sensor.nowhere"


async def test_battery_levels_in_the_options(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Both levels are changeable; a critical one above the low one is refused."""
    entry = await setup_entry(hass, make_config_entry())
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "advanced"}
    )
    assert result["step_id"] == "advanced"
    keys = {str(k) for k in result["data_schema"].schema}
    assert {CONF_BATTERY_CRITICAL, CONF_BATTERY_CRITICAL_SAFETY} <= keys
    base = {
        k.schema: k.default()
        for k in result["data_schema"].schema
        if hasattr(k, "default") and callable(k.default)
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **base,
            CONF_BATTERY_THRESHOLD: 15,
            CONF_BATTERY_CRITICAL: 20,
            CONF_BATTERY_CRITICAL_SAFETY: 10,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {CONF_BATTERY_CRITICAL: "critical_above_low"}
    # Safety sensors' limit below the critical one: refused too.
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **base,
            CONF_BATTERY_THRESHOLD: 25,
            CONF_BATTERY_CRITICAL: 10,
            CONF_BATTERY_CRITICAL_SAFETY: 5,
        },
    )
    assert result["errors"] == {CONF_BATTERY_CRITICAL_SAFETY: "safety_below_critical"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **base,
            CONF_BATTERY_THRESHOLD: 25,
            CONF_BATTERY_CRITICAL: 7,
            CONF_BATTERY_CRITICAL_SAFETY: 12,
        },
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_BATTERY_CRITICAL] == 7
    assert entry.options[CONF_BATTERY_CRITICAL_SAFETY] == 12


async def test_removing_the_entry_removes_the_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """Delete mode: the home goes; its issues too; a failure is only logged."""
    entry = await setup_entry(hass, make_config_entry(data=home_entry_data()))
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"home_unmerged_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="home_unmerged",
    )
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    mock_client.delete_home.assert_awaited_once()
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_unmerged_{entry.entry_id}"
    )
    mock_client.delete_home.side_effect = WatchForError("down", status=503)
    data = home_entry_data()
    data["heartbeats"] = {}
    entry = await setup_entry(hass, make_config_entry(data=data))
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert mock_client.delete_home.await_count == 2
