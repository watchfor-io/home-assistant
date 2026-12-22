"""0.7.1 review 2: the Zigbee hold and the check list, as a reviewer broke them.

- P2: a reload or a restart while the bridge was away forgot the held
  verdicts; in a mixed home Device health then told WatchFor "OK" (the plug
  offline, a low binary battery), closing the incidents only to open new ones
  when the bridge came back. The devices held offline and a binary battery's
  last state are kept in the watch's memory now.
- P3: a hold lasts a week at most (then "not checked"); a bridge without its
  connection state sensor holds nothing (its devices report as they are); a
  held battery is the same "low" as a live one; a PUT /checks finishing after
  the entry was removed leaves nothing behind; callers queued behind a PUT
  that failed wait for the retry.
- The hold ends when the bridge or Zigbee2MQTT is removed; an unload while
  the urgencies are read sends nothing afterwards.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    EVENT_HOMEASSISTANT_FINAL_WRITE,
    EVENT_HOMEASSISTANT_STARTED,
)
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.dispatcher import async_dispatcher_connect
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor import watches
from custom_components.watchfor.api import (
    HomeAlerting,
    WatchForNotFoundError,
    WatchForRateLimitError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    HOME_ALERTING_REFRESH,
    SIGNAL_STATUS_UPDATED,
)
from custom_components.watchfor.watches import HELD_MAX, DeviceHealthEvaluator

from .conftest import NOW, MockClient, make_config_entry, setup_entry
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_alerting_review import Gate, refresh
from .test_v071_bridge_hold import NOTE, away, reports, start, zigbee_entry
from .test_v071_restart import at, health_entry
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]


@pytest.fixture
def saved_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """The watches' memory saved at once, as it is a minute later at home.

    A frozen clock never reaches a delayed save; a reload reads the store.
    """
    monkeypatch.setattr(watches, "MEMORY_SAVE_DELAY", 0)


def hue_home(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Any,
) -> str:
    """A Hue lamp (online) and a Hue remote's battery (fine): judged live."""
    hue = make_entry("hue")
    lamp = device_registry.async_get_or_create(
        config_entry_id=hue.entry_id, identifiers={("hue", "lamp")}, name="Lamp"
    )
    lamp_entity = entity_registry.async_get_or_create(
        "light", "hue", "lamp", device_id=lamp.id, config_entry=hue
    ).entity_id
    remote = device_registry.async_get_or_create(
        config_entry_id=hue.entry_id, identifiers={("hue", "remote")}, name="Remote"
    )
    remote_battery = entity_registry.async_get_or_create(
        "sensor",
        "hue",
        "remote_battery",
        device_id=remote.id,
        config_entry=hue,
        original_device_class="battery",
    ).entity_id
    hass.states.async_set(lamp_entity, "on")
    hass.states.async_set(remote_battery, "90")
    return lamp_entity


def door_low(entity_registry: er.EntityRegistry, z2m: SimpleZ2M) -> str:
    """The front door's "battery low" (binary, no level) on Zigbee2MQTT."""
    return entity_registry.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "door_battery_low",
        device_id=z2m.device_ids["Front door"],
        config_entry=z2m.mqtt,
        original_device_class="battery",
    ).entity_id


def mixed_before(hass: HomeAssistant, z2m: SimpleZ2M, low: str) -> None:
    """The bridge up: its plug offline, the door's binary battery low."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(z2m.devices["Front door"], "120")
    hass.states.async_set(z2m.devices["Kitchen plug"], "unavailable")
    hass.states.async_set(z2m.battery, "80")
    hass.states.async_set(low, "on")


def held(docs: list[dict[str, dict[str, Any]]]) -> None:
    """Every report: the plug offline, the door's battery low, as before."""
    assert docs
    for doc in docs:
        offline, battery = doc["devices_offline"], doc["batteries_low"]
        assert (offline["status"], battery["status"]) == ("problem", "problem"), doc
        assert offline["summary"].startswith("Kitchen plug: offline")
        assert battery["summary"] == "Front door: battery low"


