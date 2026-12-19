"""0.7 QA (stage containers): a sensor that can't report is never the alarm.

- Past the grace, a watch whose sensors can't report can't check: WatchFor
  is told "unknown, sensors unavailable" with "<sensor> offline", never a
  failure under the alarm's own rule ("Water leak", critical).
- A sensor already offline before a restart is "can't check" at once (its
  clock is kept across restarts); the start never hides it. One that was
  fine before the restart is held as before.
- A fresh install with sensors unavailable for a while: can't check at once.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.watchfor import describe
from custom_components.watchfor.api import Incident
from custom_components.watchfor.api.models import home_check_of_metric
from custom_components.watchfor.const import CONF_HOME, DOMAIN
from custom_components.watchfor.home import _Track
from custom_components.watchfor.home_report import STATUS_OK, STATUS_PROBLEM, Check
from custom_components.watchfor.websocket import build_payload, home_health_only

from .conftest import (
    SERVER,
    MockClient,
    incident_payload,
    make_config_entry,
    make_summary,
    setup_entry,
)
from .test_v050_gone import WATCH_ID, WATCH_KEY, sent, start, tick, watch
from .test_v050_sensors import zha_leak
from .test_v070_cant_check import facts

OTHER_KEY = f"{WATCH_KEY}b"


async def test_past_the_grace_it_can_t_check_never_the_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Before the grace: unknown (held). Past it: "sensors gone", never the alarm."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "off")
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 10)
    # Before the grace: what WatchFor was told last stands (a sensor that drops
    # out a minute is no news); the card already lists it ("can't check").
    got = facts(entry)
    assert got["state"] == "ok"
    assert [r["entity_id"] for r in got["cant_check"]] == [leak]
    assert all(c["status"] != "problem" for c in sent(mock_send_ping))
    await tick(hass, freezer, 10)
    # Past it: "can't check" on the card (never "failing", never the alarm)…
    runner = entry.runtime_data.heartbeats.runners[WATCH_KEY]
    assert runner.state == "failing"
    got = facts(entry)
    assert (got["state"], got["pending"]) == ("unknown", "sensors_unavailable")
    assert [r["entity_id"] for r in got["cant_check"]] == [leak]
    checks = sent(mock_send_ping)
    assert checks[-1]["status"] == "problem"
    assert checks[-1]["cause"] == "sensors_gone"
    # The gone rule's hint, never the watch's own ("critical").
    assert checks[-1]["severity"] == "warning"
    assert checks[-1]["summary"].startswith("Water leak detector offline")
    assert all(
        c.get("cause") == "sensors_gone" for c in checks if c["status"] == "problem"
    )
    # Its own problem sensor can't tell (never "on" as if the alarm went off).
    sensor = er.async_get(hass).async_get_entity_id(
        "binary_sensor",
        DOMAIN,
        f"{entry.runtime_data.organization_id}_watch_{WATCH_KEY}",
    )
    assert sensor is not None
    state = hass.states.get(sensor)
    assert state is not None
    assert state.state == "unknown"
    # Back: OK, as before.
    hass.states.async_set(leak, "off")
    await tick(hass, freezer, 1)
    assert facts(entry)["state"] == "ok"
    await tick(hass, freezer, 5)
    assert sent(mock_send_ping)[-1]["status"] == "ok"


async def test_offline_before_a_restart_can_t_check_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The start's grace holds only sensors that were fine before it."""
    leak = zha_leak(hass)
    fine = zha_leak(hass, "00:11:22:33:44:55:66:77", "Kitchen leak")
    hass.states.async_set(leak, "unavailable")
    hass.states.async_set(fine, "off")
    entry = await start(
        hass, watch(leak), watch(fine, id=f"{WATCH_ID}b", name="Kitchen leak")
    )
    await tick(hass, freezer, 60)
    went = facts(entry)["cant_check"][0]["since"]
    # WatchFor was told "sensors gone" for it before the restart (one episode).
    assert sent(mock_send_ping)[-1]["cause"] == "sensors_gone"
    episode = entry.runtime_data.heartbeats.home._tracks[WATCH_KEY].problem_since
    assert episode is not None
    told = len(sent(mock_send_ping))

    # A restart: every sensor comes back "unavailable" for a moment, with a
    # fresh last change (what a restart restores); Home Assistant starts.
    hass.set_state(CoreState.starting)
    for entity_id in (leak, fine):
        hass.states.async_remove(entity_id)
        hass.states.async_set(entity_id, "unavailable")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    # Started: the first round (the start's grace for sensors runs now).
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    got: dict[str, Any] = facts(entry)
    # Offline for an hour before: can't check at once, since when it went.
    assert (got["state"], got["pending"]) == ("unknown", "sensors_unavailable")
    assert [(r["entity_id"], r["since"]) for r in got["cant_check"]] == [(leak, went)]
    # Fine before the restart: held (not listed) during the start's grace.
    assert facts(entry, OTHER_KEY)["cant_check"] == []
    # WatchFor: never an "OK" for it, the same episode (no new incident).
    await tick(hass, freezer, 1)
    home = entry.runtime_data.heartbeats.home
    track = home._tracks[WATCH_KEY]
    assert (track.status, track.problem_since) == ("problem", episode)
    after = sent(mock_send_ping)[told:]
    assert after
    assert all(c["status"] != "ok" for c in after)
    assert after[-1]["cause"] == "sensors_gone"


