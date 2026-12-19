"""0.7.1: a faster check after a restart.

The start's hold ends as soon as everything a watch reads that reported
before the restart is back (a minute after the start at least); the restart
grace is only its longest. A check that was a problem never says OK while
held, and the restart's maintenance window goes at the first alive ping.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, EntityCategory
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor import describe
from custom_components.watchfor.api import (
    HomePingAnswer,
    MaintenanceWindow,
    WatchForConnectionError,
)
from custom_components.watchfor.const import (
    CONF_BATTERY_THRESHOLD,
    CONF_PRESETS,
    CONF_WATCHES,
)
from custom_components.watchfor.home import (
    _Track,
    async_ensure_home_pinger,
    async_get_home_pinger,
)
from custom_components.watchfor.home_report import STATUS_PROBLEM
from custom_components.watchfor.quiet import mark_quiet
from custom_components.watchfor.watches import (
    START_HOLD_MIN,
    BackupEvaluator,
    CustomEvaluator,
    DeviceHealthEvaluator,
    WatchSpec,
    ZigbeeEvaluator,
    memory_key,
    real_state,
)
from custom_components.watchfor.websocket import build_payload

from .conftest import (
    FREEZER_ENTITY,
    HOME_MONITOR,
    NOW,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import home_entry_data, home_ping, last_report, sent  # noqa: F401
from .test_zigbee import (  # noqa: F401
    BRIDGE_ENTITY,
    SimpleZ2M,
    make_entry,
    z2m,
)

GRACE = timedelta(minutes=15)
DEVICES = ("Hallway motion", "Kitchen plug", "Garden sensor")


@pytest.fixture
def owner(hass: HomeAssistant) -> Any:
    """A loaded integration the devices belong to (reset before teardown)."""
    entry = MockConfigEntry(domain="fake_zigbee")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    yield entry
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def add_device(
    hass: HomeAssistant, owner: MockConfigEntry, name: str
) -> tuple[str, str]:
    """A device with one motion sensor: (device id, entity id)."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("fake_zigbee", name)},
        name=name,
    )
    entity_id = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "fake_zigbee",
            f"{name}_motion",
            device_id=device.id,
            config_entry=owner,
        )
        .entity_id
    )
    return device.id, entity_id


def remember(
    hass_storage: dict[str, Any],
    entry: MockConfigEntry,
    online: list[str],
    offline: dict[str, datetime] | None = None,
) -> None:
    """Device health's count before the restart (as the last run saved it)."""
    key = memory_key(entry.entry_id, "device_health")
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {
            "online": online,
            "offline": {d: t.isoformat() for d, t in (offline or {}).items()},
        },
    }


def health_entry() -> MockConfigEntry:
    """A registered home with Device health only."""
    return make_config_entry(
        data=home_entry_data(),
        options=entry_options(
            **{
                CONF_PRESETS: {"alive": True, "device_health": True},
                CONF_WATCHES: [],
            }
        ),
    )


def before_restart(freezer: FrozenDateTimeFactory) -> None:
    """The clock before the restart: states set now are from the last run."""
    freezer.move_to(NOW - timedelta(minutes=5))


async def restart(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MockConfigEntry
) -> Any:
    """Set the entry up while Home Assistant starts (at NOW), then started."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    hass.set_state(CoreState.starting)
    await setup_entry(hass, entry)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry.runtime_data.heartbeats


async def at(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, when: datetime
) -> None:
    """The clock at ``when``; the minute tick and a report (if any) run."""
    freezer.move_to(when)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    for _ in range(24):
        freezer.tick(timedelta(seconds=0.25))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)


def statuses(ping: AsyncMock, since: int = 0) -> list[dict[str, str]]:
    """Every report's check statuses (by key), from the ``since``-th on."""
    return [
        {c["key"]: c["status"] for c in json.loads(body)["checks"]}
        for body, _ in sent(ping)[since:]
    ]