def plug_since(docs: list[dict[str, dict[str, Any]]]) -> list[str]:
    """Since when each report says the plug is offline."""
    return [
        item["since"]
        for doc in docs
        for item in doc["devices_offline"]["items"]
        if item["name"] == "Kitchen plug" and not item["ok"]
    ]


def episodes(entry: MockConfigEntry) -> dict[str, Any]:
    """The open problems as the home tracks them (never a new episode)."""
    tracks = entry.runtime_data.heartbeats.home._tracks
    return {
        key: (tracks[key].problem_since, tracks[key].last)
        for key in ("devices_offline", "batteries_low")
    }


async def test_a_reload_keeps_what_the_bridge_hides(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Any,
    z2m: SimpleZ2M,
    saved_at_once: None,
) -> None:
    """Mixed home, bridge away, reloaded: the same problems, never OK."""
    hue_home(hass, device_registry, entity_registry, make_entry)
    low = door_low(entity_registry, z2m)
    mixed_before(hass, z2m, low)
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry
    await at(hass, freezer, NOW + timedelta(minutes=20))
    held(reports(home_ping)[-1:])
    before = episodes(entry)
    assert all(since is not None and last is None for since, last in before.values())

    away(hass, z2m)
    hass.states.async_set(low, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=25))
    held(reports(home_ping)[-1:])
    count = len(sent(home_ping))

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    for minutes in (27, 29, 45):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    held(reports(home_ping, count))
    assert episodes(entry) == before
    count = len(sent(home_ping))

    # Back, as it was: the same problems still, never a new episode.
    mixed_before(hass, z2m, low)
    await at(hass, freezer, NOW + timedelta(minutes=46))
    await at(hass, freezer, NOW + timedelta(minutes=47))
    held(reports(home_ping, count))
    assert episodes(entry) == before
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_restart_keeps_what_the_bridge_hides(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Any,
    z2m: SimpleZ2M,
) -> None:
    """Restarted while the bridge is away: the same problems from the start."""
    hue_home(hass, device_registry, entity_registry, make_entry)
    low = door_low(entity_registry, z2m)
    mixed_before(hass, z2m, low)
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    entry = manager.entry
    await at(hass, freezer, NOW + timedelta(minutes=20))
    (offline_since,) = plug_since(reports(home_ping)[-1:])
    away(hass, z2m)
    hass.states.async_set(low, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=25))
    before = episodes(entry)
    # Shut down: what waits to be saved is written (as Home Assistant does).
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    # Home Assistant starts again an hour later, Zigbee2MQTT still away.
    later = NOW + timedelta(hours=1)
    freezer.move_to(later)
    count = len(sent(home_ping))
    hass.set_state(CoreState.starting)
    assert await hass.config_entries.async_setup(entry.entry_id)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    for minutes in (1, 3, 10):
        await at(hass, freezer, later + timedelta(minutes=minutes))
    # From the first report on: the plug offline since it went, never anew.
    after = reports(home_ping, count)
    held(after)
    assert set(plug_since(after)) == {offline_since}
    assert episodes(entry) == before
    await hass.config_entries.async_unload(entry.entry_id)


