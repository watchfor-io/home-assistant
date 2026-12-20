"""0.7: a watch that can't check (every sensor it checks can't report).

The first 15 minutes Home Assistant keeps what WatchFor was told last; the card
gets the sensors and since when, so it never says "All good" meanwhile. Not
while Home Assistant starts or during a planned outage.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.watchfor.cant_check import (
    CONF_IGNORED_SENSORS,
    CONF_SNOOZED_SENSORS,
    cant_check_facts,
    release_sensors,
    sensor_undo,
)
from custom_components.watchfor.silenced import silenced_payload
from custom_components.watchfor.watches import CustomEvaluator

from .conftest import MockClient, make_config_entry, setup_entry
from .test_v050_gone import WATCH_ID, WATCH_KEY, start, tick, watch
from .test_v050_sensors import zha_leak


def facts(entry: Any, key: str = WATCH_KEY) -> dict[str, Any]:
    rows = entry.runtime_data.heartbeats.watches_payload()
    row = next(r for r in rows if r["id"] == key)
    return {k: row.get(k) for k in ("state", "pending", "safety", "cant_check")}


async def test_unavailable_lists_the_sensors_until_it_reports_a_problem(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Held at first (with since when), then a problem: never listed then."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "off")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 1)
    assert facts(entry) == {
        "state": "ok",
        "pending": None,
        "safety": True,
        "cant_check": [],
    }
    hass.states.async_set(leak, "unavailable")
    went = dt_util.utcnow()
    await tick(hass, freezer, 1)
    got = facts(entry)
    # What WatchFor was told stands; the card learns why it can't check.
    assert got["state"] == "ok"
    assert got["cant_check"] == [
        {
            "entity_id": leak,
            "name": "Water leak detector",
            "since": went.isoformat(),
            # One watch checks it (Ignore says when it's more).
            "watches": 1,
            # 0.7.2 QA: ZHA isn't running here (named; the card offers no
            # "Replace…").
            "cause": "zha",
        }
    ]
    await tick(hass, freezer, 15)
    got = facts(entry)
    # 0.7: still can't check (WatchFor is told so too), never the alarm.
    assert (got["state"], got["pending"]) == ("unknown", "sensors_unavailable")
    assert [r["entity_id"] for r in got["cant_check"]] == [leak]
    # Back: nothing to say.
    hass.states.async_set(leak, "off")
    await tick(hass, freezer, 1)
    assert facts(entry)["cant_check"] == []


async def test_not_while_starting_or_during_a_planned_outage(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A start or a Zigbee2MQTT restart from here: nothing listed yet."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 1)
    runner = entry.runtime_data.heartbeats.runners[WATCH_KEY]
    evaluator = runner.evaluator
    assert isinstance(evaluator, CustomEvaluator)
    assert facts(entry)["cant_check"]
    now = dt_util.utcnow()
    evaluator.quiet_until = now + timedelta(minutes=5)
    assert cant_check_facts(hass, runner, now)["cant_check"] == []
    evaluator.quiet_until = None
    evaluator.missing_after = now + timedelta(minutes=5)
    assert cant_check_facts(hass, runner, now)["cant_check"] == []
    evaluator.missing_after = now
    hass.set_state(CoreState.starting)
    assert cant_check_facts(hass, runner, now)["cant_check"] == []
    hass.set_state(CoreState.running)
    assert cant_check_facts(hass, runner, now)["cant_check"]


async def test_one_of_two_still_checks(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Another sensor still reports: the watch checks; not "can't check"."""
    leak = zha_leak(hass)
    other = zha_leak(hass, "00:11:22:33:44:55:66:77", "Bath leak")
    hass.states.async_set(leak, "unavailable")
    hass.states.async_set(other, "off")
    entry = await start(hass, watch(leak, other))
    await tick(hass, freezer, 1)
    assert facts(entry)["cant_check"] == []