def shown(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> dict[str, Any]:
    """A watch as the card gets it."""
    return next(
        w
        for w in build_payload(hass, entry.entry_id)["entries"][0]["watches"]
        if w["id"] == key
    )


# --------------------------------------------------------------- device health


async def test_all_devices_back_ends_the_hold_early(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
) -> None:
    """Every device online before is back at +2 min: judged then, not at +15."""
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    for _, entity_id in made:
        hass.states.async_set(entity_id, "unavailable")
    entry = health_entry()
    remember(hass_storage, entry, [d for d, _ in made])
    manager = await restart(hass, freezer, entry)
    home = manager.home
    runner = manager.runners["device_health"]
    # Devices offline was a problem before the restart.
    home._tracks["devices_offline"] = _Track(status=STATUS_PROBLEM, since=NOW)
    assert runner.result is not None
    assert runner.result.ok is None
    assert runner.result.pending == "starting"
    assert runner.result.reason == describe.text(
        "en", "checking_devices_back", back=0, total=3, time="12:15"
    )
    card = shown(hass, entry, "device_health")
    assert (card["state"], card["pending"], card["back"], card["total"]) == (
        "unknown",
        "starting",
        0,
        3,
    )
    assert card["back_unit"] == "devices"
    assert card["pending_until"] == (NOW + GRACE).isoformat()
    await at(hass, freezer, NOW + timedelta(seconds=61))
    count = len(sent(home_ping))
    # Back one by one; the last one at two minutes.
    for _, entity_id in made:
        hass.states.async_set(entity_id, "off")
    await at(hass, freezer, NOW + timedelta(seconds=121))
    assert runner.result.ok is True
    assert "device_health" in manager.released
    assert statuses(home_ping, count)[-1]["devices_offline"] == "ok"
    card = shown(hass, entry, "device_health")
    assert card["state"] == "ok"
    assert "back" not in card
    # What is online now is the count for the next restart.
    assert manager.runners["device_health"].evaluator is not None
    memory = manager.runners["device_health"].evaluator.memory.data
    assert sorted(memory["online"]) == sorted(d for d, _ in made)
    assert memory["offline"] == {}
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_device_offline_before_is_judged_at_once(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
) -> None:
    """Offline for two days before the restart: offline at the early end, never OK."""
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    for _, entity_id in made:
        hass.states.async_set(entity_id, "off")
    gone_id, gone_entity = add_device(hass, owner, "Shed plug")
    hass.states.async_set(gone_entity, "unavailable")
    entry = health_entry()
    remember(
        hass_storage,
        entry,
        [d for d, _ in made],
        {gone_id: NOW - timedelta(days=2)},
    )
    manager = await restart(hass, freezer, entry)
    home = manager.home
    home._tracks["devices_offline"] = _Track(status=STATUS_PROBLEM, since=NOW)
    runner = manager.runners["device_health"]
    assert runner.result is not None
    # Its clock went on through the restart: a problem at once (as it was
    # before), never "starting" and then OK.
    assert runner.result.ok is False
    assert runner.result.reason.startswith("Shed plug: offline")
    item = next(i for i in runner.result.items if i.name == "Shed plug")
    assert item.since == NOW - timedelta(days=2)
    assert "device_health" not in manager.released
    # The others read as before the restart, but haven't reported since.
    await at(hass, freezer, NOW + timedelta(seconds=61))
    assert "device_health" not in manager.released
    assert runner.evaluator is not None
    assert runner.evaluator.back == (0, 3)
    freezer.move_to(NOW + timedelta(seconds=90))
    for _, entity_id in made:
        hass.states.async_set(entity_id, "off")
    await at(hass, freezer, NOW + timedelta(seconds=121))
    assert runner.result.ok is False
    assert "device_health" in manager.released
    reports = statuses(home_ping)
    assert reports
    assert all(s.get("devices_offline") != "ok" for s in reports)
    assert reports[-1]["devices_offline"] == "problem"
    # Still offline: its clock is kept for the next restart.
    assert runner.evaluator.memory.data["offline"] == {
        gone_id: (NOW - timedelta(days=2)).isoformat()
    }
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_sleepy_sensor_holds_until_the_grace(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
) -> None:
    """One device stays missing: held until the grace, then only it is offline.

    A check that was a problem never says OK meanwhile.
    """
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    # Unavailable from the start (as Home Assistant comes up).
    freezer.move_to(NOW)
    for _, entity_id in made:
        hass.states.async_set(entity_id, "unavailable")
    entry = health_entry()
    remember(hass_storage, entry, [d for d, _ in made])
    manager = await restart(hass, freezer, entry)
    manager.home._tracks["devices_offline"] = _Track(status=STATUS_PROBLEM, since=NOW)
    runner = manager.runners["device_health"]
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(seconds=30))
    for _, entity_id in made[:2]:
        hass.states.async_set(entity_id, "off")
    await at(hass, freezer, NOW + timedelta(seconds=121))
    assert runner.result is not None
    assert runner.result.ok is None
    assert runner.result.reason == describe.text(
        "en", "checking_devices_back", back=2, total=3, time="12:15"
    )
    card = shown(hass, entry, "device_health")
    assert (card["back"], card["total"]) == (2, 3)
    # Ten minutes in (past "gone after" for anything else): still held.
    await at(hass, freezer, NOW + timedelta(minutes=10, seconds=1))
    assert runner.result.ok is None
    assert "device_health" not in manager.released
    # The grace is over: only the sleepy one is offline (since the restart).
    await at(hass, freezer, NOW + GRACE + timedelta(seconds=1))
    assert runner.result.ok is False
    offline = [i for i in runner.result.items if not i.ok]
    assert [i.name for i in offline] == ["Garden sensor"]
    assert offline[0].since == NOW
    reports = statuses(home_ping, count)
    assert all(s["devices_offline"] != "ok" for s in reports)
    assert reports[-1]["devices_offline"] == "problem"
    # Counted again from now on (the next restart waits for these two).
    memory = runner.evaluator.memory.data if runner.evaluator else {}
    assert sorted(memory["online"]) == sorted(d for d, _ in made[:2])
    assert set(memory["offline"]) == {made[2][0]}
    await hass.config_entries.async_unload(entry.entry_id)


