"""0.3.1: watch severities in the payload; no stale report around an options change."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.const import (
    CONF_ABANDON_DISMISSED,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_SIDEBAR_DASHBOARD,
    CONF_WATCHES,
)
from custom_components.watchfor.heartbeats import HOLD_MAX_SECONDS
from custom_components.watchfor.home import DEFAULT_GROUP_SEVERITY

from .conftest import (
    CUSTOM_WATCH,
    NOW,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .home_contract import CONTRACT


async def test_watch_severity_in_the_card_payload(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """WatchFor's severity: Home Assistant online critical; the rest warn.

    QA 0.7.1: the Freezer's stored "How urgent" (critical) never colours the
    card: WatchFor alerts on a watch of "My watches" as a warning.
    """
    watches = {
        w["id"]: w["severity"]
        for w in init_integration.runtime_data.heartbeats.watches_payload()
    }
    assert watches == {
        "alive": "critical",
        "backups": "warning",
        "device_health": "warning",
        "system_health": "warning",
        WATCH_KEY: "warning",
    }


async def test_safety_watch_is_critical_whatever_is_stored(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """QA 0.7.1: one severity per problem, WatchFor's (by the check's group).

    A Safety watch stored as a warning is critical (WatchFor's Safety row); a
    watch of your own stored as critical is a warning. The report's own
    ``severity`` hint (the contract) is untouched.
    """
    leak = {
        "id": "leak01",
        "name": "Water leak",
        "target": {"entity_id": ["binary_sensor.bathroom_leak"]},
        "condition": "state_is",
        "value": "on",
        "severity": "warning",
        "group": "safety",
    }
    options = entry_options(**{CONF_WATCHES: [dict(CUSTOM_WATCH), leak]})
    entry = await setup_entry(hass, make_config_entry(options=options))
    watches = {
        w["id"]: w["severity"] for w in entry.runtime_data.heartbeats.watches_payload()
    }
    assert (watches[WATCH_KEY], watches["watch_leak01"]) == ("warning", "critical")


def test_group_severity_is_watchfor_s_default_rows() -> None:
    """The table the card colours from is WatchFor's default rows (contract).

    www lib/homes/contract/rules.ts: each row's urgency, then the urgency's
    rule severity; defaults.json pins both. A row added or changed there
    fails here.
    """
    pinned = json.loads((CONTRACT / "defaults.json").read_text())
    rules = pinned["urgency_rules"]
    assert {
        row: rules[setting["urgency"]]["quiet_hours_off"]["severity"]
        for row, setting in pinned["rows"].items()
    } == DEFAULT_GROUP_SEVERITY
    # Quiet hours never change a severity, only when it is delivered.
    assert all(
        rule["quiet_hours_on"]["severity"] == rule["quiet_hours_off"]["severity"]
        for rule in rules.values()
    )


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

    # What goes in the home's report: each verdict the home observes.
    observed: list[str] = []
    observe = manager.home.observe

    def counting(r: Any) -> None:
        observed.append(r.key)
        observe(r)

    manager.home.observe = counting  # type: ignore[method-assign]

    def health_pings() -> int:
        return observed.count("device_health")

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
    await manager._evaluate(runner)
    assert health_pings() == before
    # A second change while held restarts the wait.
    await advance(HOLD_MAX_SECONDS - 5)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_BATTERY_INTEGRATIONS_EXCLUDED: []}
    )
    await advance(10)
    assert manager._held is True
    await manager._evaluate(runner)
    assert health_pings() == before

    # No reload came: reports resume.
    await advance(HOLD_MAX_SECONDS)
    assert manager._held is False
    await manager._evaluate(runner)
    assert health_pings() == before + 1

    # Unloading while held cancels the release timer.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_BATTERY_INTEGRATIONS_EXCLUDED: ["zha"]}
    )
    assert manager._hold_release is not None
    await hass.config_entries.async_unload(entry.entry_id)
    assert manager._hold_release is None
