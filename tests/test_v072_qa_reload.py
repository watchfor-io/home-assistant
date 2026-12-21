"""0.7.2 QA (qa71b, e9cd95b): a reload never turns "can't check" into an alarm.

QA P1: the bridge away, nothing reporting it (Device health off, the Zigbee
watch off or leaving the bridge out); after 15 minutes the watches can't
check and WatchFor has its "sensors gone" incidents. Then an option saved
(the integration reloads): the watches said "Can't report right now" again
(the sensors' 15 minutes started over) and that undecided verdict went to
WatchFor as the watch's own problem at its own severity: critical "Water
leak" incidents opened, the "sensors gone" ones closed in the same second.

Now both halves hold:
- each sensor's clock goes on through a reload or a restart, also its own
  15 minutes after its coordinator came back;
- an undecided verdict after a problem repeats that problem as WatchFor was
  told it: its words, its rule ("sensors gone") and its severity.
"""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_COORDINATORS_EXCLUDED, CONF_PRESETS
from custom_components.watchfor.watches import CustomEvaluator

from .conftest import NOW, MockClient
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at
from .test_v072_zigbee_hold import (
    KEYS,
    LEAK,
    RUNNERS,
    away,
    checks,
    hold_entry,
    online,
    row,
    sensors,
)
from .test_zigbee import BRIDGE_ENTITY, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]

GONE = ("problem", "sensors_gone", "warning")
CAUSE = "Zigbee2MQTT isn't running (1 can't report)"


def said(check: dict[str, Any]) -> tuple[str, str, str]:
    """What WatchFor is told: the status, the rule and the severity."""
    return (check["status"], check.get("cause") or "", check.get("severity") or "")


async def reload_with(
    hass: HomeAssistant, entry: MockConfigEntry, **changes: Any
) -> None:
    """Options saved: the integration reloads."""
    options = dict(entry.options)
    options.update(changes)
    hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


def gone_all_along(docs: list[dict[str, dict[str, Any]]]) -> None:
    """Every report after the reload: still "sensors gone", never the alarm."""
    assert docs
    for doc in docs:
        for key, check in doc.items():
            assert said(check) == GONE, (key, check)
            assert check["summary"].endswith(CAUSE), check


async def can_not_check(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    leak: str,
    fridge: str,
    z2m: SimpleZ2M,
) -> None:
    """The bridge away at 12:02, nothing reporting it: can't check after 15 minutes."""
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    for minutes in (3, 10, 18, 25):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    last = checks(ping)[-1]
    for key in KEYS:
        assert said(last[key]) == GONE


async def test_a_reload_while_it_cant_check_keeps_sensors_gone(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """QA's sequence: the Zigbee watch leaves the bridge out, Device health off, a reload."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    entry = hold_entry(
        mock_client,
        leak,
        fridge,
        {"alive": True, "zigbee": True},
        **{CONF_COORDINATORS_EXCLUDED: [f"z2m:{z2m.bridge.id}"]},
    )
    manager = await start(hass, freezer, entry)
    await can_not_check(hass, entry, home_ping, freezer, leak, fridge, z2m)
    count = len(sent(home_ping))
    await reload_with(hass, manager.entry, show_hosts=False)
    for minutes in (26, 27, 30, 45):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
        for key in KEYS:
            card = row(entry, key)
            assert not card["reason"].startswith("Can't report right now"), card
            evaluator = entry.runtime_data.heartbeats.runners[RUNNERS[key]].evaluator
            assert isinstance(evaluator, CustomEvaluator)
            assert set(evaluator.unavailable_since.values()) == {
                NOW + timedelta(minutes=2)
            }
    gone_all_along(checks(home_ping, count))
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_hold_turned_on_then_off_by_reloads_counts_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Mid-outage the Zigbee watch is turned on (held), then leaves the bridge out: gone at once."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass, freezer, hold_entry(mock_client, leak, fridge, {"alive": True})
    )
    entry = manager.entry
    await can_not_check(hass, entry, home_ping, freezer, leak, fridge, z2m)
    await reload_with(hass, entry, **{CONF_PRESETS: {"alive": True, "zigbee": True}})
    for minutes in (30, 37):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    assert all(row(entry, k).get("zigbee_held") for k in KEYS)
    count = len(sent(home_ping))
    await reload_with(
        hass, entry, **{CONF_COORDINATORS_EXCLUDED: [f"z2m:{z2m.bridge.id}"]}
    )
    for minutes in (38, 39, 41):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
        for key in KEYS:
            card = row(entry, key)
            assert not card["reason"].startswith("Can't report right now"), card
    gone_all_along(checks(home_ping, count))
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_reload_keeps_a_sensors_own_grace(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """The bridge back, the leak sensor still unavailable: its 15 minutes go on through a reload."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(hass, freezer, hold_entry(mock_client, leak, fridge))
    entry = manager.entry
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    for minutes in (3, 30):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    back = NOW + timedelta(minutes=40)
    freezer.move_to(back)
    hass.states.async_set(BRIDGE_ENTITY, "on")
    hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})
    await at(hass, freezer, back + timedelta(minutes=1))
    assert row(entry, LEAK)["reason"].startswith("Can't report right now (1)")
    count = len(sent(home_ping))
    # Its own 15 minutes from when the bridge was seen back.
    fresh = back + timedelta(minutes=1)
    # Kept with the sensors' memory (a restart reads it too).
    memory = manager.gone.memory
    assert memory.fresh["watch_leak1"] == {leak: fresh.isoformat()}
    assert memory._data()["fresh"] == memory.fresh
    await reload_with(hass, entry, show_hosts=False)
    evaluator = entry.runtime_data.heartbeats.runners["watch_leak1"].evaluator
    assert isinstance(evaluator, CustomEvaluator)
    assert evaluator.fresh_after == {leak: fresh}
    # Neither counted at once (from when it went) nor started again.
    for minutes in (6, 15):
        await at(hass, freezer, back + timedelta(minutes=minutes))
        assert row(entry, LEAK)["reason"].startswith("Can't report right now (1)")
    assert {said(d[LEAK]) for d in checks(home_ping, count)} == {("ok", "", "")}
    await at(hass, freezer, back + timedelta(minutes=17))
    assert said(checks(home_ping, count)[-1][LEAK]) == GONE
    # It reports again: its own grace is forgotten, in the memory too.
    hass.states.async_set(leak, "off", {"device_class": "moisture"})
    await at(hass, freezer, back + timedelta(minutes=18))
    assert checks(home_ping, count)[-1][LEAK]["status"] == "ok"
    assert "watch_leak1" not in memory.fresh
    await hass.config_entries.async_unload(entry.entry_id)


