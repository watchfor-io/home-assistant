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
        assert "— offline since" in last["summary"], last["summary"]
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
    assert "— offline since" in held[-1]["summary"]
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
    memory.set_alarm(WATCH_KEY, {"binary_sensor.leak": (since, "Leak: wet")})
    assert memory._data()["alarm"] == {
        WATCH_KEY: {
            "binary_sensor.leak": {
                "since": "2026-12-19T03:01:00+00:00",
                "text": "Leak: wet",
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
    assert again.alarm_facts(WATCH_KEY) == {"binary_sensor.leak": (since, "Leak: wet")}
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
