"""0.6.1 review of #28: shutdown, stuck integrations, renames, maintenance."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.api import (
    MaintenanceWindow,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    CONF_NAMES_PRIVATE,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_REMOVED_MONITORS,
    CONF_WATCHES,
)
from custom_components.watchfor.home import MODE_LEGACY

from .conftest import (
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import (  # noqa: F401
    home_entry_data,
    home_ping,
    last_report,
    legacy_setup,
    make_home,
    settle,
)


def _win(name: str, ids: list[str], wid: str) -> MaintenanceWindow:
    return MaintenanceWindow.from_api(
        {
            "id": wid,
            "name": name,
            "monitor_ids": ids,
            "duration_minutes": 15,
            "state": "active",
        }
    )


async def test_a_late_claim_answer_keeps_the_shutdown_window(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """POST in flight, HA stops (window opened), "linked" arrives: it stays."""
    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    entry = await legacy_setup(hass)
    await settle(hass, freezer, 1)
    gate = asyncio.Event()

    async def slow_create(*args: Any, **kwargs: Any) -> Any:
        await gate.wait()
        return make_home(claim="linked")

    mock_client.create_home.side_effect = slow_create
    created: list[str] = []

    async def create_window(name: str, **kwargs: Any) -> MaintenanceWindow:
        created.append(name)
        return _win(name, kwargs.get("monitor_ids") or [], "w-restart-now")

    mock_client.create_maintenance_window.side_effect = create_window
    mock_client.list_maintenance_windows.side_effect = lambda **kw: [
        _win(n, ["hb_alive", "hb_backups"], "w-restart-now") for n in created
    ]
    home = entry.runtime_data.heartbeats.home
    task = hass.async_create_task(home.async_register(force=True))
    for _ in range(20):
        await asyncio.sleep(0)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    for _ in range(50):
        await asyncio.sleep(0)
    assert created
    gate.set()
    await task
    for _ in range(50):
        await asyncio.sleep(0)
    mock_client.delete_maintenance_window.assert_not_awaited()
    # No switch while stopping: the next start goes to home mode.
    assert entry.data[CONF_HOME]["mode"] == MODE_LEGACY


async def test_no_switch_if_stopping_during_the_cleanup(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """HA stops while the old window is being removed: no reload into home mode."""
    entry = await legacy_setup(hass)
    await settle(hass, freezer, 1)
    manager = entry.runtime_data.heartbeats

    async def list_and_stop(**kw: Any) -> list[MaintenanceWindow]:
        manager._stopping = True
        return [_win(manager._restart_window_name(), ["hb_alive"], "w1")]

    mock_client.list_maintenance_windows.side_effect = list_and_stop
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(claim="linked")
    await manager.home.async_register(force=True)
    mock_client.delete_maintenance_window.assert_not_awaited()
    assert entry.data[CONF_HOME]["mode"] == MODE_LEGACY
    manager._stopping = False


async def test_an_integration_stuck_after_the_grace(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Stuck in SETUP_RETRY, a 15 % battery, 90 min: never "fine"."""
    owner = MockConfigEntry(domain="fake_zigbee")
    owner.add_to_hass(hass)
    owner.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("fake_zigbee", "m")},
        name="Motion",
    )
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "fake_zigbee",
            "m_battery",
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
    first = {c["key"]: c["status"] for c in last_report(home_ping)["checks"]}
    assert first["batteries_low"] == "unknown"
    assert first["devices_offline"] == "unknown"
    seen: dict[int, tuple[str, str]] = {}
    for minute in range(1, 91):
        await settle(hass, freezer, 60)
        if minute in (10, 16, 30, 45, 90):
            status = {c["key"]: c for c in last_report(home_ping)["checks"]}
            seen[minute] = (
                status["batteries_low"]["status"],
                status["devices_offline"]["status"],
            )
    # Held while starting, then a problem; the 15 % battery never "fine".
    assert seen[10] == ("unknown", "unknown")
    for minute in (16, 30, 45, 90):
        assert seen[minute] == ("unknown", "problem"), minute
    offline = status["devices_offline"]
    assert "fake_zigbee isn't running (1 device can't report)" in offline["summary"]
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_stuck_integration_keeps_a_remembered_level(
    hass: HomeAssistant,
) -> None:
    """A battery read before its integration broke: its last level counts."""
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        DeviceHealthEvaluator,
    )

    owner = MockConfigEntry(domain="fake_zigbee")
    owner.add_to_hass(hass)
    owner.mock_state(hass, ConfigEntryState.SETUP_ERROR)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("fake_zigbee", "r")}, name="R"
    )
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "fake_zigbee",
            "r_battery",
            device_id=device.id,
            config_entry=owner,
            original_device_class="battery",
        )
        .entity_id
    )
    hass.states.async_set(battery, "15")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    await evaluator.async_start(AsyncMock())
    now = dt_util.utcnow()
    evaluator.memory.data["batteries"] = {battery: [12, now.isoformat()]}
    evaluator.evaluate(now)
    assert evaluator.split.low
    assert evaluator.split.batteries_hold is False
    # Too old to stand in: unknown.
    evaluator.memory.data["batteries"] = {
        battery: [12, (now - timedelta(days=30)).isoformat()]
    }
    evaluator.evaluate(now)
    assert evaluator.split.batteries_hold is True
    assert evaluator._failing(None) is False
    evaluator.stop()
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_private_renames_removed_and_retired_monitors(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A home: its retired history holders and kept removed monitors too."""
    hass.config.location_name = "12 Oak Street"
    data = home_entry_data()
    data[CONF_REMOVED_MONITORS] = {
        "hb_removed": {
            "standard": "12 Oak Street · Mum's freezer",
            "standard_description": "Created … Mum's freezer",
            "private": "Home · Watch 2",
            "private_description": "Created by Home Assistant (WatchFor integration).",
        },
        "hb_odd": "not a mapping",
        "hb_empty": {"standard": "x"},
        # In use again (the preset turned back on): named as a live monitor.
        "hb_backups": {"private": "stale", "standard": "stale"},
    }
    options = entry_options(**{CONF_PRIVATE_MODE: True})
    entry = await setup_entry(hass, make_config_entry(data=data, options=options))
    await settle(hass, freezer, 5)
    renamed = {
        c.args[0]: c.args[1]["name"] for c in mock_client.update_monitor.await_args_list
    }
    assert renamed["hb_removed"] == "Home · Watch 2"
    assert renamed["hb_backups"] == "Home · Backups"
    assert "hb_empty" not in renamed
    # The home's own monitor is named through WatchFor's home, not here.
    assert "hb_alive" not in renamed
    assert entry.data[CONF_NAMES_PRIVATE] is True


async def test_no_rename_bookkeeping_while_stopping(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Stopping mid-way: the mode isn't marked done (the next start redoes it)."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(), options=entry_options(**{CONF_PRIVATE_MODE: True})
        ),
    )
    await settle(hass, freezer, 5)
    manager = entry.runtime_data.heartbeats
    data = {k: v for k, v in entry.data.items() if k != CONF_NAMES_PRIVATE}
    hass.config_entries.async_update_entry(entry, data=data)
    manager._stopping = True
    await manager._async_sync_private_names()
    assert CONF_NAMES_PRIVATE not in entry.data
    await manager._cleanup_restart_windows()
    manager._stopping = False
