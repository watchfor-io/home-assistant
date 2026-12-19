"""0.7: a sensor whose last reading was the alarm keeps the alarm while it can't report.

WatchFor (home report v3.2, fixtures MANIFEST c1574ae5) hears ``status:
problem`` + ``cause: sensors_gone`` as "not a problem" for the alarm rule:
it resolves the alarm incident and opens the gone (warning) one. So the
sender says ``sensors_gone`` only when no failing sensor's last real reading
was the alarm:

- wet, then unavailable: still the alarm, no cause (also past the grace);
- dry, then unavailable past the grace: ``sensors_gone``;
- unavailable, then dry again: OK;
- one wet, another unavailable: the alarm, no cause;
- a restart in each state keeps it (the held alarm is kept with the
  sensors' memory).
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.sensors import SensorMemory

from .conftest import MockClient
from .test_v050_gone import WATCH_ID, WATCH_KEY, sent, start, tick, watch
from .test_v050_sensors import zha_leak
from .test_v070_cant_check import facts

KITCHEN = "00:11:22:33:44:55:66:77"


def problems(checks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [c for c in checks if c["status"] == "problem"]


def own_sensor(hass: HomeAssistant, entry: Any) -> str:
    """The watch's own problem binary sensor (on = its alarm)."""
    entity_id = er.async_get(hass).async_get_entity_id(
        "binary_sensor",
        DOMAIN,
        f"{entry.runtime_data.organization_id}_watch_{WATCH_KEY}",
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


async def restart(hass: HomeAssistant, entry: Any, *sensors: str) -> None:
    """Every sensor back "unavailable" for a moment (what a restart restores), then started."""
    hass.set_state(CoreState.starting)
    for entity_id in sensors:
        hass.states.async_remove(entity_id)
        hass.states.async_set(entity_id, "unavailable")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_wet_then_offline_keeps_the_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A leak that reported wet, then went silent: the alarm, never "sensors gone"."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    alarm = sent(mock_send_ping)[-1]
    assert (alarm["status"], alarm.get("cause", ""), alarm["severity"]) == (
        "problem",
        "",
        "critical",
    )
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 2)
    # At once and past the grace: the alarm with the sensor offline as context.
    for minutes in (0, 30):
        await tick(hass, freezer, minutes)
        last = sent(mock_send_ping)[-1]
        assert (last["status"], last.get("cause", ""), last["severity"]) == (
            "problem",
            "",
            "critical",
        )
        assert "when last seen · offline since" in last["summary"], last["summary"]
    assert all(c.get("cause", "") == "" for c in problems(sent(mock_send_ping)))
    assert all(c["status"] != "ok" for c in sent(mock_send_ping))
    # The card: the alarm (failing), never "can't check"; the sensor offline
    # as context (its own field, never the can't-check list and its Ignore).
    got = facts(entry)
    assert got["state"] == "failing"
    assert got["cant_check"] == []
    row = next(
        r
        for r in entry.runtime_data.heartbeats.watches_payload()
        if r["id"] == WATCH_KEY
    )
    assert [(r["entity_id"], r["name"]) for r in row["alarm_offline"]] == [
        (leak, "Water leak detector")
    ]
    assert own_sensor(hass, entry) == "on"
    # Dry again: nothing held, the field is gone.
    hass.states.async_set(leak, "off")
    await tick(hass, freezer, 1)
    row = next(
        r
        for r in entry.runtime_data.heartbeats.watches_payload()
        if r["id"] == WATCH_KEY
    )
    assert "alarm_offline" not in row


async def test_dry_then_offline_is_sensors_gone(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Fine before it went silent: past the grace, "sensors gone" (a warning)."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "off")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 25)
    last = sent(mock_send_ping)[-1]
    assert (last["status"], last.get("cause", ""), last["severity"]) == (
        "problem",
        "sensors_gone",
        "warning",
    )
    assert facts(entry)["state"] == "unknown"


async def test_offline_then_dry_again_is_ok(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Wet, silent, then a real reading again: dry is OK, and the alarm is let go."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 25)
    assert sent(mock_send_ping)[-1].get("cause", "") == ""
    hass.states.async_set(leak, "off")
    await tick(hass, freezer, 6)
    assert sent(mock_send_ping)[-1]["status"] == "ok"
    assert facts(entry)["state"] == "ok"
    # Silent again after a dry reading: now it can't check ("sensors gone").
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 25)
    assert sent(mock_send_ping)[-1].get("cause", "") == "sensors_gone"


async def test_one_wet_another_offline_is_the_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A mix: a real problem reading and a sensor that can't report: the alarm, no cause."""
    leak = zha_leak(hass)
    kitchen = zha_leak(hass, KITCHEN, "Kitchen leak")
    hass.states.async_set(leak, "on")
    hass.states.async_set(kitchen, "off")
    await start(hass, watch(leak, kitchen))
    await tick(hass, freezer, 2)
    hass.states.async_set(kitchen, "unavailable")
    await tick(hass, freezer, 25)
    last = sent(mock_send_ping)[-1]
    assert (last["status"], last.get("cause", ""), last["severity"]) == (
        "problem",
        "",
        "critical",
    )
    # …and when the wet one goes silent too: still the alarm.
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 25)
    last = sent(mock_send_ping)[-1]
    assert (last["status"], last.get("cause", "")) == ("problem", "")
    assert all(c.get("cause", "") == "" for c in problems(sent(mock_send_ping)))


