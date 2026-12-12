"""0.3.1: watch severities in the payload; no stale report around an options change."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.const import (
    CONF_ABANDON_DISMISSED,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_SIDEBAR_DASHBOARD,
)
from custom_components.watchfor.heartbeats import HOLD_MAX_SECONDS
from custom_components.watchfor.watches import WatchResult

from .conftest import (
    NOW,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)


async def test_watch_severity_in_the_card_payload(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Home Assistant online and critical custom watches are critical; the rest warn."""
    watches = {
        w["id"]: w["severity"]
        for w in init_integration.runtime_data.heartbeats.watches_payload()
    }
    assert watches == {
        "alive": "critical",
        "backups": "warning",
        "device_health": "warning",
        "system_health": "warning",
        WATCH_KEY: "critical",
    }


async def test_no_report_with_old_options(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: Any,
) -> None:
    """Between an options change and the reload, the old evaluators report nothing."""
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["device_health"]

    async def advance(seconds: float) -> None:
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    def health_pings() -> int:
        return sum(
            1
            for call in mock_send_ping.await_args_list
            if call.args[1].endswith("secret-token-device_health")
        )

    await advance(30)
    before = health_pings()

    # Options that change nothing that runs (no reload follows): no hold.
    for key, value in (
        (CONF_SIDEBAR_DASHBOARD, False),
        (CONF_ABANDON_DISMISSED, ["zha"]),
    ):
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, key: value}
        )
        assert manager._held is False
    # Another entry's change is not ours.
    other = MockConfigEntry(domain="zha", options={"x": 1})
    other.add_to_hass(hass)
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, other
    )
    assert manager._held is False

    # A queued extra report is dropped, and nothing reports with the old options.
    manager._report_soon(runner)
    assert runner.soon_timer is not None
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_BATTERY_INTEGRATIONS_EXCLUDED: ["mobile_app"]},
    )
    assert manager._held is True
    assert runner.soon_timer is None
    await manager._evaluate_and_ping(runner, force=True)
    assert health_pings() == before
    # A second change while held restarts the wait.
    await advance(HOLD_MAX_SECONDS - 5)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_BATTERY_INTEGRATIONS_EXCLUDED: []}
    )
    await advance(10)
    assert manager._held is True
    await manager._evaluate_and_ping(runner, force=True)
    assert health_pings() == before

    # No reload came: reports resume.
    await advance(HOLD_MAX_SECONDS)
    assert manager._held is False
    await manager._evaluate_and_ping(runner, force=True)
    assert health_pings() == before + 1

    # Unloading while held cancels the release timer.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_BATTERY_INTEGRATIONS_EXCLUDED: ["zha"]}
    )
    assert manager._hold_release is not None
    await hass.config_entries.async_unload(entry.entry_id)
    assert manager._hold_release is None


async def test_undecided_watch_repeats_its_last_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: Any,
) -> None:
    """Held after a restart, a watch still tells WatchFor what it last said."""
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["device_health"]
    assert runner.evaluator is not None
    runner.evaluator.evaluate = lambda now: WatchResult(None, "")  # type: ignore[method-assign]

    def health_pings() -> list[Any]:
        return [
            call
            for call in mock_send_ping.await_args_list
            if call.args[1].endswith("secret-token-device_health")
        ]

    # Nothing said yet: nothing to repeat.
    runner.sent_ok = None
    runner.last_ping = None
    before = len(health_pings())
    await manager._evaluate_and_ping(runner)
    assert len(health_pings()) == before

    # The last report was a problem, 11 minutes ago: it is sent again.
    runner.sent_ok = False
    runner.sent_reason = "Offline devices (1): TV unavailable"
    runner.last_ping = dt_util.utcnow() - timedelta(minutes=11)
    await manager._evaluate_and_ping(runner)
    call = health_pings()[-1]
    assert call.args[2] == "fail"
    report = json.loads(call.args[3])
    assert report["summary"] == "Offline devices (1): TV unavailable"
    assert report["items"] == []
    assert runner.sent_reason == "Offline devices (1): TV unavailable"
    # Not due yet: quiet.
    await manager._evaluate_and_ping(runner)
    assert len(health_pings()) == before + 1
    # An OK is repeated with its summary too.
    runner.sent_ok = True
    runner.sent_reason = "26 devices online, no low batteries"
    runner.last_ping = dt_util.utcnow() - timedelta(minutes=10)
    await manager._evaluate_and_ping(runner)
    call = health_pings()[-1]
    assert call.args[2] == "success"
    assert json.loads(call.args[3])["summary"] == "26 devices online, no low batteries"
    assert runner.sent_reason == "26 devices online, no low batteries"
