"""0.6.1 review of #28: shutdown, stuck integrations, renames, maintenance."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.components.repairs import (
    process_repair_fix_flow,
    start_repair_fix_flow,
)
from pytest_homeassistant.typing import ClientSessionGenerator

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
    CONF_UNAVAILABLE_MINUTES,
    CONF_WATCHES,
    DOMAIN,
)
from custom_components.watchfor.home import MODE_LEGACY
from custom_components.watchfor.watches import memory_key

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


def _battery_device(
    hass: HomeAssistant, owner: MockConfigEntry, name: str, level: str
) -> str:
    """A device of ``owner`` with a battery sensor at ``level``."""
    domain = owner.domain
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={(domain, name)}, name=name
    )
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            domain,
            f"{name}_battery",
            device_id=device.id,
            config_entry=owner,
            original_device_class="battery",
        )
        .entity_id
    )
    hass.states.async_set(battery, level)
    return battery


def _owner(
    hass: HomeAssistant, domain: str, state: ConfigEntryState
) -> MockConfigEntry:
    owner = MockConfigEntry(domain=domain)
    owner.add_to_hass(hass)
    owner.mock_state(hass, state)
    return owner


def _checks(ping: AsyncMock) -> dict[str, dict[str, Any]]:
    return {c["key"]: c for c in last_report(ping)["checks"]}


DEVICE_OPTIONS = {
    CONF_PRESETS: {"alive": True, "device_health": True},
    CONF_WATCHES: [],
}


async def test_the_owners_migrated_zha_leftover_stays_ignored(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """ZHA left retrying after a move to Zigbee2MQTT, whose devices are fine.

    Never seen running: a leftover, ignored for days (system health tells
    about the failing integration); the Zigbee2MQTT remote's 15 % counts.
    """
    zha = _owner(hass, "zha", ConfigEntryState.SETUP_RETRY)
    z2m = _owner(hass, "mqtt", ConfigEntryState.LOADED)
    old = _battery_device(hass, zha, "old_remote", "unavailable")
    hass.states.async_set(old, "unavailable", {"restored": True})
    _battery_device(hass, z2m, "remote", "15")
    await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options=entry_options(**DEVICE_OPTIONS)
        ),
    )
    for hour in range(72):
        await settle(hass, freezer, 3600)
        if hour in (0, 1, 71):
            checks = _checks(home_ping)
            assert checks["devices_offline"]["status"] == "ok", hour
            assert checks["batteries_low"]["status"] == "problem", hour
    zha.mock_state(hass, ConfigEntryState.NOT_LOADED)
    z2m.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_short_retry_raises_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Running for hours; a cloud integration retries for 2 min, then loads."""
    owner = _owner(hass, "fake_cloud", ConfigEntryState.LOADED)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("fake_cloud", "plug")}
    )
    plug = (
        er.async_get(hass)
        .async_get_or_create(
            "switch", "fake_cloud", "plug", device_id=device.id, config_entry=owner
        )
        .entity_id
    )
    hass.states.async_set(plug, "on")
    await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options=entry_options(**DEVICE_OPTIONS)
        ),
    )
    for _ in range(30):
        await settle(hass, freezer, 60)
    owner.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(plug, "unavailable", {"restored": True})
    seen = []
    for _ in range(2):
        await settle(hass, freezer, 60)
        seen.append(_checks(home_ping)["devices_offline"]["status"])
    owner.mock_state(hass, ConfigEntryState.LOADED)
    hass.states.async_set(plug, "on")
    for _ in range(3):
        await settle(hass, freezer, 60)
        seen.append(_checks(home_ping)["devices_offline"]["status"])
    assert seen == ["ok"] * 5
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.mark.parametrize(("loaded_ago", "stuck"), [(1, True), (8, False)])
async def test_loaded_lately_and_stuck_after_a_restart(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
    loaded_ago: int,
    stuck: bool,
) -> None:
    """Ran yesterday, retrying since the restart: a problem after 15 min.

    Last seen running 8 days ago: a leftover, ignored. A 15 % battery is
    never "fine" while its integration is lost.
    """
    owner = _owner(hass, "fake_zigbee", ConfigEntryState.SETUP_RETRY)
    _battery_device(hass, owner, "motion", "15")
    entry = make_config_entry(
        data=home_entry_data(), options=entry_options(**DEVICE_OPTIONS)
    )
    key = memory_key(entry.entry_id, "device_health")
    ran = (dt_util.utcnow() - timedelta(days=loaded_ago)).isoformat()
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {"loaded": {owner.entry_id: ran}},
    }
    hass.set_state(CoreState.starting)
    await setup_entry(hass, entry)
    hass.set_state(CoreState.running)
    hass.bus.async_fire("homeassistant_started")
    await settle(hass, freezer, 5)
    seen: dict[int, tuple[str, str]] = {}
    for minute in range(1, 91):
        await settle(hass, freezer, 60)
        if minute in (10, 16, 30, 90):
            checks = _checks(home_ping)
            seen[minute] = (
                checks["batteries_low"]["status"],
                checks["devices_offline"]["status"],
            )
    # Held while starting either way.
    assert seen[10] == ("unknown", "unknown")
    after = ("unknown", "problem") if stuck else ("ok", "ok")
    for minute in (16, 30, 90):
        assert seen[minute] == after, minute
    if stuck:
        summary = _checks(home_ping)["devices_offline"]["summary"]
        assert "fake_zigbee isn't running (1 device can't report)" in summary
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_lost_integration_keeps_a_remembered_level(
    hass: HomeAssistant,
) -> None:
    """A battery read before its integration broke: its last level counts."""
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        DeviceHealthEvaluator,
    )

    owner = _owner(hass, "fake_zigbee", ConfigEntryState.SETUP_ERROR)
    battery = _battery_device(hass, owner, "r", "15")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    await evaluator.async_start(AsyncMock())
    now = dt_util.utcnow()
    evaluator.memory.data["loaded"] = {owner.entry_id: now.isoformat()}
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
    # Its last run a week ago and more: a leftover. The stamp is kept (0.6.5:
    # "still offline after 8 days"), no longer a recent run...
    later = now + timedelta(days=8)
    evaluator.evaluate(later)
    assert evaluator.split.batteries_hold is False
    assert evaluator.memory.data["loaded"] == {owner.entry_id: now.isoformat()}
    assert evaluator._lost(owner.entry_id, later) is False
    # ...and forgotten after 90 days.
    evaluator.evaluate(now + timedelta(days=91))
    assert evaluator.memory.data["loaded"] == {}
    # A failing clock of an integration no longer watched is dropped.
    evaluator._failing_since["gone_entry"] = later
    evaluator.evaluate(later)
    assert "gone_entry" not in evaluator._failing_since
    assert evaluator._lost(None, later) is False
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