async def test_only_custom_watches_and_their_group(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Built-in checks carry neither; a watch that isn't Safety says so."""
    entry = await setup_entry(hass, make_config_entry())
    await tick(hass, freezer, 1)
    assert facts(entry)["safety"] is False
    runner = entry.runtime_data.heartbeats.runners["backups"]
    assert cant_check_facts(hass, runner) == {}


# ------------------------------------------------------------ Ignore (0.7)


async def _set(hass: HomeAssistant, ws: Any, changes: dict[str, Any]) -> dict[str, Any]:
    """One settings change (a fresh connection: the clock jumps in between)."""
    client = await ws(hass)
    await client.send_json_auto_id(
        {"type": "watchfor/settings/set", "changes": changes}
    )
    result: dict[str, Any] = (await client.receive_json())["result"]
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def test_ignore_until_back_for_a_day_or_for_good(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: Any,
) -> None:
    """The same menu as a failing integration's, each with its way back."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 1)
    assert facts(entry)["cant_check"]

    # Until it's back: not checked meanwhile, listed in Ignored & paused.
    result = await _set(hass, hass_ws_client, {"snooze_sensor": leak})
    assert entry.options[CONF_SNOOZED_SENSORS] == {leak: "until_online"}
    assert result["undo"] == {"unsnooze_sensor": [leak]}
    await hass.async_block_till_done(wait_background_tasks=True)
    await tick(hass, freezer, 1)
    got = facts(entry)
    assert got["cant_check"] == []
    assert got["pending"] == "nothing_to_check"
    rows = silenced_payload(hass, entry)["rows"]
    assert {r["key"]: r["action"] for r in rows if r["kind"] == "sensor"} == {
        f"sns:{leak}": "unsnooze_sensor"
    }
    # Back: the snooze ends by itself (no reload) and it counts again.
    hass.states.async_set(leak, "off")
    await tick(hass, freezer, 1)
    assert CONF_SNOOZED_SENSORS not in entry.options
    assert facts(entry)["state"] == "ok"

    # For good, and Undo.
    hass.states.async_set(leak, "unavailable")
    result = await _set(hass, hass_ws_client, {"ignore_sensor": leak})
    assert entry.options[CONF_IGNORED_SENSORS] == [leak]
    assert result["undo"] == {"unignore_sensor": [leak]}
    await hass.async_block_till_done(wait_background_tasks=True)
    await tick(hass, freezer, 1)
    assert facts(entry)["cant_check"] == []
    rows = silenced_payload(hass, entry)["rows"]
    assert [r["action"] for r in rows if r["kind"] == "sensor"] == ["unignore_sensor"]
    result = await _set(hass, hass_ws_client, result["undo"])
    assert CONF_IGNORED_SENSORS not in entry.options
    assert result["undo"] == {"ignore_sensor": [leak]}

    # For 24 hours: then it counts again.
    result = await _set(
        hass, hass_ws_client, {"snooze_sensor": [leak], "snooze_hours": 24}
    )
    assert entry.options[CONF_SNOOZED_SENSORS][leak] != "until_online"
    await hass.async_block_till_done(wait_background_tasks=True)
    await tick(hass, freezer, 1)
    assert facts(entry)["cant_check"] == []
    freezer.tick(timedelta(hours=24))
    await tick(hass, freezer, 1)
    assert CONF_SNOOZED_SENSORS not in entry.options
    # Out for a day: it counts again, at once (can't check).
    assert facts(entry)["state"] == "unknown"
    assert facts(entry)["cant_check"]


async def test_count_again_with_undo_and_odd_entries(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: Any,
) -> None:
    """Stop ignoring puts the snooze back on Undo; an unreadable end is dropped."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable")
    until = (dt_util.utcnow() + timedelta(hours=3)).isoformat()
    entry = await start(
        hass,
        watch(leak),
        **{CONF_SNOOZED_SENSORS: {leak: until, "binary_sensor.x": "soon"}},
    )
    runner = entry.runtime_data.heartbeats.runners[WATCH_KEY]
    assert isinstance(runner.evaluator, CustomEvaluator)
    assert set(runner.evaluator.snoozed_sensors) == {leak}
    result = await _set(hass, hass_ws_client, {"unsnooze_sensor": leak})
    assert result["undo"] == {"snooze_sensor": [leak], "snooze_until": until}
    assert entry.options[CONF_SNOOZED_SENSORS] == {"binary_sensor.x": "soon"}
    # Nothing to undo when nothing changed.
    assert sensor_undo({}, {"unsnooze_sensor": [leak], "unignore_sensor": [leak]}) == {}
    # A snooze that ends for a sensor already gone from the options: nothing written.
    options = dict(entry.options)
    release_sensors(entry.runtime_data.heartbeats, ["binary_sensor.nope"])
    assert dict(entry.options) == options


async def test_a_sensor_two_watches_check(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Ignoring it is for both: each watch's line says how many check it."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable")
    second = f"{WATCH_ID}b"
    entry = await start(hass, watch(leak), watch(leak, id=second, name="Bathroom"))
    await tick(hass, freezer, 6)
    for key in (WATCH_KEY, f"watch_{second}"):
        rows = facts(entry, key)["cant_check"]
        assert [(r["entity_id"], r["watches"]) for r in rows] == [(leak, 2)]