async def test_offline_before_the_bridge_left_is_offline_when_it_is_back(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Offline a minute, then the bridge goes; back an hour on: offline at once."""
    plug = z2m.devices["Kitchen plug"]
    hass.states.async_set(BRIDGE_ENTITY, "on")
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "120")
    hass.states.async_set(z2m.battery, "80")
    manager = await start(hass, freezer, zigbee_entry(mock_client))
    freezer.move_to(NOW + timedelta(minutes=2))
    hass.states.async_set(plug, "unavailable")
    await at(hass, freezer, NOW + timedelta(minutes=3))
    # Offline, not for long enough yet: no problem.
    assert reports(home_ping)[-1]["devices_offline"]["status"] == "ok"
    freezer.move_to(NOW + timedelta(minutes=10))
    away(hass, z2m)
    await at(hass, freezer, NOW + timedelta(minutes=11))
    await at(hass, freezer, NOW + timedelta(minutes=30))
    count = len(sent(home_ping))

    # Back after an hour; Zigbee2MQTT writes the plug's state anew (still
    # offline): offline since it went, so a problem at once (never 15 more
    # minutes of "offline, waiting").
    freezer.move_to(NOW + timedelta(minutes=70))
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(plug, "unknown")
    hass.states.async_set(plug, "unavailable")
    hass.states.async_set(z2m.devices["Front door"], "120")
    hass.states.async_set(z2m.battery, "80")
    await at(hass, freezer, NOW + timedelta(minutes=71))
    back = reports(home_ping, count)
    assert back
    offline = back[-1]["devices_offline"]
    assert offline["status"] == "problem"
    assert offline["summary"].startswith("Kitchen plug: offline")
    assert set(plug_since(back[-1:])) == {
        (NOW + timedelta(minutes=2)).isoformat().replace("+00:00", "Z")
    }
    await hass.config_entries.async_unload(manager.entry.entry_id)


async def evaluator_of(hass: HomeAssistant) -> DeviceHealthEvaluator:
    """Device health on its own (its memory in memory only)."""
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await evaluator.async_start(MagicMock())
    return evaluator


def zigbee_low(hass: HomeAssistant, z2m: SimpleZ2M) -> None:
    """The bridge up: the plug offline for a while, the door's battery low."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(z2m.devices["Front door"], "120")
    hass.states.async_set(z2m.devices["Kitchen plug"], "unavailable")
    hass.states.async_set(z2m.battery, "15")


async def test_a_hold_lasts_a_week_at_most(
    hass: HomeAssistant, z2m: SimpleZ2M, freezer: FrozenDateTimeFactory
) -> None:
    """Away for longer than a week: a low battery stays low; an offline device stays offline.

    0.7.2 review: an offline device that can't report is offline, for as long
    as its coordinator is away (never OK a week on, never a new incident when
    it's back still offline). 0.7.4: a low battery too (a fine one is held a
    week, as long as its level is remembered: tests/test_v074_battery_hold.py).
    """
    zigbee_low(hass, z2m)
    evaluator = await evaluator_of(hass)
    later = NOW + timedelta(hours=1)
    assert evaluator.evaluate(later).reason == "Kitchen plug: offline. Front door: 15 %"
    freezer.move_to(later)
    away(hass, z2m)
    result = evaluator.evaluate(later + HELD_MAX - timedelta(minutes=1))
    assert result.ok is False
    split = evaluator.split
    # A held level is low as a live one is (never sorted as a binary one).
    assert (split.low, split.critical, split.offline) == (
        ("Front door: 15 %",),
        (),
        ("Kitchen plug: offline",),
    )
    # A week on, and a month: the battery still low; the device still offline.
    for away_for in (HELD_MAX + timedelta(minutes=1), timedelta(days=30)):
        result = evaluator.evaluate(later + away_for)
        assert (result.ok, result.reason) == (
            False,
            f"Kitchen plug: offline. Front door: 15 %. {NOTE}",
        )
        assert (evaluator.split.low, evaluator.split.offline) == (
            ("Front door: 15 %",),
            ("Kitchen plug: offline",),
        )
    evaluator.stop()


async def test_a_restart_never_starts_the_week_again(
    hass: HomeAssistant, z2m: SimpleZ2M, freezer: FrozenDateTimeFactory
) -> None:
    """Away since day 0, restarted on day 6: the week counts from when it went.

    0.7.4: on day 7 the low battery is still low (as the offline device),
    read from what the watch remembers.
    """
    zigbee_low(hass, z2m)
    evaluator = await evaluator_of(hass)
    later = NOW + timedelta(hours=1)
    evaluator.evaluate(later)
    freezer.move_to(later)
    away(hass, z2m)
    assert evaluator.evaluate(later + timedelta(minutes=5)).ok is False
    assert evaluator.memory.data["down_since"] == dict.fromkeys(
        evaluator.memory.data["down_since"], later.isoformat()
    )
    evaluator.stop()

    # A restart on day 6: every state written anew (the bridge's too), the
    # watch's memory as it was saved.
    day6 = later + timedelta(days=6)
    freezer.move_to(day6)
    for entity_id in (BRIDGE_ENTITY, *z2m.devices.values(), z2m.battery):
        hass.states.async_set(entity_id, "unknown")
        hass.states.async_set(entity_id, "unavailable")
    again = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    again.memory = evaluator.memory
    await again.async_start(MagicMock())
    stored = dict(again.memory.data["down_since"])
    # MQTT still starting: the bridge isn't back, its clock is kept.
    z2m.mqtt.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    again.evaluate(day6 + timedelta(minutes=1))
    assert again.memory.data["down_since"] == stored
    z2m.mqtt.mock_state(hass, ConfigEntryState.LOADED)
    result = again.evaluate(day6 + timedelta(hours=1))
    assert result.ok is False
    assert again.split.offline == ("Kitchen plug: offline",)
    assert again.split.low == ("Front door: 15 %",)
    # A week after the bridge went (not after the restart): the battery still
    # low, the device still offline (0.7.2 review, 0.7.4).
    result = again.evaluate(later + HELD_MAX + timedelta(minutes=1))
    assert (result.ok, result.reason) == (
        False,
        f"Kitchen plug: offline. Front door: 15 %. {NOTE}",
    )
    assert (again.split.low, again.split.offline) == (
        ("Front door: 15 %",),
        ("Kitchen plug: offline",),
    )
    again.stop()


async def test_a_bridge_without_its_state_sensor_holds_nothing(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, z2m: SimpleZ2M
) -> None:
    """Its connection state sensor disabled: the devices report as they are."""
    entity_registry.async_update_entity(
        BRIDGE_ENTITY, disabled_by=er.RegistryEntryDisabler.USER
    )
    hass.states.async_remove(BRIDGE_ENTITY)
    for entity_id in z2m.devices.values():
        hass.states.async_set(entity_id, "120")
    hass.states.async_set(z2m.battery, "15")
    evaluator = await evaluator_of(hass)
    later = NOW + timedelta(hours=1)
    result = evaluator.evaluate(later)
    assert result.reason == "Front door: 15 %"
    assert evaluator.split.not_checked == ()
    # Replaced: read live, never frozen at its last reading.
    hass.states.async_set(z2m.battery, "95")
    result = evaluator.evaluate(later + timedelta(minutes=1))
    assert result.ok is True
    assert evaluator.split.not_checked == ()
    evaluator.stop()


@pytest.mark.parametrize("removed", ["bridge", "zigbee2mqtt"])
async def test_the_hold_ends_with_the_bridge(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    z2m: SimpleZ2M,
    freezer: FrozenDateTimeFactory,
    removed: str,
) -> None:
    """The bridge (or Zigbee2MQTT) removed: nothing is held for it any more."""
    zigbee_low(hass, z2m)
    evaluator = await evaluator_of(hass)
    later = NOW + timedelta(hours=1)
    evaluator.evaluate(later)
    freezer.move_to(later)
    away(hass, z2m)
    evaluator.evaluate(later + timedelta(minutes=5))
    assert evaluator.split.not_checked == (NOTE,)
    if removed == "bridge":
        device_registry.async_remove_device(z2m.bridge.id)
    else:
        entity_registry.async_clear_config_entry(z2m.mqtt.entry_id)
        device_registry.async_clear_config_entry(z2m.mqtt.entry_id)
    await hass.async_block_till_done()
    result = evaluator.evaluate(later + timedelta(minutes=6))
    split = evaluator.split
    assert split.not_checked == ()
    assert not split.devices_held
    assert not split.batteries_held
    if removed == "bridge":
        # Judged as they are: the plug offline, the door at its last level.
        assert result.reason == "Kitchen plug: offline. Front door: 15 %"
    else:
        # Gone with Zigbee2MQTT: nothing of it is checked or held.
        assert (result.ok, split.devices, split.batteries) == (True, 0, 0)
        assert evaluator._held_offline == {}
    evaluator.stop()


async def test_a_hidden_device_keeps_its_offline_stamp(
    hass: HomeAssistant, z2m: SimpleZ2M, freezer: FrozenDateTimeFactory
) -> None:
    """Offline (not for long yet) when the bridge went: its clock is kept."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(z2m.devices["Front door"], "120")
    hass.states.async_set(z2m.battery, "80")
    later = NOW + timedelta(hours=1)
    freezer.move_to(later)
    plug = z2m.devices["Kitchen plug"]
    hass.states.async_set(plug, "120")
    evaluator = await evaluator_of(hass)
    evaluator.evaluate(later)
    freezer.move_to(later + timedelta(minutes=1))
    hass.states.async_set(plug, "unavailable")
    evaluator.evaluate(later + timedelta(minutes=2))
    plug_id = z2m.device_ids["Kitchen plug"]
    stamp = (later + timedelta(minutes=1)).isoformat()
    assert evaluator.memory.data["offline"] == {plug_id: stamp}
    freezer.move_to(later + timedelta(minutes=3))
    away(hass, z2m)
    evaluator.evaluate(later + timedelta(minutes=4))
    # Not held (it wasn't offline long enough), but its clock goes on.
    assert evaluator._held_offline == {}
    assert evaluator.memory.data["offline"] == {plug_id: stamp}
    assert evaluator.memory.data["held"] == []
    evaluator.stop()


@pytest.mark.parametrize("outcome", ["gone", "ok"])
async def test_a_put_after_the_entry_is_removed_leaves_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    caplog: pytest.LogCaptureFixture,
    outcome: str,
) -> None:
    """Removed while its PUT is on its way: no Repairs issue, no retry, no error."""
    entry = await setup_entry(hass, health_entry())
    home = entry.runtime_data.heartbeats.home
    entered, opened = asyncio.Event(), asyncio.Event()

    async def slow(*_: Any, **__: Any) -> None:
        entered.set()
        await opened.wait()
        if outcome == "gone":
            raise WatchForNotFoundError("gone", status=404)

    mock_client.put_home_checks.side_effect = slow
    pings = home_ping.await_count
    issues = set(ir.async_get(hass).issues)
    task = hass.async_create_background_task(
        home._async_put_checks(force=True), "test put"
    )
    await entered.wait()
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    opened.set()
    assert await task is False
    await hass.async_block_till_done(wait_background_tasks=True)
    assert home_ping.await_count == pings
    assert set(ir.async_get(hass).issues) == issues
    assert home._checks_retry_at is None
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    assert "Traceback" not in caplog.text


async def test_a_queued_put_waits_for_the_retry(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Queued behind a PUT that got a 429: it never goes before the retry."""
    entry = await setup_entry(hass, health_entry())
    home = entry.runtime_data.heartbeats.home
    put = mock_client.put_home_checks
    count = put.await_count
    entered, opened = asyncio.Event(), asyncio.Event()

    async def busy(*_: Any, **__: Any) -> None:
        entered.set()
        await opened.wait()
        raise WatchForRateLimitError("busy", retry_after=120)

    put.side_effect = busy
    hass.config.language = "de"
    first = hass.async_create_background_task(home.async_sync_checks(), "first")
    await entered.wait()
    second = hass.async_create_background_task(home.async_sync_checks(), "second")
    await asyncio.sleep(0)
    opened.set()
    await first
    await second
    assert put.await_count == count + 1
    assert home._checks_retry_at is not None
    assert home._checks_retry_at - time.monotonic() >= 119
    # Its time: the list goes (and stays stored).
    put.side_effect = None
    freezer.tick(121)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert put.await_count == count + 2
    assert entry.data[CONF_HOME]["checks_sig"]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_an_unload_during_the_urgency_read_sends_nothing(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Unloaded while /alerting is read: cancelled, nothing pushed afterwards."""
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())
    coordinator = entry.runtime_data.coordinator
    gate = Gate(HomeAlerting(checks={"device_health": "critical"}))
    mock_client.get_home_alerting.side_effect = gate.read
    await refresh(hass, entry, freezer, HOME_ALERTING_REFRESH)
    assert gate.entered.is_set()
    task = coordinator._alerting_task
    assert task is not None
    assert not task.done()
    seen: list[None] = []

    @callback
    def pushed() -> None:
        seen.append(None)

    unsub = async_dispatcher_connect(hass, SIGNAL_STATUS_UPDATED, pushed)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    seen.clear()
    gate.opened.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert task.cancelled()
    assert seen == []
    assert coordinator.home_alerting != gate.answer
    unsub()
