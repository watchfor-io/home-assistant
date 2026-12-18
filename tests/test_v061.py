"""0.6.1: restart windows after an upgrade, the start grace, 429s, resume."""

from __future__ import annotations

from datetime import timedelta
import json
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.api import (
    MaintenanceWindow,
    WatchForError,
    WatchForNotFoundError,
    WatchForRateLimitError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    CONF_OUTSIDE_MONITORS,
    CONF_PRESETS,
    CONF_WATCHES,
    DOMAIN,
)
from custom_components.watchfor.heartbeats import RESTART_WINDOW_SUFFIX, monitor_name
from custom_components.watchfor.watches import DeviceHealthEvaluator

from .conftest import (
    HOME_MONITOR,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import (  # noqa: F401
    home_entry_data,
    home_ping,
    last_report,
    make_home,
    passes,
    sent,
    settle,
    unregistered_data,
    unregistered_setup,
)


def window(
    hass: HomeAssistant, monitor_ids: list[str], wid: str = "mw1"
) -> MaintenanceWindow:
    return MaintenanceWindow.from_api(
        {
            "id": wid,
            "name": monitor_name(hass, RESTART_WINDOW_SUFFIX),
            "monitor_ids": monitor_ids,
            "starts_at": "2026-12-14T18:36:39Z",
            "duration_minutes": 15,
            "state": "active",
        }
    )


# --------------------------------------------- restart windows (P1 #4)


async def test_a_home_removes_its_own_restart_window(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The home's and its outside checks' window goes (after the delay); others stay.

    One mode: the old per-watch monitors are no longer this install's (WatchFor
    removes them), so a window that also covers one is left to end by itself.
    """
    mock_client.list_maintenance_windows.side_effect = None
    mock_client.list_maintenance_windows.return_value = [
        window(hass, [HOME_MONITOR, "out_http"]),
        window(hass, ["hb_backups", HOME_MONITOR], "mw-old"),
        window(hass, [], "mw-empty"),
        # Also someone's router: theirs too, it stays.
        window(hass, [HOME_MONITOR, "router"], "mw-mixed"),
    ]
    data = home_entry_data()
    data[CONF_OUTSIDE_MONITORS] = ["out_http"]
    await setup_entry(
        hass,
        make_config_entry(
            data=data,
            options=entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []}),
        ),
    )
    await settle(hass, freezer, 95)
    mock_client.delete_maintenance_window.assert_awaited_once_with("mw1")


async def test_without_a_home_only_the_outside_checks(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """No home (Homes off): the restart window covers the outside checks only."""
    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    mock_client.list_maintenance_windows.side_effect = None
    mock_client.list_maintenance_windows.return_value = [
        window(hass, ["out_http", "someone-else"]),
        window(hass, ["out_http"], "mw-ours"),
    ]
    data = unregistered_data()
    data[CONF_OUTSIDE_MONITORS] = ["out_http"]
    entry = await setup_entry(hass, make_config_entry(data=data))
    await settle(hass, freezer, 95)
    mock_client.delete_maintenance_window.assert_awaited_once_with("mw-ours")
    manager = entry.runtime_data.heartbeats
    assert manager._own_monitors() == ["out_http"]
    await manager._on_stop(None)
    kwargs = mock_client.create_maintenance_window.await_args.kwargs
    assert kwargs["monitor_ids"] == ["out_http"]


async def test_nothing_of_ours_no_restart_window(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """No home and no outside check: nothing to open, nothing to clean up."""
    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    entry = await unregistered_setup(hass)
    await settle(hass, freezer, 95)
    # (The coordinator reads windows for the card; the cleanup reads none.)
    assert not [
        c
        for c in mock_client.list_maintenance_windows.await_args_list
        if "state" in c.kwargs
    ]
    await entry.runtime_data.heartbeats._on_stop(None)
    mock_client.create_maintenance_window.assert_not_awaited()


# ------------------------------------------------------- start grace (P2)


async def test_batteries_of_a_loading_integration_are_unknown(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """At start the battery's integration still loads: unknown, never OK."""
    owner = MockConfigEntry(domain="fake_zigbee")
    owner.add_to_hass(hass)
    owner.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("fake_zigbee", "motion")},
        name="Motion",
    )
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "fake_zigbee",
            "motion_battery",
            device_id=device.id,
            config_entry=owner,
            original_device_class="battery",
        )
        .entity_id
    )
    hass.states.async_set(battery, "15")
    hass.set_state(CoreState.starting)
    options = entry_options(
        **{CONF_PRESETS: {"alive": True, "device_health": True}, CONF_WATCHES: []}
    )
    await setup_entry(hass, make_config_entry(data=home_entry_data(), options=options))
    hass.set_state(CoreState.running)
    hass.bus.async_fire("homeassistant_started")
    await settle(hass, freezer, 5)
    doc = last_report(home_ping)
    status = {c["key"]: c["status"] for c in doc["checks"]}
    assert status["batteries_low"] == "unknown"
    assert status["batteries_critical"] == "unknown"
    assert status["devices_offline"] == "unknown"
    # Loaded: the low battery is a problem again (never a false OK between).
    owner.mock_state(hass, ConfigEntryState.LOADED)
    await settle(hass, freezer, 60)
    await passes(hass, freezer, 6)
    status = {c["key"]: c["status"] for c in last_report(home_ping)["checks"]}
    assert status["batteries_low"] == "problem"
    assert status["devices_offline"] == "ok"
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_loaded_unknown_or_late_integration_is_no_start(
    hass: HomeAssistant,
) -> None:
    """Loaded, unknown, not booting, or long after the start: no grace."""
    now = dt_util.utcnow()
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    evaluator._booted_at = None
    owner = MockConfigEntry(domain="fake_zigbee")
    owner.add_to_hass(hass)
    owner.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    assert evaluator._starting(owner.entry_id, now) is False  # running already
    evaluator._booted_at = now
    assert evaluator._starting(None, now) is False
    assert evaluator._starting("nope", now) is False
    assert evaluator._starting(owner.entry_id, now) is True
    assert evaluator._starting(owner.entry_id, now + timedelta(hours=1)) is False
    owner.mock_state(hass, ConfigEntryState.LOADED)
    assert evaluator._starting(owner.entry_id, now) is False
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