async def test_back_from_offline_still_wet_never_flaps(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ "Wet for 5 minutes": back still wet is the same alarm, never OK in between."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on")
    await start(hass, watch(leak, for_minutes=5))
    await tick(hass, freezer, 7)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    told = len(sent(mock_send_ping))
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 25)
    hass.states.async_set(leak, "on")
    await tick(hass, freezer, 3)
    after = sent(mock_send_ping)[told:]
    assert after
    assert all((c["status"], c.get("cause", "")) == ("problem", "") for c in after)


async def test_a_restart_keeps_each_state(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Held alarm, "sensors gone" and OK each come back the same after a restart."""
    wet = zha_leak(hass)
    dry = zha_leak(hass, KITCHEN, "Kitchen leak")
    fine = zha_leak(hass, "00:aa:bb:cc:dd:ee:ff:01", "Cellar leak")
    hass.states.async_set(wet, "on")
    hass.states.async_set(dry, "off")
    hass.states.async_set(fine, "off")
    entry = await start(
        hass,
        watch(wet),
        watch(dry, id=f"{WATCH_ID}b", name="Kitchen leak"),
        watch(fine, id=f"{WATCH_ID}c", name="Cellar leak"),
    )
    await tick(hass, freezer, 2)
    hass.states.async_set(wet, "unavailable")
    hass.states.async_set(dry, "unavailable")
    await tick(hass, freezer, 30)
    assert sent(mock_send_ping)[-1].get("cause", "") == ""
    assert sent(mock_send_ping, f"{WATCH_KEY}b")[-1].get("cause", "") == "sensors_gone"
    told = {k: len(sent(mock_send_ping, k)) for k in (WATCH_KEY, f"{WATCH_KEY}b")}

    await restart(hass, entry, wet, dry, fine)
    # The fine one reports again; the other two stay silent.
    hass.states.async_set(fine, "off")
    await tick(hass, freezer, 30)
    held = sent(mock_send_ping)[told[WATCH_KEY] :]
    assert held
    # The alarm stands: never "sensors gone", never OK (no false recovery).
    assert all((c["status"], c.get("cause", "")) == ("problem", "") for c in held)
    assert "when last seen · offline since" in held[-1]["summary"]
    gone = sent(mock_send_ping, f"{WATCH_KEY}b")[told[f"{WATCH_KEY}b"] :]
    assert gone
    assert all(c["status"] != "ok" for c in gone)
    assert gone[-1]["cause"] == "sensors_gone"
    assert sent(mock_send_ping, f"{WATCH_KEY}c")[-1]["status"] == "ok"
    assert facts(entry)["state"] == "failing"


async def test_the_held_alarm_is_saved(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Kept on disk with the sensors' memory; read back after a restart."""
    since = dt_util.parse_datetime("2026-12-19T03:01:00+00:00")
    assert since is not None
    memory = SensorMemory(hass, "e7")
    wet = {
        "kind": "state",
        "state": "on",
        "domain": "binary_sensor",
        "device_class": "moisture",
    }
    memory.set_alarm(
        WATCH_KEY, {"binary_sensor.leak": (since, "Leak: wet", "wet", wet)}
    )
    assert memory._data()["alarm"] == {
        WATCH_KEY: {
            "binary_sensor.leak": {
                "since": "2026-12-19T03:01:00+00:00",
                "text": "Leak: wet",
                "last": "wet",
                "reading": wet,
            }
        }
    }
    hass_storage["watchfor.e7.sensors"] = {
        "version": 1,
        "key": "watchfor.e7.sensors",
        "data": memory._data(),
    }
    again = SensorMemory(hass, "e7")
    await again.async_load()
    assert again.alarm_facts(WATCH_KEY) == {
        "binary_sensor.leak": (since, "Leak: wet", "wet", wet)
    }
    # Let go: nothing kept.
    again.set_alarm(WATCH_KEY, {})
    assert WATCH_KEY not in again._data()["alarm"]
    # A damaged row is read past.
    hass_storage["watchfor.e8.sensors"] = {
        "version": 1,
        "key": "watchfor.e8.sensors",
        "data": {"alarm": {WATCH_KEY: {"binary_sensor.a": "x", "binary_sensor.b": {}}}},
    }
    damaged = SensorMemory(hass, "e8")
    await damaged.async_load()
    assert damaged.alarm_facts(WATCH_KEY) == {}
    # Kept by 0.7.0 (a word, no reading): read with its word, nothing to translate.
    hass_storage["watchfor.e6.sensors"] = {
        "version": 1,
        "key": "watchfor.e6.sensors",
        "data": {
            "alarm": {
                WATCH_KEY: {
                    "binary_sensor.leak": {
                        "since": "2026-12-19T03:01:00+00:00",
                        "text": "Leak: wet",
                        "last": "wet",
                    }
                }
            }
        },
    }
    old = SensorMemory(hass, "e6")
    await old.async_load()
    assert old.alarm_facts(WATCH_KEY) == {
        "binary_sensor.leak": (since, "Leak: wet", "wet", {})
    }


async def test_ignored_or_turned_off_lets_the_alarm_go(hass: HomeAssistant) -> None:
    """Ignoring the silent sensor (or turning it off) is a decision: its alarm goes too."""
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        CustomEvaluator,
        WatchSpec,
    )

    leak, cellar = "binary_sensor.bath_leak", "binary_sensor.cellar_leak"
    hass.states.async_set(leak, "on")
    hass.states.async_set(cellar, "on")
    evaluator = CustomEvaluator(hass, WatchSpec.from_dict(watch(leak, cellar)))
    await evaluator.async_start(lambda: None)
    now = dt_util.utcnow()
    assert evaluator.evaluate(now).ok is False
    assert set(evaluator.alarm) == {leak, cellar}
    hass.states.async_set(leak, "unavailable")
    hass.states.async_set(cellar, "unavailable")
    held = evaluator.evaluate(now)
    assert held.ok is False
    assert not held.cant_only
    evaluator.ignored_sensors = {leak}
    evaluator.evaluate(now)
    assert set(evaluator.alarm) == {cellar}
    evaluator.disabled = [cellar]
    evaluator.ignored_sensors = {leak, cellar}
    evaluator.evaluate(now)
    assert evaluator.alarm == {}
    evaluator.stop()


