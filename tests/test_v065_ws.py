"""0.6.5 dashboard commands: integrations left out, add a watch, reasons."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.const import (
    CONF_EXCLUDE_CONFIG_ENTRIES,
    CONF_PRESETS,
    CONF_SNOOZED_ENTRIES,
    CONF_UPDATE_DAYS,
    CONF_WATCHES,
    PRESET_SYSTEM_HEALTH,
    SNOOZE_UNTIL_LOADED,
)
from custom_components.watchfor.heartbeats import HeartbeatManager
from custom_components.watchfor.silenced import silenced_payload
from custom_components.watchfor.watches import (
    PENDING_FIRST_CHECK,
    SystemHealthEvaluator,
    WatchResult,
)

from .conftest import (
    MockClient,
    entry_options,
    make_config_entry,
    make_plan,
    setup_entry,
)


async def _ws(client: Any, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


@pytest.fixture
def radio(hass: HomeAssistant) -> Any:
    """A failing integration ("Philips TAM6805"), unloaded at teardown."""
    other = MockConfigEntry(domain="frontier_silicon", title="Philips TAM6805")
    other.add_to_hass(hass)
    other.mock_state(hass, ConfigEntryState.SETUP_RETRY, "no answer")
    yield other
    other.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_ignore_an_integration_every_way_with_undo(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
    radio: MockConfigEntry,
) -> None:
    """For good, until it's back, for 24 h; each with its Undo; and its rows."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    rid = radio.entry_id
    client = await hass_ws_client(hass)

    async def change(**changes: Any) -> dict[str, Any]:
        return await _ws(client, {"type": "watchfor/settings/set", "changes": changes})

    with patch.object(hass.config_entries, "async_schedule_reload"):
        # For good, and back.
        answer = await change(exclude_config_entry=rid)
        assert answer["result"]["undo"] == {"include_config_entry": rid}
        assert entry.options[CONF_EXCLUDE_CONFIG_ENTRIES] == [rid]
        rows = silenced_payload(hass, entry)["rows"]
        assert [(r["group"], r["kind"], r["action"], r["name"]) for r in rows] == [
            (
                "ignored",
                "integration",
                "include_config_entry",
                "Philips TAM6805 (frontier_silicon)",
            )
        ]
        answer = await change(include_config_entry=rid)
        assert answer["result"]["undo"] == {"exclude_config_entry": rid}
        assert CONF_EXCLUDE_CONFIG_ENTRIES not in entry.options
        # Until it's back.
        answer = await change(snooze_config_entry=rid)
        assert answer["result"]["undo"] == {"unsnooze_config_entry": rid}
        assert entry.options[CONF_SNOOZED_ENTRIES] == {rid: SNOOZE_UNTIL_LOADED}
        row = silenced_payload(hass, entry)["rows"][0]
        assert (row["group"], row["action"], row["until"]) == (
            "muted",
            "unsnooze_config_entry",
            SNOOZE_UNTIL_LOADED,
        )
        # Stop ignoring; its Undo puts the same snooze back.
        answer = await change(unsnooze_config_entry=rid)
        assert answer["result"]["undo"] == {
            "snooze_config_entry": rid,
            "snooze_until": SNOOZE_UNTIL_LOADED,
        }
        assert CONF_SNOOZED_ENTRIES not in entry.options
        await change(**answer["result"]["undo"])
        assert entry.options[CONF_SNOOZED_ENTRIES] == {rid: SNOOZE_UNTIL_LOADED}
        await change(unsnooze_config_entry=rid)
        # For 24 hours.
        before = dt_util.utcnow()
        await change(snooze_config_entry=rid, snooze_hours=24)
        until = dt_util.parse_datetime(entry.options[CONF_SNOOZED_ENTRIES][rid])
        assert until is not None
        assert until - before >= timedelta(hours=24)
        # Snoozed twice: one Undo less (it was snoozed already).
        answer = await change(snooze_config_entry=rid)
        assert answer["result"]["undo"] is None
        # Two integrations snoozed: one leaves, one stays.
        other = MockConfigEntry(domain="met")
        other.add_to_hass(hass)
        await change(snooze_config_entry=other.entry_id)
        await change(unsnooze_config_entry=rid)
        assert list(entry.options[CONF_SNOOZED_ENTRIES]) == [other.entry_id]
        # Two ignored for good: one leaves, one stays.
        await change(exclude_config_entry=rid)
        await change(exclude_config_entry=other.entry_id)
        await change(include_config_entry=rid)
        assert entry.options[CONF_EXCLUDE_CONFIG_ENTRIES] == [other.entry_id]
        # Unknown integrations.
        for key in ("exclude_config_entry", "snooze_config_entry"):
            answer = await change(**{key: "nope"})
            assert answer["error"]["code"] == "not_found"
        # System health's settings, and what the dialog shows.
        await change(**{CONF_UPDATE_DAYS: 30})
        assert entry.options[CONF_UPDATE_DAYS] == 30
        payload = (await _ws(client, {"type": "watchfor/settings/get"}))["result"]
        system = payload["system_health"]
        assert system["update_days"] == 30
        assert system["integration_grace_minutes"] == 15
        assert {(i["id"], i["until"]) for i in system["ignored"]} == {
            (other.entry_id, None),
            (other.entry_id, SNOOZE_UNTIL_LOADED),
        }