async def test_a_fresh_install_with_sensors_unavailable_for_a_while(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Set up while they've been unavailable 20 minutes: can't check at once."""
    leak = zha_leak(hass)
    hass.states.async_set(leak, "unavailable")
    await tick(hass, freezer, 20)
    entry = await start(hass, watch(leak))
    got = facts(entry)
    assert (got["state"], got["pending"]) == ("unknown", "sensors_unavailable")
    assert [r["entity_id"] for r in got["cant_check"]] == [leak]


async def test_waiting_for_a_slot_says_where_to_free_one(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """The card's links while the home waits: built on this entry's server."""
    entry = await setup_entry(hass, make_config_entry())
    home = entry.runtime_data.heartbeats.home
    facts_now = home.facts()
    assert facts_now is not None
    assert "slots_url" not in facts_now
    hass.config_entries.async_update_entry(
        entry,
        data={
            **entry.data,
            CONF_HOME: {**entry.data[CONF_HOME], "state": "waiting_for_slot"},
        },
    )
    facts_now = home.facts()
    assert facts_now is not None
    assert facts_now["state"] == "waiting_for_slot"
    assert facts_now["slots_url"] == f"{SERVER}/dashboard/organization/homes"
    assert facts_now["plans_url"] == f"{SERVER}/pricing"
    # Who may not see WatchFor's links doesn't get these either.
    hidden = home_health_only(build_payload(hass, None)["entries"][0])["home"]
    assert (hidden["slots_url"], hidden["plans_url"], hidden["url"]) == (
        None,
        None,
        None,
    )
    assert hidden["state"] == "waiting_for_slot"


async def test_no_false_recovery_while_home_assistant_starts(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """QA 2: never "OK" during the start's hold after a problem; every check.

    A Zigbee bridge still down reads as fine within its grace after a start:
    that "OK" resolved the incident, which reopened minutes later (every
    restart). Now WatchFor hears "starting, until <end of the hold>".
    """
    entry = await setup_entry(hass, make_config_entry())
    manager = entry.runtime_data.heartbeats
    home = manager.home
    now = dt_util.utcnow()
    key = next(iter(home._defs()))  # any check: the rule is for every one
    base = Check(
        key=key, group="system", name="Check", status=STATUS_OK, origin="preset"
    )
    home._tracks[key] = _Track(status=STATUS_PROBLEM, since=now - timedelta(hours=1))
    manager.booted_at = now - timedelta(minutes=1)  # set up while HA started
    until = manager.booted_at + manager.restart_grace
    home.observe_check(base, now)
    held = home._latest[key]
    assert (held.status, held.pending, held.pending_until) == (
        "unknown",
        "starting",
        until,
    )
    assert home._tracks[key].status == STATUS_PROBLEM  # never resolved
    # A problem during the hold is said as it is.
    home.observe_check(replace(base, status=STATUS_PROBLEM, summary="down"), now)
    assert home._latest[key].status == STATUS_PROBLEM
    # After the hold: the verdict as it is (a recovery now is real).
    home.observe_check(base, until + timedelta(seconds=1))
    assert home._latest[key].status == STATUS_OK
    # Fine before the restart: OK at once (no news for WatchFor).
    other = f"{key}_x"
    home._tracks[other] = _Track(status=STATUS_OK)
    home.observe_check(replace(base, key=other), now)
    assert home._latest[other].status == STATUS_OK


async def test_starting_checks_say_until_when(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """QA 2: a check not judged yet while HA starts says until when (device health too)."""
    entry = await setup_entry(hass, make_config_entry())
    manager = entry.runtime_data.heartbeats
    home = manager.home
    now = dt_util.utcnow()
    manager.booted_at = now - timedelta(minutes=2)
    until = manager.booted_at + manager.restart_grace
    home._latest.clear()
    checks = home.current_checks(now)
    assert checks
    assert all(
        (c.pending, c.pending_until) == ("starting", until)
        for c in checks
        if c.status == "unknown"
    )
    # A verdict of "starting" without a time gets the hold's end.
    first = checks[0]
    home.observe_check(
        replace(first, status="unknown", pending="starting", pending_until=None), now
    )
    assert home._latest[first.key].pending_until == until
    # Once the hold is over: no time any more (nothing is held).
    assert home._held_at_start(replace(first, pending_until=None), until) == replace(
        first, pending_until=None
    )


def test_a_rule_says_its_check_by_key() -> None:
    """QA 3: WatchFor's rule metric names the home check (any language)."""
    assert home_check_of_metric("metrics['home.check.water_leak.problem']") == (
        "water_leak",
        "problem",
    )
    assert home_check_of_metric('metrics["home.check.zigbee.gone"]') == (
        "zigbee",
        "gone",
    )
    assert home_check_of_metric("home.check.devices_offline.problem") == (
        "devices_offline",
        "problem",
    )
    assert home_check_of_metric("metrics['heartbeat.missed']") == ("alive", "liveness")
    assert home_check_of_metric("metrics['home.reports.stale']") == ("alive", "stale")
    assert home_check_of_metric("metrics['http.status_code']") == (None, None)
    assert home_check_of_metric(None) == (None, None)


async def test_lithuanian_titles_and_keys(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """QA 3: matched by key; titled with the check's name here, never the rule's."""
    hass.config.language = "lt"
    entry = await setup_entry(hass, make_config_entry())
    home = entry.runtime_data.heartbeats.home
    raw = incident_payload(401, monitor_id=home.monitor_id, monitor_name="Namai")
    listed = [
        Incident.from_api(
            {
                **raw,
                # Named in English the day it was made; the key never changes.
                "rule": {
                    "name": "Devices offline",
                    "metric": "metrics['home.check.devices_offline.problem']",
                },
            }
        ),
        Incident.from_api(
            {
                **incident_payload(
                    402, monitor_id=home.monitor_id, monitor_name="Namai"
                ),
                "rule": {
                    "name": "Devices offline: sensors gone",
                    "metric": "metrics['home.check.devices_offline.gone']",
                },
            }
        ),
    ]

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        return [i for i in listed if i.status == kwargs.get("status")]

    mock_client.list_incidents.side_effect = list_incidents
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 2, "firing_critical": 2, "started_24h": 2}
    )
    await entry.runtime_data.coordinator.async_refresh()
    payload = build_payload(hass, None)["entries"][0]
    local = describe.text("lt", "check_devices_offline")
    by_id = {i["id"]: i for i in payload["incidents"]}
    assert by_id[401]["check_key"] == "devices_offline"
    assert by_id[401]["title"] == f"Namai: {local}"
    assert (
        by_id[402]["title"] == f"Namai: {describe.text('lt', 'rule_gone', name=local)}"
    )
    dh = next(w for w in payload["watches"] if w["id"] == "device_health")
    assert "devices_offline" in dh["check_keys"]
    alive = next(w for w in payload["watches"] if w["id"] == "alive")
    assert alive["check_keys"] == ["alive"]
    # A watch's check: its name as shown here (in Lithuanian).
    keys = home.check_keys()
    runner_key, check_keys = next(
        (k, v)
        for k, v in keys.items()
        if k in entry.runtime_data.heartbeats.runners
        and k not in ("alive", "device_health")
    )
    runner = entry.runtime_data.heartbeats.runners[runner_key]
    assert home.local_rule_name(check_keys[0], "problem") == runner.name
    # A check whose watch isn't running (turned off): the rule's own words.
    entry.runtime_data.heartbeats.runners.pop(runner_key)
    assert home.local_rule_name(check_keys[0], "problem") is None
    # Not this home's check (or no key): the rule's own words.
    assert home.local_rule_name("nope", "problem") is None
    assert home.local_rule_name("alive", "liveness") is None