# ------------------------------------------- battery crossings, at once (P2)


async def test_a_battery_crossing_a_level_is_news_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """25 % → 4 %: a report within seconds, not at the next tick."""
    owner = MockConfigEntry(domain="fake_zigbee")
    owner.add_to_hass(hass)
    owner.mock_state(hass, ConfigEntryState.LOADED)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("fake_zigbee", "remote")},
        name="Remote",
    )
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "fake_zigbee",
            "remote_battery",
            device_id=device.id,
            config_entry=owner,
            original_device_class="battery",
        )
        .entity_id
    )
    hass.states.async_set(battery, "25")
    options = entry_options(
        **{CONF_PRESETS: {"alive": True, "device_health": True}, CONF_WATCHES: []}
    )
    await setup_entry(hass, make_config_entry(data=home_entry_data(), options=options))
    await settle(hass, freezer, 5)
    await settle(hass, freezer, 6)
    before = len(sent(home_ping))
    hass.states.async_set(battery, "24")  # still OK: no news
    await passes(hass, freezer, 5)
    assert len(sent(home_ping)) == before
    hass.states.async_set(battery, "4")
    await passes(hass, freezer, 5)
    assert len(sent(home_ping)) == before + 1
    critical = next(
        c for c in last_report(home_ping)["checks"] if c["key"] == "batteries_critical"
    )
    assert critical["status"] == "problem"
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


def test_battery_grades(hass: HomeAssistant) -> None:
    """Levels as the report has them; no level for odd states."""
    from homeassistant.core import State  # noqa: PLC0415

    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    evaluator._batteries = {"sensor.b": ("dev", None), "binary_sensor.b": ("dev", None)}
    evaluator.safety_devices = {"dev"}
    grade = evaluator._battery_grade
    assert grade("sensor.b", None) is None
    assert grade("sensor.b", State("sensor.b", "unknown")) is None
    assert grade("sensor.b", State("sensor.b", "high")) is None
    assert grade("sensor.b", State("sensor.b", "9")) == "critical"
    assert grade("sensor.b", State("sensor.b", "15")) == "low"
    assert grade("binary_sensor.b", State("binary_sensor.b", "on")) == "critical"
    assert grade("binary_sensor.b", State("binary_sensor.b", "off")) == "ok"
    evaluator.stop()


async def test_battery_tracking_restarts_with_the_list(hass: HomeAssistant) -> None:
    """A rebuilt list re-subscribes; a stopped evaluator stops listening."""
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    on_change = MagicMock()
    await evaluator.async_start(on_change)
    evaluator._batteries = {"sensor.b": ("dev", None)}
    evaluator._track_batteries()
    first = evaluator._battery_unsub
    evaluator._track_batteries()
    assert evaluator._battery_unsub is not first
    hass.states.async_set("sensor.b", "50")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.b", "10")
    await hass.async_block_till_done()
    assert on_change.call_count == 2  # unknown → ok, ok → low
    evaluator.stop()
    assert evaluator._battery_unsub is None
    hass.states.async_set("sensor.b", "90")
    await hass.async_block_till_done()
    assert on_change.call_count == 2