@pytest.mark.parametrize("status", [409, 400])
async def test_a_retired_holder_that_refuses_counts_as_done(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    status: int,
) -> None:
    """WatchFor won't rename a retired history holder: nothing more to do.

    A removed watch's monitor deleted in WatchFor since is forgotten.
    """
    from custom_components.watchfor.api import (  # noqa: PLC0415
        WatchForConflictError,
        WatchForValidationError,
    )

    error = WatchForConflictError if status == 409 else WatchForValidationError

    async def update(monitor_id: str, body: dict[str, Any]) -> None:
        if monitor_id == "hb_backups":
            raise error("retired", status=status)
        if monitor_id == "hb_deleted":
            raise WatchForNotFoundError("gone", status=404)

    mock_client.update_monitor.side_effect = update
    data = home_entry_data()
    data[CONF_REMOVED_MONITORS] = {
        "hb_deleted": {"private": "Home · Watch 4", "standard": "x · y"},
        "hb_kept": {"private": "Home · Watch 5", "standard": "x · z"},
    }
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=data, options=entry_options(**{CONF_PRIVATE_MODE: True})
        ),
    )
    await settle(hass, freezer, 5)
    assert entry.data[CONF_NAMES_PRIVATE] is True
    assert set(entry.data[CONF_REMOVED_MONITORS]) == {"hb_kept"}


