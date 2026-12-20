"""Tests for the watch evaluators (pure Home Assistant state, no WatchFor)."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, EntityCategory
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.loader import IntegrationNotLoaded
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import describe
from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.watches import (
    BackupEvaluator,
    CustomEvaluator,
    DeviceHealthEvaluator,
    SystemHealthEvaluator,
    WatchResult,
    WatchSpec,
    describe_rule,
    device_class_of,
    has_target,
    resolve_entities,
)

from .conftest import NOW


@pytest.fixture(autouse=True)
async def frozen(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> FrozenDateTimeFactory:
    """All evaluator tests run at a fixed time, in UTC."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    return freezer


def spec(**kwargs: Any) -> WatchSpec:
    """A custom watch spec."""
    data: dict[str, Any] = {
        "id": "w1",
        "name": "Watch",
        "target": {"entity_id": ["sensor.t"]},
        "condition": "above",
        "value": "10",
    }
    data.update(kwargs)
    return WatchSpec.from_dict(data)


async def started(evaluator: Any) -> tuple[Any, MagicMock, MagicMock]:
    """Start an evaluator with mock callbacks."""
    on_change = MagicMock()
    on_occurrence = MagicMock()
    await evaluator.async_start(on_change, on_occurrence)
    return evaluator, on_change, on_occurrence


# ------------------------------------------------------------------- backups


def _backup_entities(entity_registry: er.EntityRegistry) -> tuple[str, str]:
    event = entity_registry.async_get_or_create(
        "event", "backup", "automatic_backup_event"
    )
    sensor = entity_registry.async_get_or_create(
        "sensor", "backup", "last_successful_automatic_backup"
    )
    return event.entity_id, sensor.entity_id


async def test_backups_not_set_up(hass: HomeAssistant) -> None:
    """Without the backup integration the watch reports it."""
    evaluator = BackupEvaluator(hass, "backups", "Backups", {})
    assert evaluator.available is False
    assert evaluator.scheduled is False
    assert evaluator.evaluate(NOW) == WatchResult(
        False, "Automatic backups are not set up in Home Assistant", 1
    )


async def test_backups(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    frozen: FrozenDateTimeFactory,
) -> None:
    """Failed, never, old and fine automatic backups."""
    event_id, sensor_id = _backup_entities(entity_registry)
    evaluator, on_change, _ = await started(
        BackupEvaluator(hass, "backups", "Backups", {"backup_max_age_hours": 24})
    )
    assert evaluator.available is True

    hass.states.async_set(sensor_id, "unknown")
    await hass.async_block_till_done()
    on_change.assert_called()
    # No schedule and no backup yet: automatic backups are simply not set up.
    assert evaluator.scheduled is False
    assert evaluator.evaluate(NOW).reason == (
        "Automatic backups are not set up in Home Assistant"
    )
    # Scheduled but none succeeded yet.
    next_id = entity_registry.async_get_or_create(
        "sensor", "backup", "next_scheduled_automatic_backup"
    ).entity_id
    evaluator._find_entities()
    hass.states.async_set(next_id, (NOW + timedelta(hours=3)).isoformat())
    assert evaluator.scheduled is True
    assert evaluator.evaluate(NOW).reason == "No successful automatic backup yet"

    success = NOW - timedelta(hours=2)
    hass.states.async_set(sensor_id, success.isoformat())
    result = evaluator.evaluate(NOW)
    assert result.ok is True
    assert result.reason == "Last successful backup 10:00"

    hass.states.async_set(
        event_id,
        (NOW - timedelta(hours=1)).isoformat(),
        {"event_type": "failed", "failed_reason": "upload_failed"},
    )
    # 0.7.2 QA: Home Assistant's reason in words, never its code.
    failed = evaluator.evaluate(NOW)
    assert failed == WatchResult(
        False, "Automatic backup failed: upload to a backup location failed", 1
    )
    # Failing since it failed, never since the last good backup.
    assert [i.since for i in failed.items] == [NOW - timedelta(hours=1)]
    assert evaluator.last_success == success
    hass.config.language = "lt"
    assert evaluator.evaluate(NOW).reason == (
        "Automatinė atsarginė kopija nepavyko: "
        "nepavyko įkelti į atsarginių kopijų vietą"
    )
    hass.config.language = "en"
    # A code it has no words for: "failed" alone, never the code.
    for code in ("unknown_error", "backup_manager_error", "something_new"):
        hass.states.async_set(
            event_id,
            (NOW - timedelta(hours=1)).isoformat(),
            {"event_type": "failed", "failed_reason": code},
        )
        assert evaluator.evaluate(NOW).reason == "Automatic backup failed"
    hass.states.async_set(
        event_id, (NOW - timedelta(hours=1)).isoformat(), {"event_type": "failed"}
    )
    assert evaluator.evaluate(NOW).reason == "Automatic backup failed"

    # A failure before the last success does not count.
    hass.states.async_set(
        event_id, (NOW - timedelta(hours=5)).isoformat(), {"event_type": "failed"}
    )
    assert evaluator.evaluate(NOW).ok is True

    hass.states.async_set(
        event_id, (NOW - timedelta(days=4)).isoformat(), {"event_type": "completed"}
    )
    old = NOW - timedelta(days=3)
    hass.states.async_set(sensor_id, old.isoformat())
    assert evaluator.evaluate(NOW) == WatchResult(
        False, "No successful automatic backup since 2026-12-08 12:00", 1
    )
    evaluator.stop()