# ------------------------------------------------------------- 429 (P2)


async def test_a_429_on_post_homes_waits_never_legacy_for_hours(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Busy: asked again when WatchFor says, never "no homes" for 6 hours."""
    mock_client.create_home.side_effect = WatchForRateLimitError(
        "slow down", retry_after=30
    )
    entry = await unregistered_setup(hass)
    await settle(hass, freezer, 1)
    home = entry.runtime_data.heartbeats.home
    assert home._register_after is not None
    assert (home._register_after - dt_util.utcnow()).total_seconds() <= 31
    assert not home.unavailable
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    await settle(hass, freezer, 60)
    assert home.active


async def test_a_429_on_put_checks_waits_as_told(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """PUT /checks busy: again after Retry-After (longer than the backoff)."""
    mock_client.put_home_checks.side_effect = [
        WatchForRateLimitError("slow down", retry_after=150),
        None,
    ]
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(),
            options=entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []}),
        ),
    )
    await settle(hass, freezer, 3)
    assert mock_client.put_home_checks.await_count == 1
    for _ in range(2):
        await settle(hass, freezer, 60)
    assert mock_client.put_home_checks.await_count == 1
    await settle(hass, freezer, 60)
    assert mock_client.put_home_checks.await_count == 2
    assert entry.data[CONF_HOME]["checks_sig"]


async def test_a_paused_home_at_start_is_in_repairs(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Set up over a home that stayed paused: Repairs says so at once."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(state="paused"),
            options=entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []}),
        ),
    )
    await settle(hass, freezer, 1)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"home_paused_{entry.entry_id}")


# ------------------------------------------- private: a generic home name


def test_private_registration_names_no_place(hass: HomeAssistant) -> None:
    """POST /homes: "Home" in private mode, the location's name otherwise."""
    from custom_components.watchfor.const import CONF_PRIVATE_MODE  # noqa: PLC0415
    from custom_components.watchfor.home import registration_body  # noqa: PLC0415

    hass.config.location_name = "12 Oak Street"
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    assert registration_body(hass, "a" * 64, options)["name"] == "12 Oak Street"
    private = {**options, CONF_PRIVATE_MODE: True}
    body = registration_body(hass, "a" * 64, private)
    assert body["name"] == "Home"
    assert "Oak" not in json.dumps(body)


async def test_turning_private_on_renames_the_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The stored name follows the mode (titles carry it); a refusal is fine."""
    from custom_components.watchfor.const import CONF_PRIVATE_MODE  # noqa: PLC0415

    hass.config.location_name = "12 Oak Street"
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options={**options, CONF_PRIVATE_MODE: True}
        ),
    )
    await settle(hass, freezer, 3)
    mock_client.rename_home.assert_awaited_once()
    assert mock_client.rename_home.await_args.args[1] == "Home"
    assert mock_client.create_home.await_args.args[0]["name"] == "Home"
    doc = last_report(home_ping)
    assert "Oak" not in json.dumps(doc)
    # Off again, the rename refused: no harm, the mode still changes.
    mock_client.rename_home.side_effect = WatchForError("no", status=404)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRIVATE_MODE: False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass, freezer, 3)
    assert mock_client.rename_home.await_args.args[1] == "12 Oak Street"
    assert entry.data[CONF_HOME]["private_sent"] is False


async def test_a_private_restart_window_names_no_place(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Private: "Home · Home Assistant restart"; both names cleaned up."""
    from custom_components.watchfor.const import CONF_PRIVATE_MODE  # noqa: PLC0415

    hass.config.location_name = "12 Oak Street"
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(private_sent=True),
            options={**options, CONF_PRIVATE_MODE: True},
        ),
    )
    await settle(hass, freezer, 3)
    manager = entry.runtime_data.heartbeats
    assert manager._restart_window_name() == "Home · Home Assistant restart"
    old = window(hass, [HOME_MONITOR])
    assert old.name == "12 Oak Street · Home Assistant restart"
    mock_client.list_maintenance_windows.side_effect = None
    mock_client.list_maintenance_windows.return_value = [old]
    await manager._cleanup_restart_windows()
    mock_client.delete_maintenance_window.assert_awaited_once_with("mw1")