def _row(entry: Any) -> dict[str, Any]:
    return next(
        r
        for r in entry.runtime_data.heartbeats.watches_payload()
        if r["id"] == WATCH_KEY
    )


async def test_wet_then_unknown_keeps_the_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Review: "unknown" is no reading; it never lets a wet sensor's alarm go."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    hass.states.async_set(leak, "unknown")
    for minutes in (2, 30):
        await tick(hass, freezer, minutes)
        last = sent(mock_send_ping)[-1]
        assert (last["status"], last.get("cause", "")) == ("problem", "")
        assert "when last seen · offline since" in last["summary"], last["summary"]
    assert all(c["status"] != "ok" for c in sent(mock_send_ping))
    # The card, as while unavailable: the alarm, "sensor offline since …".
    row = _row(entry)
    assert row["state"] == "failing"
    assert [r["entity_id"] for r in row["alarm_offline"]] == [leak]
    assert row["cant_check"] == []
    # A real dry reading lets it go.
    hass.states.async_set(leak, "off")
    await tick(hass, freezer, 6)
    assert sent(mock_send_ping)[-1]["status"] == "ok"
    # Without an alarm, "unknown" stays what it was ("no news", never "can't
    # check": an MQTT sensor reads it until its next change).
    hass.states.async_set(leak, "unknown")
    await tick(hass, freezer, 30)
    assert sent(mock_send_ping)[-1]["status"] == "ok"
    assert _row(entry)["cant_check"] == []


async def test_wet_restart_comes_back_unknown_keeps_the_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Review: after a restart an MQTT sensor reads "unknown" (no retained state)."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    told = len(sent(mock_send_ping))
    await restart(hass, entry, leak)
    hass.states.async_set(leak, "unknown")
    for minutes in (1, 5, 20):
        await tick(hass, freezer, minutes)
        last = sent(mock_send_ping)[-1]
        assert (last["status"], last.get("cause", "")) == ("problem", "")
    after = sent(mock_send_ping)[told:]
    assert after
    assert all((c["status"], c.get("cause", "")) == ("problem", "") for c in after)
    assert _row(entry)["state"] == "failing"