async def test_a_live_monitor_that_refuses_is_tried_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without a home a 409 on a live monitor is no success: tried again."""
    from custom_components.watchfor.api import WatchForConflictError  # noqa: PLC0415

    mock_client.update_monitor.side_effect = WatchForConflictError("no", status=409)
    data = entry_data()
    data[CONF_REMOVED_MONITORS] = {"hb_kept": {"private": "Home · Watch 5"}}
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=data, options=entry_options(**{CONF_PRIVATE_MODE: True})
        ),
    )
    await settle(hass, freezer, 5)
    assert CONF_NAMES_PRIVATE not in entry.data
    assert set(entry.data[CONF_REMOVED_MONITORS]) == {"hb_kept"}


@pytest.mark.parametrize("private", [False, True])
async def test_a_stuck_integration_says_what_to_do(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
    hass_client: ClientSessionGenerator,
    issue_registry: ir.IssueRegistry,
    private: bool,
) -> None:
    """The reason line, the integration's page and a Repairs issue with a fix.

    The issue goes by itself when the integration runs again; "Stop watching"
    leaves it out of device health (undone under Configure).
    """
    assert await async_setup_component(hass, "repairs", {})
    owner = _owner(hass, "fake_zigbee", ConfigEntryState.SETUP_RETRY)
    _battery_device(hass, owner, "motion", "15")
    # "Gone after" 5 min (the option drives it; the test client's login
    # lasts 30 min of frozen time).
    options = entry_options(**DEVICE_OPTIONS, **{CONF_UNAVAILABLE_MINUTES: 5})
    if private:
        options = {**options, CONF_PRIVATE_MODE: True}
    entry = make_config_entry(
        data=home_entry_data(private_sent=private), options=options
    )
    key = memory_key(entry.entry_id, "device_health")
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "loaded": {
                owner.entry_id: (dt_util.utcnow() - timedelta(days=1)).isoformat()
            }
        },
    }
    await setup_entry(hass, entry)
    issue = f"integration_down_{entry.entry_id}_fake_zigbee"
    await settle(hass, freezer, 5)
    assert issue_registry.async_get_issue(DOMAIN, issue) is None
    for _ in range(6):
        await settle(hass, freezer, 60)
    raised = issue_registry.async_get_issue(DOMAIN, issue)
    assert raised is not None
    assert raised.is_fixable
    assert raised.translation_key == "integration_down"
    placeholders = raised.translation_placeholders or {}
    assert placeholders["name"] == "fake_zigbee"
    assert placeholders["devices"] == "1 device"
    # One device: "its device", not "its 1 device".
    assert placeholders["counted"] == "WatchFor counts its device as offline"
    assert placeholders["moved"] == "If you moved this device to another integration"
    assert placeholders["since"].startswith("since ")
    offline = _checks(home_ping)["devices_offline"]
    assert offline["status"] == "problem"
    if private:
        # No place, no names: the page without the integration.
        assert (
            offline["fix_url"] == "https://my.home-assistant.io/redirect/integration/"
        )
        assert "summary" not in offline
    else:
        assert offline["fix_url"] == (
            "https://my.home-assistant.io/redirect/integration/?domain=fake_zigbee"
        )
        assert offline["summary"] == (
            "fake_zigbee isn't running (1 device can't report). Moved them to "
            "another integration? Disable or delete fake_zigbee in Settings › "
            "Devices & services"
        )

    # Running again: the issue goes by itself (and the check is fine).
    owner.mock_state(hass, ConfigEntryState.LOADED)
    await settle(hass, freezer, 60)
    assert issue_registry.async_get_issue(DOMAIN, issue) is None
    await settle(hass, freezer, 60)
    assert _checks(home_ping)["devices_offline"]["status"] == "ok"
    assert "fix_url" not in _checks(home_ping)["devices_offline"]

    # Failing again for the "gone after" time: raised again; stop watching.
    owner.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    for _ in range(6):
        await settle(hass, freezer, 60)
    assert issue_registry.async_get_issue(DOMAIN, issue) is not None
    client = await hass_client()
    flow = await start_repair_fix_flow(client, DOMAIN, issue)
    assert flow["type"] == "menu"
    assert flow["menu_options"] == ["stop_watching"]
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await process_repair_fix_flow(
            client, flow["flow_id"], {"next_step_id": "stop_watching"}
        )
    assert result["type"] == "create_entry"
    reload.assert_called_once_with(entry.entry_id)
    assert "fake_zigbee" in entry.options["device_integrations_excluded"]
    assert "fake_zigbee" in entry.options["battery_integrations_excluded"]
    assert issue_registry.async_get_issue(DOMAIN, issue) is None
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_the_legacy_report_links_the_failing_integration(
    hass: HomeAssistant,
) -> None:
    """A monitor per watch: device health's report links the integration too."""
    from custom_components.watchfor.heartbeats import _stuck_url  # noqa: PLC0415
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        DeviceHealthEvaluator,
        StuckIntegration,
    )

    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    assert _stuck_url(evaluator) is None
    assert _stuck_url(None) is None
    now = dt_util.utcnow()
    evaluator.stuck = {
        "zha": StuckIntegration("zha", "Zigbee Home Automation", 12, now),
        "deconz": StuckIntegration("deconz", "deCONZ", 1, now),
    }
    assert _stuck_url(evaluator) == (
        "https://my.home-assistant.io/redirect/integration/?domain=deconz"
    )