async def test_the_first_minute_is_held_even_when_all_is_back(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
) -> None:
    """Everything back at +10 s: still held until a minute after the start."""
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    for _, entity_id in made:
        hass.states.async_set(entity_id, "unavailable")
    entry = health_entry()
    remember(hass_storage, entry, [d for d, _ in made])
    manager = await restart(hass, freezer, entry)
    manager.home._tracks["devices_offline"] = _Track(status=STATUS_PROBLEM, since=NOW)
    runner = manager.runners["device_health"]
    freezer.move_to(NOW + timedelta(seconds=10))
    for _, entity_id in made:
        hass.states.async_set(entity_id, "off")
    await manager._evaluate(runner)
    assert runner.result is not None
    assert runner.result.ok is None
    assert runner.evaluator is not None
    assert runner.evaluator.back == (3, 3)
    assert manager.home._latest["devices_offline"].status == "unknown"
    freezer.move_to(NOW + START_HOLD_MIN - timedelta(seconds=1))
    await manager._evaluate(runner)
    assert runner.result.ok is None
    freezer.move_to(NOW + START_HOLD_MIN)
    await manager._evaluate(runner)
    assert runner.result.ok is True
    assert manager.home._latest["devices_offline"].status == "ok"
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("quiet", [False, True], ids=["plain", "quiet"])
async def test_a_reload_inside_the_hold_keeps_the_count_and_the_max(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
    quiet: bool,
) -> None:
    """An options save inside the hold: still waiting for the same devices.

    The end at the latest stays the start's; a watch whose hold already
    ended stays judged. A quiet reload (the dashboard's Ignore) too: the
    devices back are read again from Home Assistant, never forgotten.
    """
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    for _, entity_id in made:
        hass.states.async_set(entity_id, "unavailable")
    hass.states.async_set(FREEZER_ENTITY, "-18", {"unit_of_measurement": "°C"})
    entry = make_config_entry(
        data=home_entry_data(),
        options=entry_options(**{CONF_PRESETS: {"alive": True, "device_health": True}}),
    )
    remember(hass_storage, entry, [d for d, _ in made])
    manager = await restart(hass, freezer, entry)
    freezer.move_to(NOW + timedelta(seconds=30))
    for _, entity_id in made[:2]:
        hass.states.async_set(entity_id, "off")
    hass.states.async_set(FREEZER_ENTITY, "-18", {"unit_of_measurement": "°C"})
    await at(hass, freezer, NOW + timedelta(seconds=121))
    assert manager.runners["device_health"].evaluator is not None
    assert manager.runners["device_health"].evaluator.back == (2, 3)
    # The freezer watch's sensor reported again: its hold is over.
    assert WATCH_KEY in manager.released
    before = shown(hass, entry, "device_health")
    freezer.move_to(NOW + timedelta(minutes=3))
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_BATTERY_THRESHOLD: 25}
    )
    if quiet:
        mark_quiet(hass, entry.entry_id)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = entry.runtime_data.heartbeats
    assert manager.booted_at == NOW
    # When Home Assistant started goes on too: what reported since is back.
    assert manager.ha_started_at == NOW
    assert WATCH_KEY in manager.released
    runner = manager.runners["device_health"]
    assert runner.result is not None
    assert runner.result.ok is None
    assert runner.evaluator is not None
    assert runner.evaluator.back == (2, 3)
    after = shown(hass, entry, "device_health")
    assert after["pending_until"] == before["pending_until"]
    assert manager.home.hold_end() == NOW + GRACE
    # The freezer watch was judged before the reload: not held again.
    freezer_watch = manager.runners[WATCH_KEY].evaluator
    assert isinstance(freezer_watch, CustomEvaluator)
    assert freezer_watch.booted_at is None
    # The last one comes back: judged at once.
    freezer.move_to(NOW + timedelta(minutes=3, seconds=30))
    hass.states.async_set(made[2][1], "off")
    await at(hass, freezer, NOW + timedelta(minutes=4, seconds=1))
    assert runner.result.ok is True
    assert "device_health" in manager.released
    await hass.config_entries.async_unload(entry.entry_id)