async def test_a_wet_sensor_removed_and_re_added_keeps_the_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Review: gone from Home Assistant never downgrades a leak to "sensors gone"."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    home = entry.runtime_data.heartbeats.home
    episode = home._tracks[WATCH_KEY].problem_since
    evaluator = entry.runtime_data.heartbeats.runners[WATCH_KEY].evaluator
    began = evaluator.alarm[leak][0]
    # The integration drops it (state and registry entry gone).
    hass.states.async_remove(leak)
    er.async_get(hass).async_remove(leak)
    for minutes in (2, 30):
        await tick(hass, freezer, minutes)
        last = sent(mock_send_ping)[-1]
        assert (last["status"], last.get("cause", ""), last["severity"]) == (
            "problem",
            "",
            "critical",
        )
        assert "when last seen · offline since" in last["summary"], last["summary"]
    assert [r["entity_id"] for r in _row(entry)["alarm_offline"]] == [leak]
    # …and adds it back, still wet: the same alarm, from the same moment.
    again = zha_leak(hass)
    assert again == leak
    hass.states.async_set(leak, "on")
    await tick(hass, freezer, 2)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    assert all(c.get("cause", "") == "" for c in problems(sent(mock_send_ping)))
    assert home._tracks[WATCH_KEY].problem_since == episode
    assert evaluator.alarm[leak][0] == began