async def test_a_stamp_from_the_future_proves_nothing(hass: HomeAssistant) -> None:
    """A "last seen running" more than a day ahead is dropped (clock set wrong)."""
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        DeviceHealthEvaluator,
    )

    failing = _owner(hass, "fake_zigbee", ConfigEntryState.SETUP_ERROR)
    running = _owner(hass, "fake_cloud", ConfigEntryState.LOADED)
    _battery_device(hass, failing, "r", "15")
    _battery_device(hass, running, "s", "80")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    await evaluator.async_start(AsyncMock())
    now = dt_util.utcnow()
    ahead = (now + timedelta(days=2)).isoformat()
    evaluator.memory.data["loaded"] = {failing.entry_id: ahead, running.entry_id: ahead}
    evaluator.evaluate(now)
    # The failing one: no proof of a recent run, a leftover (ignored).
    assert failing.entry_id not in evaluator.memory.data["loaded"]
    assert evaluator.split.batteries_hold is False
    # The running one: stamped again with the real time.
    assert evaluator.memory.data["loaded"][running.entry_id] == now.isoformat()
    # A little ahead (within a day) still counts.
    soon = (now + timedelta(hours=2)).isoformat()
    evaluator.memory.data["loaded"][failing.entry_id] = soon
    evaluator.evaluate(now)
    assert evaluator._lost(failing.entry_id, now) is True
    evaluator.stop()
    failing.mock_state(hass, ConfigEntryState.NOT_LOADED)
    running.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_one_stuck_shelly_is_named_and_left_out_alone(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
) -> None:
    """One entry per device (Shelly): one plug's entry fails, not the integration.

    The line and the issue name that entry; "Stop watching" leaves out only
    its device (Ignore these devices), the other plugs stay watched.
    """
    from custom_components.watchfor.repairs import (  # noqa: PLC0415
        EntryDownFlow,
        async_create_fix_flow,
    )

    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    plugs: dict[str, tuple[MockConfigEntry, str, str]] = {}
    for name in ("kitchen", "garage", "office"):
        owner = MockConfigEntry(domain="shelly", title=f"Shelly {name}")
        owner.add_to_hass(hass)
        owner.mock_state(hass, ConfigEntryState.LOADED)
        device = devices.async_get_or_create(
            config_entry_id=owner.entry_id,
            identifiers={("shelly", name)},
            name=f"{name} plug",
        )
        switch = entities.async_get_or_create(
            "switch", "shelly", name, device_id=device.id, config_entry=owner
        ).entity_id
        hass.states.async_set(switch, "on")
        plugs[name] = (owner, switch, device.id)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options=entry_options(**DEVICE_OPTIONS)
        ),
    )
    await settle(hass, freezer, 120)
    garage, switch, garage_device = plugs["garage"]
    garage.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(switch, "unavailable", {"restored": True})
    for _ in range(17):
        await settle(hass, freezer, 60)
    issue_id = f"integration_down_{entry.entry_id}_shelly_{garage.entry_id}"
    issues = [
        i
        for (d, i) in issue_registry.issues
        if d == DOMAIN and i.startswith("integration_down")
    ]
    assert issues == [issue_id]
    issue = issue_registry.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_key == "entry_down"
    placeholders = issue.translation_placeholders or {}
    assert placeholders["name"] == "shelly · garage plug"
    assert placeholders["integration"] == "shelly"
    assert placeholders["devices"] == "1 device"
    assert placeholders["counted"] == "WatchFor counts its device as offline"
    offline = _checks(home_ping)["devices_offline"]
    assert offline["status"] == "problem"
    assert offline["summary"].startswith("shelly · garage plug hasn't started since ")
    assert offline["summary"].endswith(
        "(1 device can't report). Removed it? Delete this entry in Settings › "
        "Devices & services"
    )
    assert offline["fix_url"].endswith("?domain=shelly")

    flow = await async_create_fix_flow(hass, issue_id, issue.data)
    assert isinstance(flow, EntryDownFlow)
    flow.hass = hass
    menu = await flow.async_step_init()
    assert menu["menu_options"] == ["stop_watching"]
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await flow.async_step_stop_watching({})
    assert result["type"] == "create_entry"
    reload.assert_called_once_with(entry.entry_id)
    assert entry.options["exclude_devices"] == [garage_device]
    assert not entry.options.get("device_integrations_excluded")
    for owner, _, _ in plugs.values():
        owner.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_an_entry_down_flow_without_its_entry(hass: HomeAssistant) -> None:
    """The WatchFor entry went away meanwhile: nothing to change."""
    from custom_components.watchfor.repairs import EntryDownFlow  # noqa: PLC0415

    flow = EntryDownFlow("gone", "shelly", "shelly · garage plug", ["d1"])
    flow.hass = hass
    result = await flow.async_step_stop_watching({})
    assert result["type"] == "abort"
    assert result["reason"] == "failed"