async def restart_restored(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
    entities: list[str],
) -> Any:
    """A start where the integrations load after WatchFor and restore states.

    Like ZHA's sleepy devices (RestoreEntity): their last values, "available",
    written while Home Assistant starts, before any device reported.
    """
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    hass.set_state(CoreState.starting)
    await setup_entry(hass, entry)
    freezer.move_to(NOW + timedelta(seconds=20))
    for entity_id in entities:
        hass.states.async_set(entity_id, "off")
    freezer.move_to(NOW + timedelta(seconds=30))
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = entry.runtime_data.heartbeats
    assert manager.ha_started_at == NOW + timedelta(seconds=30)
    return manager


async def test_a_restored_value_waits_until_the_grace(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
) -> None:
    """Restored at the start and never reported again: held until the grace.

    Then judged as it reads (its integration says it's there).
    """
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    for _, entity_id in made:
        hass.states.async_set(entity_id, "unavailable")
    entry = health_entry()
    remember(hass_storage, entry, [d for d, _ in made])
    manager = await restart_restored(hass, freezer, entry, [e for _, e in made])
    manager.home._tracks["devices_offline"] = _Track(status=STATUS_PROBLEM, since=NOW)
    runner = manager.runners["device_health"]
    assert runner.result is not None
    assert runner.result.ok is None
    count = len(sent(home_ping))
    # Two report again; the sleepy one only reads as it was restored.
    freezer.move_to(NOW + timedelta(seconds=90))
    for _, entity_id in made[:2]:
        hass.states.async_set(entity_id, "off")
    await at(hass, freezer, NOW + timedelta(minutes=5, seconds=1))
    assert runner.result.ok is None
    assert runner.evaluator is not None
    assert runner.evaluator.back == (2, 3)
    assert "device_health" not in manager.released
    await at(hass, freezer, NOW + GRACE + timedelta(seconds=1))
    assert runner.result.ok is True
    assert "device_health" not in manager.released
    reports = statuses(home_ping, count)
    assert all(s["devices_offline"] != "ok" for s in reports[:-1])
    assert reports[-1]["devices_offline"] == "ok"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_restored_device_that_reports_is_back(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
) -> None:
    """The same, but it reports after the start (here its battery): back, judged then."""
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    sleepy_id = made[2][0]
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "fake_zigbee",
            "garden_battery",
            device_id=sleepy_id,
            config_entry=owner,
            original_device_class="battery",
            entity_category=EntityCategory.DIAGNOSTIC,
        )
        .entity_id
    )
    for _, entity_id in made:
        hass.states.async_set(entity_id, "unavailable")
    hass.states.async_set(battery, "80")
    entry = health_entry()
    remember(hass_storage, entry, [d for d, _ in made])
    manager = await restart_restored(
        hass, freezer, entry, [*(e for _, e in made), battery]
    )
    runner = manager.runners["device_health"]
    freezer.move_to(NOW + timedelta(seconds=90))
    for _, entity_id in made[:2]:
        hass.states.async_set(entity_id, "off")
    await at(hass, freezer, NOW + timedelta(minutes=2, seconds=1))
    assert runner.evaluator is not None
    assert runner.evaluator.back == (2, 3)
    # The sleepy sensor wakes up: its battery reports (its motion sensor not).
    freezer.move_to(NOW + timedelta(minutes=2, seconds=30))
    hass.states.async_set(battery, "79")
    await at(hass, freezer, NOW + timedelta(minutes=3, seconds=1))
    assert runner.result is not None
    assert runner.result.ok is True
    assert "device_health" in manager.released
    assert statuses(home_ping)[-1]["devices_offline"] == "ok"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_without_a_count_the_old_hold_stays(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,
) -> None:
    """The first restart after the update (nothing counted yet): as before."""
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    for _, entity_id in made:
        hass.states.async_set(entity_id, "off")
    hass.states.async_set(made[0][1], "unavailable")
    entry = health_entry()
    manager = await restart(hass, freezer, entry)
    runner = manager.runners["device_health"]
    assert runner.result is not None
    assert runner.result.ok is None
    assert runner.result.reason == describe.text(
        "en", "checking_devices_after_start", time="12:15"
    )
    assert "back" not in shown(hass, entry, "device_health")
    await at(hass, freezer, NOW + timedelta(minutes=5))
    assert runner.result.ok is None
    # Nothing waits any more: judged (the old rule), and counted from now.
    hass.states.async_set(made[0][1], "off")
    await at(hass, freezer, NOW + timedelta(minutes=6))
    assert runner.result.ok is True
    assert runner.evaluator is not None
    assert "online" not in runner.evaluator.memory.data
    await at(hass, freezer, NOW + GRACE + timedelta(minutes=1))
    assert len(runner.evaluator.memory.data["online"]) == 3
    await hass.config_entries.async_unload(entry.entry_id)