async def test_an_undecided_verdict_repeats_the_last_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Can't check, then undecided (a planned outage): "sensors gone" stands, never the alarm."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass, freezer, hold_entry(mock_client, leak, fridge, {"alive": True})
    )
    entry = manager.entry
    await can_not_check(hass, entry, home_ping, freezer, leak, fridge, z2m)
    before = checks(home_ping)[-1]
    count = len(sent(home_ping))
    manager.plan_quiet(NOW + timedelta(minutes=60))
    await at(hass, freezer, NOW + timedelta(minutes=26))
    for key in KEYS:
        result = manager.runners[RUNNERS[key]].result
        assert result is not None
        assert (result.ok, result.hold) == (None, True)
    # After a restart only the track is kept: its words, rule and severity.
    home = manager.home
    for key in KEYS:
        home._latest.pop(key)
    await at(hass, freezer, NOW + timedelta(minutes=27))
    docs = checks(home_ping, count)
    gone_all_along(docs)
    for key in KEYS:
        assert docs[-1][key]["summary"] == before[key]["summary"]
    await hass.config_entries.async_unload(entry.entry_id)


# ------------------------------------------------- QA P3: words and honesty


async def test_leaving_out_every_coordinator_is_no_failure(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """The Zigbee watch leaves the only bridge out: "No coordinator selected", OK to WatchFor."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    entry = hold_entry(
        mock_client,
        leak,
        fridge,
        {"alive": True, "zigbee": True},
        **{CONF_COORDINATORS_EXCLUDED: [f"z2m:{z2m.bridge.id}"]},
    )
    manager = await start(hass, freezer, entry)
    await can_not_check(hass, entry, home_ping, freezer, leak, fridge, z2m)
    zigbee = next(r for r in manager.watches_payload() if r["id"] == "zigbee")
    assert (zigbee["state"], zigbee["pending"]) == ("unknown", "none_selected")
    assert zigbee["reason"] == "No Zigbee coordinator selected in this watch"
    for body, _ in sent(home_ping):
        check = next(c for c in json.loads(body)["checks"] if c["key"] == "zigbee")
        assert check["status"] == "ok", check
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_sensor_its_integration_keeps_quiet_names_it(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Nothing holds it: the card names Zigbee2MQTT as the cause (no "Replace…" there)."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass, freezer, hold_entry(mock_client, leak, fridge, {"alive": True})
    )
    entry = manager.entry
    await can_not_check(hass, entry, home_ping, freezer, leak, fridge, z2m)
    card = row(entry, LEAK)
    assert [(c["name"], c.get("cause")) for c in card["cant_check"]] == [
        ("Front door", "Zigbee2MQTT")
    ]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_hold_turned_on_mid_outage_keeps_the_incident_until_back(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Can't check, then the Zigbee watch turned on: not checked, WatchFor still told "sensors gone", OK once back.

    Never the watch's alarm, never OK while held: the "sensors gone" incident
    stays open until the bridge is back and each sensor reads fine. 0.7.3:
    "sensors gone" is said again while held (0.7.2 said "unknown", and
    WatchFor's home page showed that beside the open incident).
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass, freezer, hold_entry(mock_client, leak, fridge, {"alive": True})
    )
    entry = manager.entry
    await can_not_check(hass, entry, home_ping, freezer, leak, fridge, z2m)
    count = len(sent(home_ping))
    await reload_with(hass, entry, **{CONF_PRESETS: {"alive": True, "zigbee": True}})
    for minutes in (30, 37, 60, 120):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    held = checks(home_ping, count)
    assert held
    for check in held:
        for key in KEYS:
            assert said(check[key]) == GONE, check[key]
            assert check[key]["summary"].endswith(CAUSE), check[key]
            assert check[key].get("pending") is None
    # The card says it is held ("Not checked").
    assert {row(entry, k)["pending"] for k in KEYS} == {"zigbee_away"}
    # 0.7.2 QA: of how many in all (the card: "Not checked: 1 of 1 (…)").
    for key in KEYS:
        assert (
            row(entry, key)["zigbee_held"][0]["count"],
            row(entry, key)["zigbee_total"],
        ) == (1, 1)
    online(hass, z2m, leak, fridge)
    for minutes in (121, 125, 140):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    assert {
        k: v["status"] for k, v in checks(home_ping)[-1].items() if k in KEYS
    } == dict.fromkeys(KEYS, "ok")
    await hass.config_entries.async_unload(entry.entry_id)


def zigbee_checks(ping: AsyncMock, since: int = 0) -> list[dict[str, Any]]:
    """The Zigbee coordinator watch's check in each report."""
    return [
        c
        for body, _ in sent(ping)[since:]
        for c in json.loads(body)["checks"]
        if c["key"] == "zigbee"
    ]


async def test_leaving_out_every_coordinator_closes_its_incident(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """QA on the stage copy: the bridge offline (incident open), then every coordinator unticked: WatchFor hears OK.

    WatchFor closes the incident on that report; it never stays open titled
    "Zigbee2MQTT Bridge offline (since …)".
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass,
        freezer,
        hold_entry(mock_client, leak, fridge, {"alive": True, "zigbee": True}),
    )
    entry = manager.entry
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    for minutes in (3, 10, 18):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    firing = zigbee_checks(home_ping)[-1]
    assert firing["status"] == "problem", firing
    assert firing["summary"].startswith("Zigbee2MQTT Bridge"), firing
    count = len(sent(home_ping))
    await reload_with(
        hass, entry, **{CONF_COORDINATORS_EXCLUDED: [f"z2m:{z2m.bridge.id}"]}
    )
    for minutes in (19, 21):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    after = zigbee_checks(home_ping, count)
    assert after, "a report after the change"
    assert {c["status"] for c in after} == {"ok"}, after
    zigbee = next(
        r
        for r in entry.runtime_data.heartbeats.watches_payload()
        if r["id"] == "zigbee"
    )
    assert (zigbee["pending"], zigbee["reason"]) == (
        "none_selected",
        "No Zigbee coordinator selected in this watch",
    )
    # The bridge back changes nothing: still OK.
    online(hass, z2m, leak, fridge)
    await at(hass, freezer, NOW + timedelta(minutes=25))
    assert zigbee_checks(home_ping)[-1]["status"] == "ok"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_zigbee_outage_reads_watchfor_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """0.7.2 QA final: the bridge offline past its grace (WatchFor opens the incident): read WatchFor again soon.

    "Checking … waiting 2 min" on the card, then failing: one read about
    25 s after WatchFor is told, never only the next poll.
    """
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass,
        freezer,
        hold_entry(mock_client, leak, fridge, {"alive": True, "zigbee": True}),
    )
    entry = manager.entry
    refresh = AsyncMock()
    entry.runtime_data.coordinator.async_request_refresh = refresh
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    minute = 2
    while not any(c["status"] == "problem" for c in zigbee_checks(home_ping)):
        minute += 1
        assert minute < 30
        await at(hass, freezer, NOW + timedelta(minutes=minute))
    told = refresh.await_count
    await at(hass, freezer, NOW + timedelta(minutes=minute, seconds=30))
    assert refresh.await_count == told + 1
    await hass.config_entries.async_unload(entry.entry_id)