async def test_taken_out_of_the_watch_the_alarm_closes(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The user stops watching the removed wet sensor: its alarm goes with it."""
    leak = zha_leak(hass)
    kitchen = zha_leak(hass, KITCHEN, "Kitchen leak")
    hass.states.async_set(leak, "on")
    hass.states.async_set(kitchen, "off")
    entry = await start(hass, watch(leak, kitchen))
    await tick(hass, freezer, 2)
    hass.states.async_remove(leak)
    er.async_get(hass).async_remove(leak)
    await tick(hass, freezer, 30)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    # Choose sensors / Repairs "stop watching": the watch names the kitchen only.
    options = dict(entry.options)
    options["watches"] = [watch(kitchen)]
    hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await tick(hass, freezer, 6)
    assert sent(mock_send_ping)[-1]["status"] == "ok"
    memory = entry.runtime_data.heartbeats.gone.memory
    assert leak not in (memory.alarm.get(WATCH_KEY) or {})


async def test_a_renamed_wet_sensor_keeps_the_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Found under a new id (re-added by its integration): the held alarm follows it."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    new = "binary_sensor.bathroom_leak"
    hass.states.async_remove(leak)
    er.async_get(hass).async_update_entity(leak, new_entity_id=new)
    await hass.async_block_till_done()
    await tick(hass, freezer, 1)
    await hass.async_block_till_done(wait_background_tasks=True)
    memory = entry.runtime_data.heartbeats.gone.memory
    assert new in (memory.alarm.get(WATCH_KEY) or {})
    assert leak not in (memory.alarm.get(WATCH_KEY) or {})
    hass.states.async_set(new, "unknown")
    await tick(hass, freezer, 30)
    last = sent(mock_send_ping)[-1]
    assert (last["status"], last.get("cause", "")) == ("problem", "")


def test_a_severity_change_is_worth_sending_now() -> None:
    """Review nit: only the severity changed (warning → critical): sent at once."""
    from custom_components.watchfor.home import HomeChannel  # noqa: PLC0415
    from custom_components.watchfor.home_report import Check  # noqa: PLC0415

    check = Check(
        key="leak",
        group="safety",
        name="Water leak",
        status="problem",
        severity="warning",
    )
    assert HomeChannel._fingerprint(check) != HomeChannel._fingerprint(
        Check(
            key="leak",
            group="safety",
            name="Water leak",
            status="problem",
            severity="critical",
        )
    )


async def test_the_reason_says_what_it_read(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """QA (safety): "wet when last seen · offline since …", never just "offline"."""
    from homeassistant.setup import async_setup_component  # noqa: PLC0415

    assert await async_setup_component(hass, "binary_sensor", {})
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on", {"device_class": "moisture"})
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    hass.states.async_set(leak, "unavailable", {"device_class": "moisture"})
    await tick(hass, freezer, 3)
    summary = sent(mock_send_ping)[-1]["summary"]
    assert summary.startswith(
        "Water leak detector: wet when last seen · offline since"
    ), summary
    held = _row(entry)["alarm_offline"]
    assert [(r["entity_id"], r["last"]) for r in held] == [(leak, "wet")]


async def test_the_last_reading_in_a_word(hass: HomeAssistant) -> None:
    """Each kind of watch says its reading; a private one says only "alarm"."""
    from homeassistant.core import State  # noqa: PLC0415

    from custom_components.watchfor.watches import (  # noqa: PLC0415
        CustomEvaluator,
        WatchSpec,
    )

    def reading(state: State | None, **spec: Any) -> str:
        evaluator = CustomEvaluator(
            hass, WatchSpec.from_dict(watch("sensor.freezer", **spec))
        )
        return evaluator._last_reading("sensor.freezer", state)[0]

    freezer = State("sensor.freezer", "12.5", {"unit_of_measurement": "°C"})
    assert reading(freezer, condition="above", value="8") == "12.5 °C"
    assert reading(State("sensor.freezer", "3"), condition="below", value="5") == "3"
    fault = State("sensor.freezer", "on", {"status": "fault"})
    assert (
        reading(fault, condition="attribute_is", attribute="status", value="fault")
        == "fault"
    )
    assert reading(State("sensor.freezer", "on"), condition="state_is") == "on"
    assert reading(State("sensor.freezer", "on"), condition="stale") == ""
    # Private: a location, or nothing to read.
    where = State("sensor.freezer", "home", {"latitude": 54.6})
    assert (
        reading(where, condition="attribute_is", attribute="latitude", value="1") == ""
    )
    assert reading(None, condition="state_is") == ""


async def test_a_held_alarm_without_its_word_says_alarm(hass: HomeAssistant) -> None:
    """Kept by an older store (no word): "alarm when last seen", never "OK"."""
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        CustomEvaluator,
        WatchSpec,
    )

    leak = "binary_sensor.bath_leak"
    hass.states.async_set(leak, "unavailable")
    evaluator = CustomEvaluator(hass, WatchSpec.from_dict(watch(leak)))
    await evaluator.async_start(lambda: None)
    evaluator.alarm = {leak: (dt_util.utcnow(), "Bath leak: on", "", {})}
    result = evaluator.evaluate(dt_util.utcnow())
    assert result.ok is False
    assert "alarm when last seen · offline since" in result.reason
    assert evaluator.last_word(leak) == ""
    assert evaluator.last_word("binary_sensor.other") == ""
    evaluator.stop()


async def test_a_non_number_keeps_a_temperature_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Review: "error" from a freezer's sensor is no reading; the alarm stands."""
    temp = "sensor.garage_freezer_temperature"
    hass.states.async_set(temp, "-2", {"unit_of_measurement": "°C"})
    await start(hass, watch(temp, condition="above", value="-10"))
    await tick(hass, freezer, 2)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    hass.states.async_set(temp, "error", {"unit_of_measurement": "°C"})
    for minutes in (2, 30):
        await tick(hass, freezer, minutes)
        last = sent(mock_send_ping)[-1]
        assert (last["status"], last.get("cause", "")) == ("problem", "")
        assert "-2 °C when last seen" in last["summary"], last["summary"]
    # A real number again, cold enough: OK.
    hass.states.async_set(temp, "-18", {"unit_of_measurement": "°C"})
    await tick(hass, freezer, 6)
    assert sent(mock_send_ping)[-1]["status"] == "ok"


async def test_a_hold_is_written_at_once(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Review: a hold that begins or ends is on disk at once (a crash keeps it)."""
    since = dt_util.parse_datetime("2026-12-19T03:01:00+00:00")
    assert since is not None
    key = "watchfor.e9.sensors"
    memory = SensorMemory(hass, "e9")
    memory.set_alarm(WATCH_KEY, {"binary_sensor.leak": (since, "Leak: wet", "wet", {})})
    await hass.async_block_till_done()
    assert hass_storage[key]["data"]["alarm"][WATCH_KEY]["binary_sensor.leak"][
        "text"
    ] == ("Leak: wet")
    # Only its words change: the batch (not at once).
    memory.set_alarm(
        WATCH_KEY, {"binary_sensor.leak": (since, "Leak: wet!", "wet", {})}
    )
    await hass.async_block_till_done()
    assert hass_storage[key]["data"]["alarm"][WATCH_KEY]["binary_sensor.leak"][
        "text"
    ] == ("Leak: wet")
    # It ends: at once (and the batch is not needed any more).
    memory.set_alarm(WATCH_KEY, {})
    await hass.async_block_till_done()
    assert WATCH_KEY not in hass_storage[key]["data"]["alarm"]
    # In memory only (no entry): nothing to write.
    SensorMemory(hass, None).save_now()