async def test_how_an_entry_is_named(hass: HomeAssistant) -> None:
    """A hub has no label; an entry: its device, its title, never an e-mail."""
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        DeviceHealthEvaluator,
    )

    devices = dr.async_get(hass)
    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    hub = MockConfigEntry(domain="zha", title="ZHA")
    hub.add_to_hass(hass)
    assert evaluator._entry_label(hub.entry_id, "zha", {"d"}) == ""

    def entry(title: str, *names: str | None) -> tuple[str, set[str]]:
        owner = MockConfigEntry(domain="hue", title=title)
        owner.add_to_hass(hass)
        made = {
            devices.async_get_or_create(
                config_entry_id=owner.entry_id,
                identifiers={("hue", f"{title}-{n}")},
                name=name,
            ).id
            for n, name in enumerate(names)
        }
        return owner.entry_id, made

    one, one_devices = entry("Bridge A", "Hallway bridge")
    many, many_devices = entry("Upstairs bridge", "Lamp 1", "Lamp 2")
    account, account_devices = entry("me@example.com", "Lamp 3", "Lamp 4")
    unnamed, unnamed_devices = entry("Attic bridge", None)
    hidden, hidden_devices = entry("you@example.com", None)
    assert evaluator._entry_label(one, "hue", one_devices) == "Hallway bridge"
    assert evaluator._entry_label(many, "hue", many_devices) == "Upstairs bridge"
    assert evaluator._entry_label(account, "hue", account_devices) == "Lamp 3"
    assert evaluator._entry_label(unnamed, "hue", unnamed_devices) == "Attic bridge"
    assert evaluator._entry_label(hidden, "hue", hidden_devices) == "hue"


async def test_a_private_legacy_report_links_no_integration(
    hass: HomeAssistant,
) -> None:
    """Without a home, private mode: the integration page without its name."""
    from custom_components.watchfor.heartbeats import _stuck_url  # noqa: PLC0415
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        DeviceHealthEvaluator,
        StuckIntegration,
    )

    evaluator = DeviceHealthEvaluator(hass, "device_health", "x", {})
    evaluator.stuck = {
        "zha": StuckIntegration("zha", "Zigbee Home Automation", 3, dt_util.utcnow())
    }
    assert _stuck_url(evaluator, private=True) == (
        "https://my.home-assistant.io/redirect/integration/"
    )