async def test_backups_lithuanian(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Fail reasons follow the Home Assistant language."""
    hass.config.language = "lt"
    _, sensor_id = _backup_entities(entity_registry)
    hass.states.async_set(sensor_id, (NOW - timedelta(minutes=5)).isoformat())
    evaluator = BackupEvaluator(hass, "backups", "Backups", {})
    assert evaluator.evaluate(NOW).reason == "Paskutinė sėkminga kopija 11:55"


# ------------------------------------------------------------- device health


@pytest.fixture
def config_entry(hass: HomeAssistant) -> Generator[MockConfigEntry]:
    """A config entry that owns the test devices (set up and running)."""
    entry = MockConfigEntry(domain="zha")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    yield entry
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def _device(
    device_registry: dr.DeviceRegistry, entry: MockConfigEntry, name: str, **kw: Any
) -> dr.DeviceEntry:
    return device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("zha", name)}, name=name, **kw
    )


async def test_device_health(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
    frozen: FrozenDateTimeFactory,
) -> None:
    """Unavailable devices and low batteries, with exclusions."""
    plug = _device(device_registry, config_entry, "Plug")
    lamp = _device(device_registry, config_entry, "Lamp")
    named = _device(device_registry, config_entry, "Sensor")
    device_registry.async_update_device(named.id, name_by_user="Hall sensor")
    excluded = _device(device_registry, config_entry, "Excluded")
    disabled = _device(device_registry, config_entry, "Disabled")
    device_registry.async_update_device(
        disabled.id, disabled_by=dr.DeviceEntryDisabler.USER
    )

    def entity(domain: str, uid: str, device: dr.DeviceEntry, **kw: Any) -> str:
        return entity_registry.async_get_or_create(
            domain, kw.pop("platform", "zha"), uid, device_id=device.id, **kw
        ).entity_id

    plug_switch = entity("switch", "plug", plug)
    plug_power = entity("sensor", "plug_power", plug)
    lamp_light = entity("light", "lamp", lamp)
    hall = entity("binary_sensor", "hall", named)
    entity("sensor", "excluded", excluded)
    entity("sensor", "disabled", disabled)
    entity("sensor", "diag", plug, entity_category=EntityCategory.DIAGNOSTIC)
    entity("sensor", "tmpl", plug, platform="template")
    entity("button", "btn", plug)
    noisy = entity("sensor", "noisy", lamp)
    entity_registry.async_get_or_create("sensor", "zha", "no_device")
    off = entity_registry.async_get_or_create("sensor", "zha", "off", device_id=lamp.id)
    entity_registry.async_update_entity(
        off.entity_id, disabled_by=er.RegistryEntryDisabler.USER
    )
    battery_low = entity("sensor", "bat_low", lamp, original_device_class="battery")
    battery_ok = entity("sensor", "bat_ok", lamp, original_device_class="battery")
    battery_bin = entity(
        "binary_sensor", "bat_bin", named, original_device_class="battery"
    )
    battery_text = entity("sensor", "bat_text", lamp, original_device_class="battery")
    battery_gone = entity("sensor", "bat_gone", lamp, original_device_class="battery")
    battery_off = entity(
        "binary_sensor", "bat_off", lamp, original_device_class="battery"
    )
    entity("sensor", "bat_excluded", excluded, original_device_class="battery")
    entity(
        "sensor", "bat_tmpl", plug, original_device_class="battery", platform="group"
    )
    entity_registry.async_get_or_create(
        "sensor", "zha", "bat_nodev", original_device_class="battery"
    )
    entity("switch", "bat_switch", plug, original_device_class="battery")

    hass.states.async_set(plug_switch, "unavailable")
    hass.states.async_set(plug_power, "unavailable")
    hass.states.async_set(lamp_light, "on")
    hass.states.async_set(hall, "unknown")
    hass.states.async_set(battery_low, "9.6")
    hass.states.async_set(battery_ok, "80")
    hass.states.async_set(battery_bin, "on")
    hass.states.async_set(battery_text, "high")
    hass.states.async_set(battery_gone, "unavailable")
    hass.states.async_set(battery_off, "off")

    evaluator, on_change, _ = await started(
        DeviceHealthEvaluator(
            hass,
            "device_health",
            "Device health",
            {
                "unavailable_minutes": 10,
                "battery_threshold": 20,
                "exclude_entities": [noisy],
                "exclude_devices": [excluded.id],
            },
        )
    )
    # Just went unavailable: not yet reported.
    result = evaluator.evaluate(NOW)
    assert evaluator.watched_count == 3
    assert result.reason == "Hall sensor: battery low · Lamp: 10 %"
    later = NOW + timedelta(minutes=11)
    result = evaluator.evaluate(later)
    assert result == WatchResult(
        False,
        "Plug: offline. Hall sensor: battery low · Lamp: 10 %",
        3,
    )

    # Registry changes make the evaluator rebuild its list.
    entity_registry.async_update_entity(hall, name="Hall")
    await hass.async_block_till_done()
    assert evaluator._dirty is True
    assert evaluator.watched_count == 3
    device_registry.async_update_device(plug.id, name_by_user="Kitchen plug")
    await hass.async_block_till_done()
    assert evaluator._dirty is True
    hass.states.async_set(plug_switch, "on")
    hass.states.async_set(battery_low, "50")
    hass.states.async_set(battery_bin, "off")
    assert evaluator.evaluate(later) == WatchResult(
        True, "3 devices online, no low batteries"
    )
    evaluator.stop()
    # The two batteries left "low" (0.6.1: news at once, not at the tick).
    assert on_change.call_count == 2


async def test_device_health_unknown_counts(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
) -> None:
    """With include_unknown a device that only reports unknown is offline."""
    device = _device(device_registry, config_entry, "Sensor")
    entity_id = entity_registry.async_get_or_create(
        "sensor", "zha", "s", device_id=device.id
    ).entity_id
    hass.states.async_set(entity_id, "unknown")
    options = {"include_unknown": True, "unavailable_minutes": 1}
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", options)
    result = evaluator.evaluate(NOW + timedelta(days=2))
    assert result.reason == "Sensor: offline"
    # Without a state at all the device is not judged.
    hass.states.async_remove(entity_id)
    assert evaluator.evaluate(NOW).ok is True


async def test_device_health_after_a_restart(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
    frozen: FrozenDateTimeFactory,
) -> None:
    """Devices still coming back after a restart: no OK that would close an incident."""
    device = _device(device_registry, config_entry, "TV")
    tv = entity_registry.async_get_or_create(
        "media_player", "zha", "tv", device_id=device.id
    ).entity_id
    phone = _device(device_registry, config_entry, "Phone")
    battery = entity_registry.async_get_or_create(
        "sensor", "zha", "bat", device_id=phone.id, original_device_class="battery"
    ).entity_id
    hass.states.async_set(tv, "unavailable")
    hass.states.async_set(battery, "unknown")
    start = dt_util.utcnow()
    hass.set_state(CoreState.starting)
    try:
        evaluator = DeviceHealthEvaluator(
            hass, "device_health", "x", {"ignore_media_devices": False}
        )
    finally:
        hass.set_state(CoreState.running)

    # Offline, not yet for 15 minutes; a battery not reported yet: nothing.
    held = evaluator.evaluate(start + timedelta(minutes=5))
    assert held.ok is None
    # Never a bare "unknown" (0.6.5): checking, and from when it judges.
    assert held.reason.startswith("Checking: Home Assistant just started")
    assert held.pending == "starting"
    assert held.until is not None
    # Back in time: OK, even within the grace.
    hass.states.async_set(tv, "on")
    hass.states.async_set(battery, "80")
    assert evaluator.evaluate(start + timedelta(minutes=6)).ok is True
    # Offline again: held within the grace, the problem once it has lasted.
    hass.states.async_set(tv, "unavailable")
    assert evaluator.evaluate(start + timedelta(minutes=10)).ok is None
    result = evaluator.evaluate(start + timedelta(minutes=16))
    assert result.ok is False
    assert result.reason.startswith("TV: offline")

    # Set up while running (a reload): no hold, the usual OK meanwhile.
    reloaded = DeviceHealthEvaluator(
        hass, "device_health", "x", {"ignore_media_devices": False}
    )
    assert reloaded.evaluate(start + timedelta(minutes=10)).ok is True


async def test_startup_hold_is_capped(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
    frozen: FrozenDateTimeFactory,
) -> None:
    """Long thresholds don't keep a watch silent for more than 40 minutes."""
    phone = _device(device_registry, config_entry, "Phone")
    battery = entity_registry.async_get_or_create(
        "sensor", "zha", "bat", device_id=phone.id, original_device_class="battery"
    ).entity_id
    hass.states.async_set(battery, "unknown")
    failing = MockConfigEntry(domain="hue")
    failing.add_to_hass(hass)
    failing.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    start = dt_util.utcnow()
    hass.set_state(CoreState.starting)
    try:
        health = DeviceHealthEvaluator(
            hass, "device_health", "x", {"unavailable_minutes": 120}
        )
        system = SystemHealthEvaluator(
            hass,
            "system_health",
            "x",
            {"restart_grace_minutes": 120, "integration_grace_minutes": 1},
        )
    finally:
        hass.set_state(CoreState.running)
    assert health.evaluate(start + timedelta(minutes=39)).ok is None
    assert health.evaluate(start + timedelta(minutes=41)).ok is True
    # System health (0.6.5): 5 minutes after Home Assistant has started,
    # whatever the restart grace says.
    system.ha_started(start)
    assert system.evaluate(start + timedelta(minutes=4)).ok is None
    assert system.evaluate(start + timedelta(minutes=6)).ok is False
    failing.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_device_health_many_items(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
) -> None:
    """Long lists are cut after five names."""
    hass.config.language = "lt"
    for n in range(9):
        device = _device(device_registry, config_entry, f"D{n}")
        entity_id = entity_registry.async_get_or_create(
            "sensor", "zha", f"s{n}", device_id=device.id
        ).entity_id
        # Two stay online: 7 of 9 is not "the whole integration went away".
        hass.states.async_set(entity_id, "unavailable" if n < 7 else "on")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    result = evaluator.evaluate(NOW + timedelta(hours=1))
    assert result.problems == 7
    # Each by name, as many as fit (all seven here).
    assert result.reason == " · ".join(f"D{n}: neprisijungęs" for n in range(7))


# ------------------------------------------------------------- system health


async def test_system_health(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
) -> None:
    """Old updates, open repairs and failing integrations."""
    hass.states.async_set(
        "update.core", "on", {"title": "Core", "latest_version": "2026.12.3"}
    )
    hass.states.async_set("update.addon", "on", {"friendly_name": "Add-on"})
    hass.states.async_set("update.fresh", "off")
    failing = MockConfigEntry(domain="hue", title="me@example.com")
    failing.add_to_hass(hass)
    failing.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    broken = MockConfigEntry(domain="zwave", title="")
    broken.add_to_hass(hass)
    broken.mock_state(hass, ConfigEntryState.MIGRATION_ERROR)
    disabled = MockConfigEntry(domain="old", disabled_by=ConfigEntryDisabler.USER)
    disabled.add_to_hass(hass)
    ours = MockConfigEntry(domain=DOMAIN)
    ours.add_to_hass(hass)
    ours.mock_state(hass, ConfigEntryState.SETUP_ERROR)

    evaluator, on_change, _ = await started(
        SystemHealthEvaluator(hass, "system_health", "System", {"update_days": 7})
    )
    ir.async_create_issue(
        hass, "zha", "a", is_fixable=False, severity="error", translation_key="x"
    )
    ir.async_create_issue(
        hass, "zha", "b", is_fixable=False, severity="warning", translation_key="x"
    )
    ir.async_create_issue(
        hass,
        "homeassistant",
        "c",
        is_fixable=False,
        severity="critical",
        translation_key="x",
        issue_domain="mqtt",
    )
    ir.async_create_issue(
        hass, DOMAIN, "own", is_fixable=False, severity="error", translation_key="x"
    )
    ir.async_create_issue(
        hass,
        "zha",
        "dismissed",
        is_fixable=False,
        severity="error",
        translation_key="x",
    )
    ir.async_ignore_issue(hass, "zha", "dismissed", True)
    # "Restart required" after a Marketplace (or HACS) update is no problem.
    for domain in ("marketplace", "hacs"):
        ir.async_create_issue(
            hass,
            domain,
            "restart_required_123_v0.3.1",
            is_fixable=True,
            issue_domain=DOMAIN,
            severity="warning",
            translation_key="restart_required",
        )
    ir.async_create_issue(
        hass,
        "x",
        "restart_required",
        is_fixable=False,
        severity="warning",
        translation_key="y",
    )
    await hass.async_block_till_done()
    on_change.assert_called()

    # New repairs wait 10 minutes (reloads raise and clear some in seconds).
    assert evaluator.evaluate(NOW + timedelta(minutes=9)) == WatchResult(
        True, "No pending updates, repairs or failing integrations"
    )
    # Fresh updates and just-failed integrations are not reported yet.
    result = evaluator.evaluate(NOW + timedelta(minutes=10))
    assert result == WatchResult(False, "Open repairs (3): mqtt ×1, zha ×2", 3)
    later = NOW + timedelta(days=8)
    frozen.move_to(later)

    def loaded(hass: HomeAssistant, domain: str) -> Any:
        if domain == "hue":
            return SimpleNamespace(name="Philips Hue")
        raise IntegrationNotLoaded(domain)

    with patch(
        "custom_components.watchfor.watches.async_get_loaded_integration", loaded
    ):
        result = evaluator.evaluate(later)
    assert "me@example.com" not in result.reason
    assert result.problems == 7
    assert result.reason == (
        "Updates waiting for more than 7 days: Add-on, Core 2026.12.3. "
        "Open repairs (3): mqtt ×1, zha ×2. "
        "Integrations not loading: Philips Hue (retrying), zwave (migration failed)"
    )

    # Recovered integrations are forgotten.
    failing.mock_state(hass, ConfigEntryState.NOT_LOADED)
    broken.mock_state(hass, ConfigEntryState.NOT_LOADED)
    ours.mock_state(hass, ConfigEntryState.NOT_LOADED)
    for issue_id in ("a", "b", "dismissed"):
        ir.async_delete_issue(hass, "zha", issue_id)
    ir.async_delete_issue(hass, "homeassistant", "c")
    hass.states.async_set("update.core", "off")
    hass.states.async_set("update.addon", "off")
    assert evaluator.evaluate(later) == WatchResult(
        True, "No pending updates, repairs or failing integrations"
    )
    assert evaluator._failing_since == {}
    evaluator.stop()


async def test_system_health_after_a_restart(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
) -> None:
    """Judged 5 minutes after Home Assistant has started (0.6.5).

    A planned restart opened a System health incident for a minute: a repair
    from before the restart came back from storage before its integration
    loaded and cleared it. Nothing counts until Home Assistant has started
    and 5 more minutes passed; the watch says so (never a bare "unknown").
    """
    ir.async_create_issue(
        hass, "zha", "old", is_fixable=False, severity="error", translation_key="x"
    )
    frozen.move_to(NOW + timedelta(hours=1))
    start = dt_util.utcnow()
    hass.set_state(CoreState.starting)
    try:
        evaluator = SystemHealthEvaluator(hass, "system_health", "System", {})
    finally:
        hass.set_state(CoreState.running)
    # Still starting (no "started" yet): held, said in words, no time yet.
    held = evaluator.evaluate(start + timedelta(minutes=20))
    assert held.ok is None
    assert held.pending == "starting"
    assert held.until is None
    assert held.reason.startswith("Checking: Home Assistant is still starting")
    # Started at +2 min: judged from +7 min.
    evaluator.ha_started(start + timedelta(minutes=2))
    evaluator.ha_started(start + timedelta(minutes=9))  # only the first counts
    assert evaluator.judged_from() == start + timedelta(minutes=7)
    held = evaluator.evaluate(start + timedelta(minutes=6))
    assert held.ok is None
    assert held.until == start + timedelta(minutes=7)
    assert "judged from" in held.reason
    # Still there once the grace is over: it counts.
    assert evaluator.evaluate(start + timedelta(minutes=7)).reason == (
        "Open repairs (1): zha ×1"
    )
    ir.async_delete_issue(hass, "zha", "old")
    # Nothing held: OK even within the grace (no "checking" for nothing).
    fresh_start = dt_util.utcnow()
    hass.set_state(CoreState.starting)
    try:
        quiet = SystemHealthEvaluator(hass, "system_health", "System", {})
    finally:
        hass.set_state(CoreState.running)
    quiet.ha_started(fresh_start)
    assert quiet.evaluate(fresh_start + timedelta(minutes=1)).ok is True
    # A restart in the middle of the grace: a new evaluator, a new grace.
    ir.async_create_issue(
        hass, "mqtt", "new", is_fixable=False, severity="error", translation_key="x"
    )
    failing = MockConfigEntry(domain="hue")
    failing.add_to_hass(hass)
    failing.mock_state(hass, ConfigEntryState.SETUP_ERROR)
    assert quiet.evaluate(fresh_start + timedelta(minutes=4)).ok is None
    hass.set_state(CoreState.starting)
    try:
        again = SystemHealthEvaluator(hass, "system_health", "System", {})
    finally:
        hass.set_state(CoreState.running)
    again.ha_started(fresh_start + timedelta(minutes=4))
    assert again.evaluate(fresh_start + timedelta(minutes=8)).ok is None
    result = again.evaluate(fresh_start + timedelta(minutes=25))
    assert result.ok is False
    assert result.reason.startswith("Open repairs (1): mqtt ×1")
    # Cleared: OK.
    ir.async_delete_issue(hass, "mqtt", "new")
    failing.mock_state(hass, ConfigEntryState.NOT_LOADED)
    assert again.evaluate(fresh_start + timedelta(minutes=26)).ok is True


async def test_system_health_hears_home_assistant_start(hass: HomeAssistant) -> None:
    """The started event starts the grace; a reload while running has none."""
    hass.set_state(CoreState.starting)
    try:
        evaluator = SystemHealthEvaluator(hass, "system_health", "System", {})
    finally:
        hass.set_state(CoreState.running)
    on_change = MagicMock()
    await evaluator.async_start(on_change)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert evaluator.judged_from() is not None
    on_change.assert_called()
    evaluator.stop()
    running = SystemHealthEvaluator(hass, "system_health", "System", {})
    assert running.judged_from() is None
    assert running._start_hold(dt_util.utcnow()) is False


# -------------------------------------------------------------------- custom


@pytest.mark.parametrize(
    ("watch", "state", "attributes", "reason"),
    [
        (
            {"condition": "above", "value": "10"},
            "12.345",
            {"unit_of_measurement": "°C"},
            "T: 12.35 °C",
        ),
        ({"condition": "above", "value": "10"}, "9", {}, None),
        ({"condition": "below", "value": "10"}, "9", {}, "T: 9"),
        ({"condition": "below", "value": "x"}, "9", {}, None),
        ({"condition": "below", "value": "10"}, "abc", {}, None),
        ({"condition": "state_is", "value": "open, on"}, "ON", {}, "T: ON"),
        ({"condition": "state_is", "value": "open"}, "closed", {}, None),
        ({"condition": "state_not", "value": "home"}, "away", {}, "T: away"),
        ({"condition": "state_not", "value": "home"}, "home", {}, None),
        (
            {"condition": "attribute_is", "attribute": "mode", "value": "ECO"},
            "on",
            {"mode": "eco"},
            "T: mode = “eco”",
        ),
        (
            {"condition": "attribute_is", "attribute": "mode", "value": "eco"},
            "on",
            {},
            None,
        ),
        (
            {"condition": "unavailable"},
            "unavailable",
            {},
            "T: unavailable (since 12:00)",
        ),
        ({"condition": "unavailable"}, "on", {}, None),
        ({"condition": "above", "value": "1"}, "unknown", {}, None),
        ({"condition": "nonsense"}, "on", {}, None),
    ],
)
async def test_custom_conditions(
    hass: HomeAssistant,
    watch: dict[str, Any],
    state: str,
    attributes: dict[str, Any],
    reason: str | None,
) -> None:
    """Each condition judges one entity."""
    hass.states.async_set("sensor.t", state, {"friendly_name": "T", **attributes})
    evaluator, _, _ = await started(CustomEvaluator(hass, spec(**watch)))
    result = evaluator.evaluate(NOW)
    if reason is None:
        assert result == WatchResult(True, "1 watched, all OK")
    else:
        assert result == WatchResult(False, reason, 1)
    evaluator.stop()


async def test_custom_state_label_translated(hass: HomeAssistant) -> None:
    """States are shown as people see them (translated device-class state)."""
    assert await async_setup_component(hass, "binary_sensor", {})
    hass.states.async_set(
        "binary_sensor.leak",
        "on",
        {"friendly_name": "Leak", "device_class": "moisture"},
    )
    evaluator, _, _ = await started(
        CustomEvaluator(
            hass,
            spec(
                target={"entity_id": ["binary_sensor.leak"]},
                condition="state_is",
                value="on",
            ),
        )
    )
    assert evaluator.evaluate(NOW).reason == "Leak: wet"
    evaluator.stop()


async def test_door_left_open_with_ui_word(hass: HomeAssistant) -> None:
    """Live states: a door contact stores "on"; a watch saying "open" still fires.

    QA found "Door left open" with the value "open" never fired (a door's
    real state is on). The word the UI shows now means the stored state.
    """
    assert await async_setup_component(hass, "binary_sensor", {})
    hass.states.async_set(
        "binary_sensor.front_door",
        "off",
        {"friendly_name": "Front door", "device_class": "door"},
    )
    door = spec(
        target={"entity_id": ["binary_sensor.front_door"]},
        condition="state_is",
        value="open",
    )
    evaluator, on_change, _ = await started(CustomEvaluator(hass, door))
    assert evaluator.evaluate(NOW).ok is True
    hass.states.async_set(
        "binary_sensor.front_door",
        "on",
        {"friendly_name": "Front door", "device_class": "door"},
    )
    await hass.async_block_till_done()
    on_change.assert_called()
    assert evaluator.evaluate(NOW) == WatchResult(False, "Front door: open", 1)
    # The preview shows the UI word, not the stored state.
    assert describe_rule(hass, door) == "Alert me if Front door is open"
    assert describe_rule(hass, replace(door, value="on")) == (
        "Alert me if Front door is open"
    )
    closed = spec(
        target={"entity_id": ["binary_sensor.front_door"]},
        condition="state_not",
        value="closed",
    )
    evaluator.stop()
    evaluator, _, _ = await started(CustomEvaluator(hass, closed))
    assert evaluator.evaluate(NOW).ok is False
    evaluator.stop()


async def test_reason_follows_system_language_change(hass: HomeAssistant) -> None:
    """Switching the system language mid-run changes the next reason too."""
    hass.states.async_set("sensor.t", "9", {"friendly_name": "T"})
    evaluator, _, _ = await started(
        CustomEvaluator(hass, spec(condition="below", value="10"))
    )
    assert evaluator.evaluate(NOW).reason == "T: 9"
    hass.config.language = "lt"
    assert evaluator.evaluate(NOW).reason == "T: 9"
    evaluator.stop()


async def test_happens_by_door_opened_with_ui_word(hass: HomeAssistant) -> None:
    """'Garage opened by 07:00' counts the change to on when it says "open"."""
    hass.states.async_set(
        "binary_sensor.garage",
        "off",
        {"friendly_name": "Garage", "device_class": "garage_door"},
    )
    evaluator, _, on_occurrence = await started(
        CustomEvaluator(
            hass,
            spec(
                target={"entity_id": ["binary_sensor.garage"]},
                condition="happens_by",
                value="open",
            ),
        )
    )
    hass.states.async_set(
        "binary_sensor.garage",
        "on",
        {"friendly_name": "Garage", "device_class": "garage_door"},
    )
    await hass.async_block_till_done()
    on_occurrence.assert_called_once_with("Garage")
    evaluator.stop()


async def test_custom_missing_entity_unavailable(hass: HomeAssistant) -> None:
    """0.5.0: an entity Home Assistant doesn't have is not judged yet (never OK)."""
    evaluator, _, _ = await started(
        CustomEvaluator(hass, spec(condition="unavailable"))
    )
    result = evaluator.evaluate(NOW)
    assert (result.ok, result.reason) == (
        None,
        "Not in Home Assistant right now (1): T",
    )


async def test_custom_for_minutes_and_cleanup(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory
) -> None:
    """A problem must last 'for' minutes; recovery resets the clock."""
    hass.states.async_set("sensor.t", "20", {"friendly_name": "T"})
    evaluator, on_change, _ = await started(CustomEvaluator(hass, spec(for_minutes=5)))
    assert evaluator.evaluate(NOW).ok is True
    assert evaluator.evaluate(NOW + timedelta(minutes=6)).ok is False
    hass.states.async_set("sensor.t", "5", {"friendly_name": "T"})
    await hass.async_block_till_done()
    on_change.assert_called()
    assert evaluator.evaluate(NOW + timedelta(minutes=7)).ok is True
    assert evaluator._since == {}
    # A tracked id that vanished from the target is forgotten too.
    evaluator._since["sensor.gone"] = NOW
    evaluator.evaluate(NOW)
    assert evaluator._since == {}
    evaluator.stop()


@pytest.mark.parametrize(
    ("basis", "stale"),
    [("last_reported", True), ("last_changed", True), ("bogus", True)],
)
async def test_custom_stale(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, basis: str, stale: bool
) -> None:
    """Entities that stop reporting are stale after N hours."""
    hass.states.async_set("sensor.t", "1", {"friendly_name": "T"})
    evaluator, _, _ = await started(
        CustomEvaluator(hass, spec(condition="stale", stale_hours=2, stale_basis=basis))
    )
    assert evaluator.evaluate(NOW + timedelta(hours=1)).ok is True
    result = evaluator.evaluate(NOW + timedelta(hours=3))
    assert result.ok is not stale
    assert result.reason == "T: silent since 12:00"


async def test_custom_area_target_follows_registry(
    hass: HomeAssistant,
    area_registry: ar.AreaRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Area targets pick up entities added later; integration filters apply."""
    garage = area_registry.async_create("Garage")
    first = entity_registry.async_get_or_create("sensor", "zha", "a")
    entity_registry.async_update_entity(first.entity_id, area_id=garage.id)
    other = entity_registry.async_get_or_create("sensor", "hue", "b")
    entity_registry.async_update_entity(other.entity_id, area_id=garage.id)
    hass.states.async_set(first.entity_id, "1")
    hass.states.async_set(other.entity_id, "1")
    evaluator, on_change, _ = await started(
        CustomEvaluator(hass, spec(target={"area_id": garage.id}, integration="zha"))
    )
    assert evaluator.entity_ids == {first.entity_id}
    second = entity_registry.async_get_or_create("sensor", "zha", "c")
    entity_registry.async_update_entity(second.entity_id, area_id=garage.id)
    await hass.async_block_till_done()
    assert evaluator.entity_ids == {first.entity_id, second.entity_id}
    on_change.assert_called()
    entity_registry.async_update_entity(first.entity_id, area_id=None)
    await hass.async_block_till_done()
    assert evaluator.entity_ids == {second.entity_id}
    assert evaluator.preview() == "Alert me if sensor.zha_c goes above 10"
    evaluator.stop()


async def test_custom_target_without_matches(
    hass: HomeAssistant, area_registry: ar.AreaRegistry
) -> None:
    """An empty area falls back to resolving the target once."""
    empty = area_registry.async_create("Empty")
    evaluator, _, _ = await started(
        CustomEvaluator(hass, spec(target={"area_id": empty.id}))
    )
    assert evaluator.entity_ids == set()
    # 0.5.0: nothing to check is never "all OK"; nothing is reported.
    assert evaluator.evaluate(NOW) == WatchResult(None, "Nothing to check", silent=True)
    evaluator.stop()


async def test_custom_integration_only(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """An integration-only watch follows the integration's entities."""
    first = entity_registry.async_get_or_create("sensor", "zha", "a")
    hass.states.async_set(first.entity_id, "1")
    evaluator, on_change, _ = await started(
        CustomEvaluator(hass, spec(target={}, integration="zha"))
    )
    assert evaluator.entity_ids == {first.entity_id}
    on_change.reset_mock()
    hass.states.async_set(first.entity_id, "50")
    await hass.async_block_till_done()
    on_change.assert_called_once()
    assert evaluator.evaluate(NOW).ok is False

    # Unrelated registry change: same ids, no resubscription.
    on_change.reset_mock()
    entity_registry.async_get_or_create("sensor", "hue", "x")
    await hass.async_block_till_done()
    on_change.assert_not_called()
    second = entity_registry.async_get_or_create("sensor", "zha", "b")
    await hass.async_block_till_done()
    assert evaluator.entity_ids == {first.entity_id, second.entity_id}
    on_change.assert_called_once()
    evaluator.stop()
    on_change.reset_mock()
    hass.states.async_set(first.entity_id, "60")
    await hass.async_block_till_done()
    on_change.assert_not_called()


async def test_custom_without_any_target(hass: HomeAssistant) -> None:
    """A spec with neither target nor integration subscribes to nothing."""
    evaluator, _, _ = await started(CustomEvaluator(hass, spec(target={})))
    assert evaluator._unsubs == []
    assert evaluator.evaluate(NOW) == WatchResult(None, "Nothing to check", silent=True)


# ---------------------------------------------------------------- happens by


async def test_happens_by_state(hass: HomeAssistant) -> None:
    """State triggers count real changes (to the wanted value)."""
    hass.states.async_set("input_boolean.ran", "off", {"friendly_name": "Ran"})
    evaluator, on_change, on_occurrence = await started(
        CustomEvaluator(
            hass,
            spec(
                target={"entity_id": ["input_boolean.ran"]},
                condition="happens_by",
                value="on",
            ),
        )
    )
    assert evaluator.sends_keepalive is False
    assert evaluator.tick_interval is None
    on_change.reset_mock()
    # WatchFor judges it; the watch says what it waits for (never bare).
    waits = evaluator.evaluate(NOW)
    assert waits.ok is None
    assert waits.pending == "schedule"
    assert waits.reason == "Alert me if Ran has not become “on” by 07:00 every day"
    hass.states.async_set("input_boolean.ran", "off", {"friendly_name": "Ran", "a": 1})
    hass.states.async_set("input_boolean.ran", "unavailable")
    hass.states.async_set("input_boolean.ran", "idle")
    hass.states.async_set("input_boolean.ran", "on", {"friendly_name": "Ran"})
    await hass.async_block_till_done()
    on_occurrence.assert_called_once_with("Ran")
    on_change.assert_not_called()
    evaluator.stop()


async def test_happens_by_integration_state(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Integration targets also count changes for schedules."""
    entry = entity_registry.async_get_or_create("sensor", "zha", "a")
    evaluator, _, on_occurrence = await started(
        CustomEvaluator(
            hass,
            spec(target={}, integration="zha", condition="happens_by", value=""),
        )
    )
    hass.states.async_set(entry.entity_id, "1")
    await hass.async_block_till_done()
    on_occurrence.assert_called_once_with(entry.entity_id)
    evaluator.stop()


async def test_happens_by_automation(hass: HomeAssistant) -> None:
    """Automation triggers watch automation_triggered events."""
    evaluator, _, on_occurrence = await started(
        CustomEvaluator(
            hass,
            spec(
                target={"entity_id": ["automation.morning"]},
                condition="happens_by",
                trigger="automation",
            ),
        )
    )
    hass.bus.async_fire("automation_triggered", {"entity_id": "automation.other"})
    hass.bus.async_fire(
        "automation_triggered", {"entity_id": "automation.morning", "name": "Morning"}
    )
    hass.bus.async_fire("automation_triggered", {"entity_id": "automation.morning"})
    await hass.async_block_till_done()
    assert [c.args for c in on_occurrence.call_args_list] == [
        ("Morning",),
        ("automation.morning",),
    ]
    evaluator.stop()


async def test_happens_by_event(hass: HomeAssistant) -> None:
    """Event triggers listen for the event type."""
    evaluator, _, on_occurrence = await started(
        CustomEvaluator(
            hass,
            spec(target={}, condition="happens_by", trigger="event", event_type="done"),
        )
    )
    hass.bus.async_fire("done")
    await hass.async_block_till_done()
    on_occurrence.assert_called_once_with("done")
    evaluator.stop()


async def test_occurrence_without_callback(hass: HomeAssistant) -> None:
    """Occurrences are ignored when nobody listens."""
    evaluator = CustomEvaluator(
        hass,
        spec(
            target={"entity_id": ["automation.a"]},
            condition="happens_by",
            trigger="event",
            event_type="done",
        ),
    )
    await evaluator.async_start(MagicMock())
    hass.bus.async_fire("done")
    await hass.async_block_till_done()
    evaluator._automation_ran(MagicMock(data={"entity_id": "automation.a"}))
    evaluator._maybe_occurrence(
        hass.states.async_set("sensor.x", "1") or hass.states.get("sensor.x"), None
    )
    evaluator._changed()
    evaluator.stop()


# ----------------------------------------------------------------- helpers


async def test_spec_defaults_and_cron() -> None:
    """Stored watches tolerate missing keys."""
    watch = WatchSpec.from_dict({"id": 7})
    assert watch.name == "Watch"
    assert watch.condition == "unavailable"
    assert watch.key == "watch_7"
    assert watch.is_schedule is False
    assert WatchSpec.from_dict({"id": 1, "deadline": "18:45:00"}).cron_expression() == (
        "45 18 * * *"
    )
    assert WatchSpec.from_dict({"id": 1, "deadline": "6"}).cron_expression() == (
        "0 6 * * *"
    )
    assert has_target({"label_id": ["x"]}) is True
    assert has_target({"entity_id": []}) is False


async def test_resolve_entities(
    hass: HomeAssistant, entity_registry: er.EntityRegistry
) -> None:
    """Targets and integration filters combine."""
    zha = entity_registry.async_get_or_create("sensor", "zha", "a").entity_id
    hue = entity_registry.async_get_or_create("sensor", "hue", "b").entity_id
    off = entity_registry.async_get_or_create("sensor", "zha", "c")
    entity_registry.async_update_entity(
        off.entity_id, disabled_by=er.RegistryEntryDisabler.USER
    )
    assert resolve_entities(hass, {"entity_id": [zha, hue]}) == {zha, hue}
    assert resolve_entities(hass, {"entity_id": [zha, hue]}, "zha") == {zha}
    assert resolve_entities(hass, {}, "zha") == {zha}
    assert resolve_entities(hass, {}) == set()


async def test_describe_rule(hass: HomeAssistant) -> None:
    """Rule previews in plain language."""
    hass.states.async_set("sensor.a", "1", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.b", "1", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.c", "1", {"unit_of_measurement": "%"})
    two = spec(target={"entity_id": ["sensor.a", "sensor.b"]}, for_minutes=2.5)
    assert describe_rule(hass, two) == (
        "Alert me if any of 2 entities goes above 10 °C for 2.5 min"
    )
    mixed = spec(target={"entity_id": ["sensor.a", "sensor.c"]})
    assert describe_rule(hass, mixed) == "Alert me if any of 2 entities goes above 10"
    no_unit = spec(target={"entity_id": ["sensor.z"]}, condition="below", value="3")
    assert describe_rule(hass, no_unit) == "Alert me if sensor.z drops below 3"
    stale = spec(condition="stale", stale_hours=1.5, for_minutes=10)
    assert describe_rule(hass, stale) == (
        "Alert me if sensor.t has not reported for 1.5 h"
    )
    happens = spec(condition="happens_by", deadline="08:00", value="")
    assert describe_rule(hass, happens) == (
        "Alert me if sensor.t has not changed by 08:00 every day"
    )
    happens_to = spec(condition="happens_by", value="on", deadline="08:00")
    assert describe_rule(hass, happens_to, {"sensor.t"}) == (
        "Alert me if sensor.t has not become “on” by 08:00 every day"
    )
    hass.config.language = "lt"
    assert describe_rule(hass, happens_to) == (
        "Įspėti, jei sensor.t kasdien iki 08:00 nepasikeis į „on“"
    )
    hass.config.language = "en"
    # Several targets: any one of them is enough, so the alert means none did.
    both = {"entity_id": ["sensor.a", "sensor.b"]}
    many = spec(condition="happens_by", deadline="08:00", value="", target=both)
    assert describe_rule(hass, many) == (
        "Alert me if none of the 2 entities has changed by 08:00 every day"
    )
    many_to = spec(condition="happens_by", deadline="08:00", value="1", target=both)
    assert describe_rule(hass, many_to) == (
        "Alert me if none of the 2 entities has become “1” by 08:00 every day"
    )
    runs = {"entity_id": ["automation.a", "automation.b"]}
    many_runs = spec(
        condition="happens_by", deadline="08:00", trigger="automation", target=runs
    )
    assert describe_rule(hass, many_runs, {"automation.a", "automation.b"}) == (
        "Alert me if none of the 2 entities has run by 08:00 every day"
    )


async def test_device_class_of(hass: HomeAssistant) -> None:
    """The device class attribute, if any."""
    hass.states.async_set("sensor.a", "1", {"device_class": "battery"})
    hass.states.async_set("sensor.b", "1")
    assert device_class_of(hass.states.get("sensor.a")) == "battery"
    assert device_class_of(hass.states.get("sensor.b")) is None


async def test_evaluator_base_noop(hass: HomeAssistant) -> None:
    """The base subscription does nothing; stop is idempotent."""
    evaluator = DeviceHealthEvaluator(hass, "k", "n", {})
    evaluator._changed()  # no callback yet
    await BackupEvaluator(hass, "k", "n", {}).async_start(MagicMock())
    evaluator.stop()
    evaluator.stop()
    assert dt_util.utcnow() == NOW


async def test_device_health_skips_unknown_device(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
) -> None:
    """An entity whose device cannot be found is not watched."""
    device = _device(device_registry, config_entry, "Ghost")
    entity_id = entity_registry.async_get_or_create(
        "sensor", "zha", "s", device_id=device.id
    ).entity_id
    hass.states.async_set(entity_id, "unavailable")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    with patch.object(dr.DeviceRegistry, "async_get", return_value=None):
        result = evaluator.evaluate(NOW + timedelta(hours=1))
    # Never "0 devices online" (QA final): nothing counted says so.
    assert result == WatchResult(True, "Nothing to check")


async def test_device_health_watched_count_keeps_batteries(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
) -> None:
    """Asking how many devices are watched must not hide low batteries."""
    device = _device(device_registry, config_entry, "Remote")
    battery = entity_registry.async_get_or_create(
        "sensor", "zha", "bat", device_id=device.id, original_device_class="battery"
    ).entity_id
    hass.states.async_set(battery, "5")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    assert evaluator.watched_count == 1
    assert evaluator.evaluate(NOW).reason == "Remote: 5 %"


def test_every_backup_reason_has_words_in_every_language() -> None:
    """0.7.2 QA: each code Home Assistant's backup event says is worded in all 9 languages."""
    langs = ("en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR")
    for code in describe.BACKUP_REASONS:
        words = {lang: describe.text(lang, f"backup_reason_{code}") for lang in langs}
        assert all(w and "_" not in w for w in words.values()), words
        # Each language its own words (never the English fallback).
        assert len(set(words.values())) >= len(langs) - 1, words