async def test_the_manager_ends_integration_snoozes(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    radio: MockConfigEntry,
) -> None:
    """Loaded again: the snooze leaves the options (no reload)."""
    rid = radio.entry_id
    second = MockConfigEntry(domain="met")
    second.add_to_hass(hass)
    second.mock_state(hass, ConfigEntryState.SETUP_ERROR)
    sid = second.entry_id
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                **{
                    CONF_SNOOZED_ENTRIES: {
                        rid: SNOOZE_UNTIL_LOADED,
                        sid: SNOOZE_UNTIL_LOADED,
                        # A removed integration: over at the first look.
                        "gone": SNOOZE_UNTIL_LOADED,
                    }
                }
            )
        ),
    )
    assert set(entry.options[CONF_SNOOZED_ENTRIES]) == {rid, sid}
    manager: HeartbeatManager = entry.runtime_data.heartbeats
    evaluator = manager.runners[PRESET_SYSTEM_HEALTH].evaluator
    assert isinstance(evaluator, SystemHealthEvaluator)
    # Nothing ended: nothing to do.
    evaluator.rearmed_entries = set()
    manager._rearm_entries(evaluator)
    # Ended but already gone from the options: nothing either.
    evaluator.rearmed_entries = {"c"}
    manager._rearm_entries(evaluator)
    assert set(entry.options[CONF_SNOOZED_ENTRIES]) == {rid, sid}
    # One ends, then the last.
    evaluator.rearmed_entries = {rid}
    manager._rearm_entries(evaluator)
    assert entry.options[CONF_SNOOZED_ENTRIES] == {sid: SNOOZE_UNTIL_LOADED}
    evaluator.rearmed_entries = {sid}
    manager._rearm_entries(evaluator)
    assert CONF_SNOOZED_ENTRIES not in entry.options
    second.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_never_a_bare_unknown(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """An undecided watch tells the card why (and until when, if known)."""
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    manager: HeartbeatManager = entry.runtime_data.heartbeats
    runner = manager.runners[PRESET_SYSTEM_HEALTH]
    runner.result = None
    assert manager._pending_facts(runner) == {"pending": PENDING_FIRST_CHECK}
    until = dt_util.utcnow()
    runner.result = WatchResult(None, "Checking", pending="starting", until=until)
    assert manager._pending_facts(runner) == {
        "pending": "starting",
        "pending_until": until.isoformat(),
    }
    runner.result = WatchResult(None, "")
    assert manager._pending_facts(runner) == {
        "pending": PENDING_FIRST_CHECK,
        "pending_until": None,
    }
    row = next(w for w in manager.watches_payload() if w["id"] == runner.key)
    assert row["pending"] == PENDING_FIRST_CHECK
    runner.result = WatchResult(True, "fine")
    assert manager._pending_facts(runner) == {}


async def test_add_a_watch_from_the_dashboard(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Found sensors and built-in checks that are off, added in one click."""
    owner = MockConfigEntry(domain="shelly")
    owner.add_to_hass(hass)
    leak = er.async_get(hass).async_get_or_create(
        "binary_sensor", "shelly", "leak1", original_device_class="moisture"
    )
    hass.states.async_set(leak.entity_id, "off")
    options = entry_options(
        **{CONF_PRESETS: {"alive": True, "device_health": True}, CONF_WATCHES: []}
    )
    entry = await setup_entry(hass, make_config_entry(options=options))
    client = await hass_ws_client(hass)
    catalog = (await _ws(client, {"type": "watchfor/watches/catalog"}))["result"]
    assert [f["key"] for f in catalog["found"]] == ["leak"]
    assert catalog["found"][0]["count"] == 1
    assert [b["key"] for b in catalog["builtin"]] == ["backups", "system_health"]
    # A home needs no monitor per watch: no "plan full" any more (0.7).
    assert "plan_full" not in catalog
    assert catalog["can_write"] is True
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        answer = await _ws(
            client, {"type": "watchfor/watches/add", "suggestion": "leak"}
        )
        assert answer["result"]["added"] == "Water leak"
        assert entry.options[CONF_WATCHES][0]["target"] == {
            "entity_id": [leak.entity_id]
        }
        answer = await _ws(
            client, {"type": "watchfor/watches/add", "preset": "system_health"}
        )
        assert answer["result"]["added"] == "System health"
        assert entry.options[CONF_PRESETS]["system_health"] is True
        assert reload.call_count == 2
        # Gone from the catalog once added; unknown ones refused.
        catalog = (await _ws(client, {"type": "watchfor/watches/catalog"}))["result"]
        assert catalog["found"] == []
        for bad in ({"preset": "system_health"}, {"suggestion": "leak"}, {}):
            answer = await _ws(client, {"type": "watchfor/watches/add", **bad})
            assert answer["error"]["code"] == "not_found"
        # A full plan doesn't matter (a home needs no monitor per watch).
        entry.runtime_data.coordinator.plan = make_plan(max_monitors=5)
        # "Read + this home only" may add watches: they are the home's.
        runtime = entry.runtime_data
        runtime.can_write = False
        runtime.home_only = True
        catalog = (await _ws(client, {"type": "watchfor/watches/catalog"}))["result"]
        assert catalog["can_write"] is True
        answer = await _ws(
            client, {"type": "watchfor/watches/add", "preset": "backups"}
        )
        assert answer["result"]["added"] == "Backups"
        assert reload.call_count == 3
        # A read-only connection may not (it has no home).
        runtime.home_only = False
        catalog = (await _ws(client, {"type": "watchfor/watches/catalog"}))["result"]
        assert catalog["can_write"] is False
        answer = await _ws(client, {"type": "watchfor/watches/add", "preset": "zigbee"})
        assert answer["error"]["code"] == "read_only"
        runtime.can_write = True
    # Not loaded.
    for kind in ("catalog", "add"):
        answer = await _ws(
            client, {"type": f"watchfor/watches/{kind}", "entry_id": "nope"}
        )
        assert answer["error"]["code"] == "not_found"
    owner.mock_state(hass, ConfigEntryState.NOT_LOADED)