async def test_device_health_memory_and_ignored_devices(
    hass: HomeAssistant, owner: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """The count is read with care; ignored devices are no reason to wait."""
    before_restart(freezer)
    made = [add_device(hass, owner, name) for name in DEVICES]
    evaluator = DeviceHealthEvaluator(
        hass,
        "device_health",
        "Device health",
        {"snoozed_devices": {made[0][0]: "until_back"}},
    )
    # As restored while Home Assistant started: no report (not started yet).
    hass.states.async_set(made[1][1], "off")
    data = evaluator._clean_memory(
        {"online": [made[1][0], 5, made[2][0]], "offline": {made[0][0]: "nope"}}
    )
    assert data["online"] == sorted([made[1][0], made[2][0]])
    assert data["offline"] == {}
    assert evaluator._offline_before == {}
    assert evaluator.inputs_back(NOW) == (0, 2)
    evaluator.reported_after = NOW
    assert evaluator.inputs_back(NOW) == (0, 2)
    # It reports after the start: back.
    freezer.move_to(NOW + timedelta(seconds=20))
    hass.states.async_set(made[1][1], "off")
    assert evaluator.inputs_back(NOW) == (1, 2)
    # Seen back once counts, even if it drops again.
    hass.states.async_set(made[1][1], "unavailable")
    assert evaluator.inputs_back(NOW) == (1, 2)
    # Unknown or restored is no real reading.
    hass.states.async_set(made[2][1], "unknown")
    assert evaluator.inputs_back(NOW) == (1, 2)
    hass.states.async_set(made[2][1], "on", {"restored": True})
    assert evaluator.inputs_back(NOW) == (1, 2)
    assert real_state(None) is False
    # Not a list: never counted.
    evaluator._clean_memory({"online": "x"})
    assert evaluator.inputs_back(NOW) is None
    # Nothing to wait for and a minute in: over (and it stays over).
    evaluator._clean_memory({"online": []})
    assert evaluator.start_hold(NOW, NOW, NOW + GRACE) is True
    assert evaluator.back == (0, 0)
    assert evaluator.start_hold(NOW + START_HOLD_MIN, NOW, NOW + GRACE) is False
    assert evaluator.released is True
    assert evaluator.start_hold(NOW + START_HOLD_MIN, NOW, NOW + GRACE) is False
    # Past the latest end: no hold, nothing counted.
    other = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    other.booted_at = NOW
    assert other.booted_at == NOW
    assert other.start_hold(NOW + GRACE, NOW, NOW + GRACE) is False
    assert other.back is None
    assert other.released is False
    # A watch with nothing to count (Backups) never ends its hold early.
    assert BackupEvaluator(hass, "backups", "Backups", {}).inputs_back(NOW) is None


# -------------------------------------------------------------- custom watches


async def test_a_custom_watch_waits_for_its_sensors_that_reported(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Only the sensors that reported before; one down before, ignored or off: no wait.

    A sensor whose value was only restored at the start waits for a report.
    """
    before_restart(freezer)
    registry = er.async_get(hass)
    ids = [
        registry.async_get_or_create(
            "binary_sensor", "fake", f"door{n}", suggested_object_id=f"door_{n}"
        ).entity_id
        for n in range(5)
    ]
    registry.async_update_entity(ids[4], disabled_by=er.RegistryEntryDisabler.USER)
    for entity_id in ids[:3]:
        hass.states.async_set(entity_id, "unavailable")
    # Restored by its integration while Home Assistant started.
    hass.states.async_set(ids[3], "off")
    spec = WatchSpec.from_dict(
        {
            "id": "doors",
            "name": "Doors",
            "target": {"entity_id": ids},
            "condition": "state_is",
            "value": "on",
        }
    )
    evaluator = CustomEvaluator(hass, spec)
    await evaluator.async_start(MagicMock())
    # Not set up while Home Assistant started: nothing to wait for.
    assert evaluator.inputs_back(NOW) is None
    evaluator.booted_at = NOW
    evaluator.reported_after = NOW
    evaluator.missing_after = NOW + GRACE
    # Unavailable since before the start (its clock kept), one ignored.
    evaluator.unavailable_since = {
        ids[1]: NOW - timedelta(hours=2),
        ids[0]: NOW + timedelta(seconds=5),
    }
    evaluator.ignored_sensors = {ids[2]}
    evaluator.evaluate(NOW + timedelta(seconds=10))
    assert evaluator.back == (0, 2)
    freezer.move_to(NOW + timedelta(seconds=20))
    hass.states.async_set(ids[0], "off")
    evaluator.evaluate(NOW + timedelta(seconds=25))
    assert evaluator.back == (1, 2)
    # The restored one reports (the same value): back too.
    hass.states.async_set(ids[3], "off")
    evaluator.evaluate(NOW + timedelta(seconds=30))
    assert evaluator.back == (2, 2)
    assert evaluator.released is False
    assert evaluator.missing_after == NOW + GRACE
    evaluator.evaluate(NOW + timedelta(seconds=61))
    assert evaluator.released is True
    assert evaluator.back is None
    # What is still missing counts from now on (its clock went on).
    assert evaluator.missing_after == NOW + timedelta(seconds=61)
    evaluator.evaluate(NOW + timedelta(seconds=90))
    assert evaluator.missing_after == NOW + timedelta(seconds=61)
    evaluator.stop()


async def test_a_held_watch_says_how_many_sensors_are_back(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A problem before the restart, its sensor with no reading yet: held, "0 of 1".

    Once it reads again (and a minute is over) the verdict goes at once.
    """
    before_restart(freezer)
    hass.states.async_set(FREEZER_ENTITY, "unknown")
    entry = make_config_entry(options=entry_options(**{CONF_PRESETS: {"alive": True}}))
    manager = await restart(hass, freezer, entry)
    home = manager.home
    runner = manager.runners[WATCH_KEY]
    home._tracks[WATCH_KEY] = _Track(status=STATUS_PROBLEM, since=NOW)
    home.observe(runner)
    card = shown(hass, entry, WATCH_KEY)
    assert (card["state"], card["pending"], card["back"], card["total"]) == (
        "unknown",
        "starting",
        0,
        1,
    )
    assert card["back_unit"] == "sensors"
    count = len(sent(home_ping))
    await at(hass, freezer, NOW + timedelta(seconds=61))
    assert home._latest[WATCH_KEY].pending == "starting"
    hass.states.async_set(FREEZER_ENTITY, "-18", {"unit_of_measurement": "°C"})
    await at(hass, freezer, NOW + timedelta(seconds=70))
    assert home._latest[WATCH_KEY].status == "ok"
    assert WATCH_KEY in manager.released
    card = shown(hass, entry, WATCH_KEY)
    assert card["state"] == "ok"
    assert "back" not in card
    reports = statuses(home_ping, count)
    assert reports[-1][WATCH_KEY] == "ok"
    await hass.config_entries.async_unload(entry.entry_id)


# -------------------------------------------------------------------- Zigbee


async def test_the_zigbee_watch_ends_its_hold_when_its_coordinators_are_up(
    hass: HomeAssistant,
    z2m: SimpleZ2M,  # noqa: F811
) -> None:
    """Up before and up again: over; one down before the restart: no wait."""
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    evaluator.booted_at = NOW
    evaluator.hold_until = NOW + GRACE
    evaluator.evaluate(NOW + timedelta(seconds=30))
    assert evaluator.back == (0, 1)
    hass.states.async_set(BRIDGE_ENTITY, "on")
    evaluator.evaluate(NOW + timedelta(seconds=90))
    assert evaluator.released is True
    evaluator.stop()
    # Down when Home Assistant stopped: nothing to wait for.
    down = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await down.async_start(MagicMock())
    down._clean_memory(
        {"down_since": {c.key: NOW.isoformat() for c in down.coordinators}}
    )
    assert down.inputs_back(NOW) == (0, 0)
    down.stop()


# ----------------------------------------------------------- restart window


def restart_window() -> MaintenanceWindow:
    """The window this home opened when Home Assistant stopped."""
    return MaintenanceWindow.from_api(
        {
            "id": "mw-restart",
            "name": "test home · Home Assistant restart",
            "state": "active",
            "monitor_ids": [HOME_MONITOR],
        }
    )


async def test_the_restart_window_goes_at_the_first_alive_ping(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The first alive ping fails, the next one (60 s) gets through: gone then.

    Never later at the 90 s timer as well.
    """
    mock_client.list_maintenance_windows.return_value = [restart_window()]
    alive_calls: list[float] = []
    answer = HomePingAnswer(200, 60, "active")

    async def ping(*args: Any, **kwargs: Any) -> HomePingAnswer:
        if args[2] is None:
            alive_calls.append(1)
            if len(alive_calls) == 1:
                raise WatchForConnectionError("no route")
        return answer

    mock_send_ping.side_effect = ping
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    hass.set_state(CoreState.starting)
    entry = await setup_entry(hass, make_config_entry())
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert alive_calls == [1]
    mock_client.delete_maintenance_window.assert_not_awaited()
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(alive_calls) == 2
    mock_client.delete_maintenance_window.assert_awaited_once_with("mw-restart")
    freezer.tick(timedelta(seconds=40))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_client.delete_maintenance_window.assert_awaited_once_with("mw-restart")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_the_restart_window_goes_if_the_ping_came_first(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The alive ping got through before the watches started: gone at once."""
    mock_client.list_maintenance_windows.return_value = [restart_window()]
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    hass.set_state(CoreState.starting)
    entry = make_config_entry()
    entry.add_to_hass(hass)
    # The dead-man switch starts first (it needs only the stored ping URL).
    async_ensure_home_pinger(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    assert pinger.pings_sent == 1
    mock_client.delete_maintenance_window.assert_not_awaited()
    hass.states.async_set(FREEZER_ENTITY, "-18", {"unit_of_measurement": "°C"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    hass.set_state(CoreState.running)
    mock_client.delete_maintenance_window.assert_awaited_once_with("mw-restart")
    assert entry.runtime_data.heartbeats._restart_cleanup_done is True
    await hass.config_entries.async_unload(entry.entry_id)