async def test_an_upcoming_restart_window_goes_at_the_claim(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The 0.5.x restart window, still "upcoming" in WatchFor, goes at the claim.

    WatchFor shows a window that has just begun as upcoming for up to a
    minute: at an upgrade that is exactly when the claim converts. The same
    rules: our name, over this install's monitors only.
    """
    entry = await legacy_setup(hass)
    await settle(hass, freezer, 1)
    manager = entry.runtime_data.heartbeats
    name = manager._restart_window_name()
    by_state = {
        "active": [],
        "upcoming": [
            _win(name, ["hb_alive", "hb_backups"], "w-upcoming"),
            _win(name, ["hb_alive", "router"], "w-mixed"),
            _win("Router firmware", ["hb_alive"], "w-theirs"),
        ],
    }

    async def windows(*, state: str | None = None, **kw: Any) -> list[Any]:
        return list(by_state.get(str(state), []))

    mock_client.list_maintenance_windows.side_effect = windows
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(claim="linked")
    await manager.home.async_register(force=True)
    deleted = [c.args[0] for c in mock_client.delete_maintenance_window.await_args_list]
    assert deleted == ["w-upcoming"]
    states = {
        c.kwargs.get("state")
        for c in mock_client.list_maintenance_windows.await_args_list
    }
    assert {"active", "upcoming"} <= states


async def test_the_state_shown_follows_the_first_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Waiting for the first report: once it is in, "active" within seconds.

    The report's own answer still says waiting (WatchFor activates the home
    right after); an alive ping 5 s later brings the new state to the card
    and diagnostics, not a whole alive period later. Once only.
    """
    from custom_components.watchfor.api import HomePingAnswer  # noqa: PLC0415

    served = {"state": "waiting_first_report"}

    async def ping(session: Any, url: str, body: Any, **kw: Any) -> HomePingAnswer:
        answer = HomePingAnswer(200, 600, served["state"])
        if body:
            # The report is in: the next answer says active.
            served["state"] = "active"
        return answer

    home_ping.side_effect = ping
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(state="waiting_first_report", alive_seconds=600),
            options=entry_options(**DEVICE_OPTIONS),
        ),
    )
    home = entry.runtime_data.heartbeats.home
    await settle(hass, freezer, 3)
    assert home.diagnostics()["state"] == "waiting_first_report"
    alive_before = sum(1 for c in home_ping.call_args_list if not c.args[2])
    await settle(hass, freezer, 6)
    assert home.diagnostics()["state"] == "active"
    assert home.facts() is not None
    assert home.facts()["state"] == "active"  # type: ignore[index]
    alive = sum(1 for c in home_ping.call_args_list if not c.args[2])
    assert alive == alive_before + 1
    # Paused and resumed later: waiting again, asked again after that report.
    served["state"] = "waiting_first_report"
    home._state_heard("waiting_first_report")
    assert home._state_asked is False


async def test_soon_does_nothing_for_a_stopped_or_missing_pinger(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """No early ping from a pinger that is stopped or whose home is missing."""
    from custom_components.watchfor.home import async_get_home_pinger  # noqa: PLC0415

    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options=entry_options(**DEVICE_OPTIONS)
        ),
    )
    await settle(hass, freezer, 3)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    timer = pinger._timer
    pinger.missing = True
    pinger.soon(5)
    assert pinger._timer is timer
    pinger.missing = False


async def test_an_evaluation_during_a_send_is_no_second_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A verdict seen while a report is on its way is compared with that report.

    The same verdict: no change report after it (it used to go 5 s later,
    identical). A different one: a change report as always.
    """
    from custom_components.watchfor.api import HomePingAnswer  # noqa: PLC0415

    from .test_home import LEAK, leak_home, passes  # noqa: PLC0415

    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    runner = entry.runtime_data.heartbeats.runners["watch_aaaaaaaaaaaa"]
    gate = asyncio.Event()
    seen: dict[str, Any] = {}

    async def slow(*args: Any, **kw: Any) -> HomePingAnswer:
        if args[2]:
            seen["sending"] = dict(home._sending_fp or {})
            await gate.wait()
        return HomePingAnswer(200, 60, "active")

    home_ping.side_effect = slow
    count = len(home_ping.call_args_list)
    home.request_refresh()
    for _ in range(40):
        # Time on, without waiting for the held send.
        freezer.tick(timedelta(seconds=0.25))
        async_fire_time_changed(hass)
        for _ in range(5):
            await asyncio.sleep(0)
        if seen:
            break
    assert seen["sending"]
    # The same verdict while the report is held mid-send: nothing new.
    home.observe(runner)
    assert home._change_at is None
    gate.set()
    await settle(hass, freezer, 7)
    reports = [c for c in home_ping.call_args_list[count:] if c.args[2]]
    assert len(reports) == 1
    assert home._sending_fp is None
    # A different verdict: a change report, as always.
    hass.states.async_set(LEAK, "on")
    await passes(hass, freezer, 4)
    reports = [c for c in home_ping.call_args_list[count:] if c.args[2]]
    assert len(reports) == 2
