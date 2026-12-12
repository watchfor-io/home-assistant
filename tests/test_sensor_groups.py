"""Sensor groups (0.4.0): capability negotiation and the values sender.

Home Assistant sends ``watchfor.report/v2`` only to a monitor whose
``sensor_groups.enabled`` WatchFor advertises; everything else keeps the v1
reports exactly as before.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
import logging
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from jsonschema import Draft202012Validator
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.api import (
    SensorGroups,
    WatchForConnectionError,
    WatchForError,
    WatchForNotFoundError,
    WatchForRateLimitError,
)
from custom_components.watchfor.const import (
    CONF_SENSOR_GROUPS,
    CONF_SENSOR_KEY_SALT,
    DOMAIN,
)
from custom_components.watchfor.diagnostics import async_get_config_entry_diagnostics
from custom_components.watchfor.heartbeats import HeartbeatManager, Runner
from custom_components.watchfor.sensor_groups import (
    Capabilities,
    ValuesSender,
    refused_backoff,
    snapshot_interval,
    timestamp,
)
from custom_components.watchfor.values import MAX_CHUNK_BYTES
from custom_components.watchfor.watches import CustomEvaluator

from .conftest import (
    NOW,
    PING_BASE,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_values import REPORT

SCHEMA = Draft202012Validator(json.loads((REPORT / "schema.json").read_text()))
NO_PRESETS = {
    "alive": False,
    "backups": False,
    "device_health": False,
    "system_health": False,
}
LEAK = "binary_sensor.kitchen_leak"
BATTERY = "sensor.lock_battery"
MOTION = "binary_sensor.hall_motion"
FREEZER = "sensor.freezer"
DOOR = "binary_sensor.front_door"
SENSORS = [LEAK, BATTERY, MOTION, FREEZER, DOOR]
HOME_WATCH = {
    "id": "home1",
    "name": "Home sensors",
    "target": {"entity_id": SENSORS},
    "condition": "unavailable",
    "severity": "warning",
}
KEY = "watch_home1"
MONITOR = "hb_home"
URL = f"{PING_BASE}home-secret"
REF = {"monitor_id": MONITOR, "ping_url": URL, "name": "Home · Home sensors"}
LIGHT_WATCH = {
    "id": "light1",
    "name": "Hall light",
    "target": {"entity_id": ["light.hall"]},
    "condition": "unavailable",
}
LIGHT_REF = {
    "monitor_id": "hb_light",
    "ping_url": f"{PING_BASE}light-secret",
    "name": "Home · Hall light",
}


def groups(
    *, enabled: bool = True, interval: int | None = 300, cap: int | None = None
) -> SensorGroups:
    return SensorGroups(
        enabled=enabled,
        report_schema="watchfor.report/v2",
        min_interval_seconds=interval,
        max_sensors=cap,
        rule_set_id="builtin",
        rule_set_name="WatchFor defaults",
    )


async def advance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float
) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def calls(ping: AsyncMock) -> list[tuple[str, str, Any]]:
    """(url, signal, parsed body) of every ping."""
    out = []
    for call in ping.await_args_list:
        raw = call.args[3]
        out.append((call.args[1], call.args[2], json.loads(raw) if raw else None))
    return out


def values(ping: AsyncMock) -> list[dict[str, Any]]:
    """Every v2 body sent, checked against the sender contract."""
    found = []
    for call in ping.await_args_list:
        raw = call.args[3]
        if not raw or '"watchfor.report/v2"' not in raw:
            continue
        assert call.args[1] == URL
        assert call.args[2] == "success"
        assert call.kwargs["content_type"] == "application/json"
        assert len(raw.encode()) <= MAX_CHUNK_BYTES
        data = json.loads(raw)
        assert not [e.message for e in SCHEMA.iter_errors(data)]
        found.append(data)
    return found


def v1(ping: AsyncMock, url: str = URL) -> list[tuple[str, dict[str, Any]]]:
    return [
        (signal, body)
        for u, signal, body in calls(ping)
        if u == url and body and body.get("schema") == "watchfor.report/v1"
    ]


def set_home_states(hass: HomeAssistant) -> None:
    hass.states.async_set(
        LEAK, "off", {"device_class": "moisture", "friendly_name": "Kitchen leak"}
    )
    hass.states.async_set(
        BATTERY,
        "80",
        {
            "device_class": "battery",
            "unit_of_measurement": "%",
            "friendly_name": "Lock",
        },
    )
    hass.states.async_set(
        MOTION, "off", {"device_class": "motion", "friendly_name": "Hall motion"}
    )
    hass.states.async_set(
        FREEZER,
        "-18",
        {"device_class": "temperature", "unit_of_measurement": "°C"},
    )
    hass.states.async_set(
        DOOR, "off", {"device_class": "door", "friendly_name": "Door"}
    )
    hass.states.async_set("person.anna", "home")
    hass.states.async_set("light.hall", "on")


class Server:
    """What WatchFor answers per monitor (or raises)."""

    def __init__(self, mock_client: MockClient) -> None:
        self.answers: dict[str, Any] = {}
        self.mock = mock_client.get_sensor_groups

        async def answer(monitor_id: str) -> SensorGroups | None:
            value = self.answers.get(monitor_id)
            if isinstance(value, Exception):
                raise value
            return value

        self.mock.side_effect = answer


@pytest.fixture
def server(mock_client: MockClient) -> Server:
    return Server(mock_client)


async def start(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    *,
    data: dict[str, Any] | None = None,
    watches: list[dict[str, Any]] | None = None,
    heartbeats: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    freezer.move_to(NOW)
    hass.config.location_name = "Home"
    set_home_states(hass)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=heartbeats or {KEY: dict(REF)}, **(data or {})),
            options=entry_options(
                presets=NO_PRESETS, watches=watches or [HOME_WATCH], **(options or {})
            ),
        ),
    )
    # One turn of the clock: a snapshot due "now" goes out.
    await advance(hass, freezer, 0)
    return entry


def manager(entry: MockConfigEntry) -> HeartbeatManager:
    heartbeats: HeartbeatManager = entry.runtime_data.heartbeats
    return heartbeats


def runner(entry: MockConfigEntry, key: str = KEY) -> Runner:
    return manager(entry).runners[key]


def sender(entry: MockConfigEntry) -> ValuesSender:
    found = runner(entry).values
    assert found is not None
    return found


# ------------------------------------------------------ negotiation (v1 side)


async def test_not_offered_keeps_v1_and_says_values_capable(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """An organization without sensor groups: v1 as before, plus two fields."""
    entry = await start(
        hass,
        freezer,
        watches=[HOME_WATCH, LIGHT_WATCH],
        heartbeats={KEY: dict(REF), "watch_light1": dict(LIGHT_REF)},
    )
    assert values(mock_send_ping) == []
    [(signal, body)] = v1(mock_send_ping)
    assert signal == "success"
    instance = manager(entry).instance
    assert len(instance) == 8
    assert body["source"]["instance"] == instance
    assert body["source"]["values_capable"] is True
    # A watch with nothing it could send says so.
    [(_, light)] = v1(mock_send_ping, LIGHT_REF["ping_url"])
    assert light["source"]["values_capable"] is False
    # Both custom watches asked once, then one probe every 15 minutes.
    assert server.mock.await_count == 2
    for _ in range(14):
        await advance(hass, freezer, 60)
    assert server.mock.await_count == 2
    await advance(hass, freezer, 60)
    assert server.mock.await_count == 3
    # The salt was made once and kept.
    salt = entry.data[CONF_SENSOR_KEY_SALT]
    assert len(salt) == 32
    assert manager(entry).sensor_salt == salt
    assert entry.data.get(CONF_SENSOR_GROUPS, {}) == {}
    facts = manager(entry).watches_payload()
    assert all(w["sensor_groups"] is None for w in facts)


async def test_switch_to_values_and_back(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """On → v2 snapshot and no v1; off → v1 again within one poll."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    assert v1(mock_send_ping) == []
    [snap] = values(mock_send_ping)
    assert snap["mode"] == "values"
    assert snap["summary"] == "Home · 5 sensors · values"
    assert snap["source"]["kind"] == "home-assistant"
    assert snap["batch"]["parts"] == 1
    assert snap["interval"] == 300
    items = {i["id"]: i for i in snap["items"]}
    assert set(items) == set(SENSORS)
    # Safety first, then batteries, then the rest (by entity id).
    assert [i["id"] for i in snap["items"]] == [LEAK, BATTERY, DOOR, MOTION, FREEZER]
    assert items[MOTION] == {
        "key": items[MOTION]["key"],
        "key_src": "entity_id",
        "id": MOTION,
        "name": "Hall motion",
        "domain": "binary_sensor",
        "class": "motion",
        "available": True,
        "scope": "availability",
    }
    assert items[FREEZER]["value"] == -18
    assert items[BATTERY]["unit"] == "%"
    # Remembered for the next start.
    assert entry.data[CONF_SENSOR_GROUPS] == {MONITOR: groups().as_dict()}
    payload = manager(entry).watches_payload()[0]["sensor_groups"]
    assert payload["state"] == "active"
    assert payload["count"] == 5
    assert payload["interval_s"] == 300
    assert payload["rule_set"] == "WatchFor defaults"
    assert payload["url"] == (
        "https://watchfor.io/dashboard/organization/monitors/hb_home?tab=alerting"
    )
    assert {"entity_id": MOTION, "name": "Hall motion", "online_only": True} in payload[
        "sensors"
    ]
    assert payload["last_values_at"] is not None
    # The local evaluation goes on (entity, card), but no v1 report.
    hass.states.async_set(LEAK, "unavailable", {"device_class": "moisture"})
    await advance(hass, freezer, 5)
    assert v1(mock_send_ping) == []
    assert runner(entry).state == "failing"

    # Snapshots every 5 minutes.
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 300)
    assert [v["mode"] for v in values(mock_send_ping)] == ["values"]

    # WatchFor switches it off: back to v1 at the next read (≤ 5 minutes).
    server.answers[MONITOR] = groups(enabled=False)
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 300)
    assert runner(entry).values is None
    [(signal, body)] = v1(mock_send_ping)
    assert signal == "fail"
    assert body["source"]["values_capable"] is True
    assert values(mock_send_ping) == []
    assert entry.data[CONF_SENSOR_GROUPS] == {}
    payload = manager(entry).watches_payload()[0]["sensor_groups"]
    assert payload is None


async def test_server_stops_advertising_and_rollback(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """The field disappears (rollback) or the schema changes: v1."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    assert runner(entry).values is not None
    server.answers[MONITOR] = None
    await advance(hass, freezer, 300)
    assert runner(entry).values is None
    server.answers[MONITOR] = SensorGroups(
        enabled=True, report_schema="watchfor.report/v3"
    )
    # Offered for no watch now: one read every 15 minutes.
    for _ in range(16):
        await advance(hass, freezer, 60)
    assert runner(entry).values is None
    assert manager(entry).watches_payload()[0]["sensor_groups"]["state"] == "waiting"


async def test_cached_answer_starts_in_values_mode(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """After a restart the last "on" stands; an API outage keeps it 30 minutes."""
    server.answers[MONITOR] = WatchForConnectionError("down")
    entry = await start(
        hass, freezer, data={CONF_SENSOR_GROUPS: {MONITOR: groups().as_dict()}}
    )
    assert v1(mock_send_ping) == []
    assert len(values(mock_send_ping)) == 1
    for _ in range(29):
        await advance(hass, freezer, 60)
    assert runner(entry).values is not None
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 120)
    assert runner(entry).values is None
    # The v1 report keeps the 10 s gap after the last values ping.
    await advance(hass, freezer, 10)
    assert len(v1(mock_send_ping)) == 1
    payload = manager(entry).watches_payload()[0]["sensor_groups"]
    assert payload["state"] == "waiting"
    assert payload["count"] == 5
    assert payload["sensors"][0]["online_only"] is False


async def test_capability_budget(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """At most 3 reads a minute, each watch every 5 minutes; none when low on budget."""
    watches = [{**HOME_WATCH, "id": f"w{n}", "name": f"Watch {n}"} for n in range(5)]
    refs = {
        f"watch_w{n}": {
            "monitor_id": f"hb_{n}",
            "ping_url": f"{PING_BASE}s{n}",
            "name": f"W{n}",
        }
        for n in range(5)
    }
    for n in range(5):
        server.answers[f"hb_{n}"] = groups(enabled=False)
    entry = await start(hass, freezer, watches=watches, heartbeats=refs)
    assert server.mock.await_count == 3
    await advance(hass, freezer, 60)
    assert server.mock.await_count == 5
    for _ in range(3):
        await advance(hass, freezer, 60)
    assert server.mock.await_count == 5
    await advance(hass, freezer, 60)
    assert server.mock.await_count == 8
    entry.runtime_data.client.rate_limit_remaining = 3
    for _ in range(10):
        await advance(hass, freezer, 60)
    assert server.mock.await_count == 8


# ------------------------------------------------------------------ deltas


async def test_deltas(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """Leak at once, doors and offline within 30 s, numbers and motion never."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    await advance(hass, freezer, 15)
    mock_send_ping.reset_mock()

    hass.states.async_set(FREEZER, "-12", {"device_class": "temperature"})
    hass.states.async_set(MOTION, "on", {"device_class": "motion"})
    await advance(hass, freezer, 40)
    assert values(mock_send_ping) == []

    hass.states.async_set(LEAK, "on", {"device_class": "moisture"})
    await advance(hass, freezer, 1)
    assert values(mock_send_ping) == []
    await advance(hass, freezer, 1.5)
    [delta] = values(mock_send_ping)
    assert delta["mode"] == "delta"
    assert "batch" not in delta
    assert [(i["id"], i["state"]) for i in delta["items"]] == [(LEAK, "on")]
    assert delta["summary"] == "Home · 1 change"

    mock_send_ping.reset_mock()
    hass.states.async_set(DOOR, "on", {"device_class": "door"})
    hass.states.async_set(MOTION, "unavailable", {"device_class": "motion"})
    await advance(hass, freezer, 20)
    assert values(mock_send_ping) == []
    await advance(hass, freezer, 11)
    [delta] = values(mock_send_ping)
    got = {i["id"]: i for i in delta["items"]}
    assert got[DOOR]["state"] == "on"
    assert got[MOTION]["available"] is False
    assert "state" not in got[MOTION]

    # Back online: when it came back (as seen here), never its state.
    mock_send_ping.reset_mock()
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    await advance(hass, freezer, 31)
    [delta] = values(mock_send_ping)
    [back] = delta["items"]
    assert back["available"] is True
    assert back["avail_changed"] == int(timestamp()) - 31
    # A change that flips back before it goes is not sent.
    mock_send_ping.reset_mock()
    hass.states.async_set(DOOR, "off", {"device_class": "door"})
    hass.states.async_set(DOOR, "on", {"device_class": "door"})
    await advance(hass, freezer, 31)
    assert values(mock_send_ping) == []
    # A new entity waits for the next snapshot; a removed one is dropped.
    hass.states.async_remove(DOOR)
    await advance(hass, freezer, 31)
    assert values(mock_send_ping) == []
    assert sender(entry).diagnostics()["pending_changes"] == 0


async def test_safety_deltas_skip_the_bucket(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """Doors wait for the bucket and the window; leak, smoke, gas and CO don't."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    await advance(hass, freezer, 15)
    values_sender = sender(entry)
    now = timestamp()
    # After a burst of door changes the bucket is empty: the next door waits.
    values_sender._tokens = 0.0
    values_sender._tokens_at = now
    values_sender._pending = {DOOR: 1}
    values_sender._delta_due = now
    assert values_sender._delta_ready_at(now) == pytest.approx(now + 10)
    # A full window (25 of 28 in the last minute) holds doors and chunks.
    values_sender._tokens = 3.0
    values_sender._sent_times.extend([now - 30] * 25)
    assert values_sender._delta_ready_at(now) == pytest.approx(now + 30)
    assert values_sender._chunk_ready_at(now) == pytest.approx(now + 30)
    # … but not a leak, which may use the reserve (up to 28).
    values_sender._pending = {DOOR: 1, LEAK: 2}
    assert values_sender._delta_ready_at(now) == now
    values_sender._sent_times.extend([now - 20] * 3)
    assert values_sender._delta_ready_at(now) == pytest.approx(now + 30)
    values_sender._sent_times.clear()
    values_sender._pending = {}
    values_sender._delta_due = None
    # Through the real flow: bucket empty, door changed, then a leak → 2 s.
    values_sender._tokens = 0.0
    values_sender._tokens_at = timestamp()
    mock_send_ping.reset_mock()
    hass.states.async_set(DOOR, "on", {"device_class": "door"})
    await advance(hass, freezer, 1)
    hass.states.async_set(LEAK, "on", {"device_class": "moisture"})
    await advance(hass, freezer, 2.5)
    [delta] = values(mock_send_ping)
    assert {i["id"] for i in delta["items"]} == {LEAK, DOOR}
    # The leak didn't use a token.
    assert values_sender._tokens == 0.0


async def test_restart_grace_and_hold(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """Devices coming back after a restart ride on the snapshot; options hold."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    await advance(hass, freezer, 15)
    values_sender = sender(entry)
    values_sender._grace_until = timestamp() + 900
    mock_send_ping.reset_mock()
    hass.states.async_set(MOTION, "unavailable", {"device_class": "motion"})
    await advance(hass, freezer, 40)
    assert values(mock_send_ping) == []
    hass.states.async_set(LEAK, "on", {"device_class": "moisture"})
    await advance(hass, freezer, 3)
    assert len(values(mock_send_ping)) == 1
    # Options changing: nothing goes out until the reload (or the hold ends).
    mock_send_ping.reset_mock()
    manager(entry)._held = True
    await advance(hass, freezer, 300)
    assert values(mock_send_ping) == []
    manager(entry)._held = False
    await advance(hass, freezer, 6)
    assert len(values(mock_send_ping)) == 1


async def test_booting_home_has_restart_grace(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    heartbeats = manager(entry)
    heartbeats.booted_at = NOW
    fresh = ValuesSender(heartbeats, runner(entry), groups())
    assert fresh._grace_until == NOW.timestamp() + 15 * 60


# ------------------------------------------------------------------ errors


async def test_send_errors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """429 waits a minute, network errors retry, a lost snapshot is taken again."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    await advance(hass, freezer, 15)
    mock_send_ping.reset_mock()
    mock_send_ping.side_effect = WatchForRateLimitError("slow down")
    hass.states.async_set(LEAK, "on", {"device_class": "moisture"})
    await advance(hass, freezer, 3)
    assert runner(entry).last_error == "rate_limited"
    attempts = mock_send_ping.await_count
    await advance(hass, freezer, 30)
    assert mock_send_ping.await_count == attempts
    mock_send_ping.side_effect = WatchForConnectionError("offline")
    await advance(hass, freezer, 31)
    assert runner(entry).last_error == "connection"
    mock_send_ping.side_effect = WatchForError("bad gateway", status=502)
    await advance(hass, freezer, 31)
    assert runner(entry).last_error == "502"
    mock_send_ping.side_effect = None
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 31)
    [delta] = values(mock_send_ping)
    assert delta["items"][0]["state"] == "on"
    assert runner(entry).last_error is None

    # A snapshot chunk that does not arrive: given up, a fresh one follows.
    mock_send_ping.side_effect = WatchForConnectionError("offline")
    await advance(hass, freezer, 300)
    assert sender(entry).diagnostics()["queued_chunks"] == 0
    mock_send_ping.side_effect = None
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 31)
    assert [v["mode"] for v in values(mock_send_ping)] == ["values"]


async def test_refused_values_back_off_to_v1(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A 4xx: Home Assistant judges again, logs once, tries values later."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    await advance(hass, freezer, 15)

    async def refuse(*args: Any, **kwargs: Any) -> None:
        body = args[3] or ""
        if "watchfor.report/v2" in body:
            raise WatchForError("Ping failed with HTTP 413", status=413)

    mock_send_ping.side_effect = refuse
    mock_send_ping.reset_mock()
    caplog.set_level(logging.WARNING)
    await advance(hass, freezer, 300)
    assert runner(entry).values is None
    assert len(v1(mock_send_ping)) == 1
    assert caplog.text.count("refused the sensor values") == 1
    payload = manager(entry).watches_payload()[0]["sensor_groups"]
    assert payload["state"] == "refused"
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "sensor_groups"}
    )
    assert result["description_placeholders"]["watches"].endswith(
        "WatchFor refused the values for now; Home Assistant judges this watch "
        "until it tries again"
    )
    await hass.config_entries.options.async_configure(result["flow_id"], {})
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["watches"][0]["sensor_groups"]["refused_for_s"] == 900
    # 15 minutes later values again; refused again → 30 minutes, no new log.
    for _ in range(16):
        await advance(hass, freezer, 60)
    assert runner(entry).values_backoff == 1800
    assert caplog.text.count("refused the sensor values") == 1
    # Accepted again: the back-off resets.
    mock_send_ping.side_effect = None
    for _ in range(31):
        await advance(hass, freezer, 60)
    assert runner(entry).values is not None
    assert runner(entry).values_backoff == 0
    assert not runner(entry).values_warned


async def test_deleted_monitor_raises_the_repair(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    server.answers[MONITOR] = groups()
    mock_send_ping.side_effect = WatchForError(
        "Heartbeat monitor no longer exists", status=404, code="not_found"
    )
    entry = await start(hass, freezer)
    assert runner(entry).missing
    assert runner(entry).values is None
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"heartbeat_missing_{entry.entry_id}_{KEY}"
    )
    # A missing monitor is not asked about any more.
    count = server.mock.await_count
    for _ in range(10):
        await advance(hass, freezer, 60)
    assert server.mock.await_count == count


# --------------------------------------------------------------- cap, cadence


async def test_plan_cap_and_cadence(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """The plan's cap (safety always sent) and minimum cadence."""
    server.answers[MONITOR] = groups(cap=1, interval=600)
    entry = await start(hass, freezer)
    [snap] = values(mock_send_ping)
    assert [i["id"] for i in snap["items"]] == [LEAK]
    assert snap["dropped"] == 4
    assert snap["interval"] == 600
    payload = manager(entry).watches_payload()[0]["sensor_groups"]
    assert payload["dropped"] == 4
    assert payload["count"] == 1
    mock_send_ping.reset_mock()
    for _ in range(4):
        await advance(hass, freezer, 60)
    assert values(mock_send_ping) == []
    # WatchFor lowers the cadence to 5 minutes (read at minute 5): a snapshot
    # at once, as 5 minutes have passed since the last one.
    server.answers[MONITOR] = groups(cap=None, interval=300)
    await advance(hass, freezer, 60)
    assert sender(entry).interval == 300
    await advance(hass, freezer, 1)
    [snap] = values(mock_send_ping)
    assert len(snap["items"]) == 5
    # Only the cap changes: kept for the next snapshot.
    server.answers[MONITOR] = groups(cap=2, interval=300)
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 300)
    assert sender(entry).groups.max_sensors == 2


async def test_large_home_chunks(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """600 sensors: one batch of several chunks, 1 s apart, offsets in order."""
    ids = [f"sensor.room_{n:03d}_temperature" for n in range(600)]
    for entity_id in ids:
        hass.states.async_set(
            entity_id,
            "21.5",
            {"device_class": "temperature", "unit_of_measurement": "°C"},
        )
    watch = {**HOME_WATCH, "target": {"entity_id": ids}}
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer, watches=[watch])
    first = values(mock_send_ping)
    assert len(first) == 1
    parts = first[0]["batch"]["parts"]
    assert parts > 1
    for _ in range(parts):
        await advance(hass, freezer, 1)
    chunks = values(mock_send_ping)
    assert len(chunks) == parts
    assert [c["batch"]["part"] for c in chunks] == list(range(parts))
    assert len({c["batch"]["id"] for c in chunks}) == 1
    assert len({c["sent_at"] for c in chunks}) == 1
    offsets = [c["batch"]["offset"] for c in chunks]
    sizes = [len(c["items"]) for c in chunks]
    assert offsets == [sum(sizes[:n]) for n in range(parts)]
    assert sum(sizes) == 600
    assert sender(entry).chunks_sent == parts
    assert sender(entry).largest_chunk <= MAX_CHUNK_BYTES


async def test_nothing_to_send_is_not_eligible(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """On in WatchFor, but the watch covers a light: Home Assistant keeps judging."""
    server.answers["hb_light"] = groups()
    entry = await start(
        hass,
        freezer,
        watches=[LIGHT_WATCH],
        heartbeats={"watch_light1": dict(LIGHT_REF)},
    )
    assert values(mock_send_ping) == []
    heartbeats = manager(entry)
    light = heartbeats.runners["watch_light1"]
    assert light.values is None
    facts = heartbeats.sensor_groups_facts(light)
    assert facts is not None
    assert facts["state"] == "not_eligible"
    assert facts["blockers"] == ["light.hall"]
    assert facts["count"] == 0
    # A watch that covers nothing at all (yet).
    assert isinstance(light.evaluator, CustomEvaluator)
    light.evaluator.entity_ids = set()
    facts = heartbeats.sensor_groups_facts(light)
    assert facts is not None
    assert facts["state"] == "no_sensors"
    assert not heartbeats.values_capable(light)


async def test_diagnostics_redact_the_salt(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["data"][CONF_SENSOR_KEY_SALT] == "**REDACTED**"
    info = diag["watches"][0]["sensor_groups"]
    assert info["values_capable"] is True
    assert info["advertised"]["enabled"] is True
    assert info["values"]["sensors"] == 5
    assert info["values"]["availability_only"] == 1
    assert info["values"]["snapshots"] == 1
    assert info["values"]["last_snapshot"] is not None
    assert info["refused_for_s"] == 0
    text = json.dumps(diag, default=str)
    assert entry.data[CONF_SENSOR_KEY_SALT] not in text
    assert LEAK not in text


async def test_unload_stops_the_sender(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    values_sender = sender(entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert values_sender._stopped
    assert values_sender._timer is None
    mock_send_ping.reset_mock()
    await advance(hass, freezer, 600)
    assert values(mock_send_ping) == []


# ------------------------------------------------------------- unit helpers


def test_capabilities_unit() -> None:
    stored = {
        "m1": groups().as_dict(),
        "m2": groups(enabled=False).as_dict(),
        "m3": "junk",
    }
    caps = Capabilities(stored, 1000.0)
    assert caps.enabled("m1", 1000.0) == groups()
    assert caps.enabled("m1", 1000.0 + 1801) is None
    assert caps.enabled("m2", 1000.0) is None
    assert caps.advertised("m3") is None
    assert caps.stored() == {"m1": groups().as_dict()}
    # Unknown first, oldest first, at most three; gone monitors forgotten.
    assert caps.due(["m1", "a", "b", "c"], 1000.0) == ["m1", "a", "b"]
    assert caps.due(["a"], 1000.0) == ["a"]
    assert caps.advertised("m1") is None
    assert snapshot_interval(groups(interval=None)) == 300
    assert snapshot_interval(groups(interval=10**6)) == 86_400
    assert refused_backoff(0, timedelta(minutes=15), timedelta(hours=2)) == 900
    assert refused_backoff(4800, timedelta(minutes=15), timedelta(hours=2)) == 7200


async def test_capabilities_refresh_errors() -> None:
    caps = Capabilities({}, 0.0)
    client = AsyncMock()
    client.get_sensor_groups.side_effect = [
        WatchForNotFoundError("gone", status=404),
        WatchForError("boom", status=500),
        groups(),
        WatchForRateLimitError("slow"),
        groups(),
    ]
    assert await caps.async_refresh(client, ["a", "b", "c", "d", "e"], 10.0) is True
    assert client.get_sensor_groups.await_count == 4
    assert caps.advertised("a") is None
    assert caps.enabled("c", 10.0) == groups()
    assert caps.enabled("b", 10.0) is None
    # Nothing offered at all: one probe stands in for all, every 15 minutes.
    lonely = Capabilities({}, 0.0)
    client = AsyncMock()
    client.get_sensor_groups.return_value = None
    await lonely.async_refresh(client, ["x", "y"], 100.0)
    assert lonely.due(["x", "y"], 200.0) == []
    assert lonely.due(["x", "y"], 100.0 + 901) == ["x"]
    await lonely.async_refresh(client, ["x"], 100.0 + 901)
    assert lonely.due(["x", "y"], 100.0 + 950) == []
    # The probe takes the monitor read longest ago.
    assert lonely.due(["x", "y"], 100.0 + 901 + 901) == ["y"]


async def test_sender_odds_and_ends(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer)
    values_sender = sender(entry)
    # Changes of entities a snapshot did not carry, or with no old state.
    values_sender.entity_changed("sensor.unknown", None, None)
    values_sender.entity_changed(LEAK, hass.states.get(LEAK), None)
    assert values_sender.diagnostics()["pending_changes"] == 0
    # A running step never starts a second one.
    values_sender._busy = True
    await values_sender._run()
    values_sender._busy = False
    # A delta whose item can never fit is left out (clipped names always fit).
    with patch(
        "custom_components.watchfor.sensor_groups.build_delta",
        side_effect=lambda env, items, sent_at: (None, [], list(items)),
    ):
        hass.states.async_set(LEAK, "on", {"device_class": "moisture"})
        await advance(hass, freezer, 3)
    assert values_sender.diagnostics()["pending_changes"] == 0
    # Asked to run while it must wait: nothing.
    values_sender._wait_until = timestamp() + 100
    mock_send_ping.reset_mock()
    await values_sender._run()
    assert mock_send_ping.await_count == 0
    # Only custom watches over entities send values; nothing while stopping.
    heartbeats = manager(entry)
    preset = Runner(
        key="backups", name="Backups", kind="preset", monitor_id="m", ping_url="u"
    )
    assert heartbeats.values_entities(preset) == []
    assert heartbeats.values_blockers(preset) == []
    heartbeats._stopping = True
    heartbeats._sync_values(runner(entry), timestamp())
    heartbeats._stopping = False
    assert runner(entry).values is values_sender
    values_sender.stop()
    values_sender.entity_changed(LEAK, None, None)
    values_sender._plan()
    assert values_sender._timer is None


# ------------------------------------------------------------- options flow


async def test_options_flow_shows_sensor_groups(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """Menu item, the list of sent sensors with the WatchFor link, the label."""
    hass.states.async_set(
        "binary_sensor.weird",
        "off",
        {"device_class": "moisture", "friendly_name": "Bad *name* [x]"},
    )
    many = [f"sensor.extra_{n:02d}" for n in range(40)]
    for entity_id in many:
        hass.states.async_set(entity_id, "1", {"device_class": "pm25"})
    watch = {
        **HOME_WATCH,
        "target": {"entity_id": [*SENSORS, "binary_sensor.weird", *many]},
    }
    server.answers[MONITOR] = groups()
    server.answers["hb_light"] = groups()
    entry = await start(
        hass,
        freezer,
        watches=[watch, LIGHT_WATCH],
        heartbeats={KEY: dict(REF), "watch_light1": dict(LIGHT_REF)},
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert "sensor_groups" in result["menu_options"]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "sensor_groups"}
    )
    assert result["step_id"] == "sensor_groups"
    text = result["description_placeholders"]["watches"]
    home, light = text.split("\n\n")
    assert home.startswith(
        "**[Home sensors](https://watchfor.io/dashboard/organization/monitors/"
        "hb_home?tab=alerting)** · 46 entities: Kitchen leak, "
    )
    assert "Bad \\*name\\* \\[x\\]" in home
    assert "Hall motion (online/offline only)" in home
    assert home.endswith(" and 16 more")
    assert light.startswith("**[Hall light](")
    assert light.endswith(
        " · not eligible for WatchFor sensor groups: contains light.hall, which "
        "can't be sent. Home Assistant keeps judging this watch"
    )
    assert result["description_placeholders"]["privacy_url"].startswith("https://")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] == "menu"
    # Editing watches: this one says WatchFor judges it.
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_watches"}
    )
    labels = [
        o["label"] for o in result["data_schema"].schema["watch"].config["options"]
    ]
    assert labels[0] == "Home sensors — Sensor groups: judged by WatchFor"
    assert labels[1].startswith("Hall light — Alert me if")


async def test_options_menu_without_sensor_groups(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    entry = await start(hass, freezer)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert "sensor_groups" not in result["menu_options"]


async def test_very_large_home_is_paced(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """1,000 sensors: ≤ 28 pings in any minute, a leak still goes within ~2 s."""
    ids = [f"sensor.living_room_multisensor_{n:04d}_temperature" for n in range(999)]
    for entity_id in ids:
        hass.states.async_set(
            entity_id,
            "21.37",
            {
                "device_class": "temperature",
                "unit_of_measurement": "°C",
                "friendly_name": f"Living room multisensor {entity_id[-16:-12]}",
            },
        )
    sent_at: list[float] = []
    mock_send_ping.side_effect = lambda *a, **k: sent_at.append(timestamp())
    server.answers[MONITOR] = groups()
    entry = await start(
        hass, freezer, watches=[{**HOME_WATCH, "target": {"entity_id": [LEAK, *ids]}}]
    )
    parts = values(mock_send_ping)[0]["batch"]["parts"]
    assert 25 < parts <= 32
    started = sent_at[0]
    for _ in range(10):
        await advance(hass, freezer, 1)
    # A leak in the middle of the snapshot goes at once, between the chunks.
    hass.states.async_set(LEAK, "on", {"device_class": "moisture"})
    for _ in range(3):
        await advance(hass, freezer, 1)
    assert [v["mode"] for v in values(mock_send_ping)].count("delta") == 1
    for _ in range(80):
        await advance(hass, freezer, 1)
    chunks = [v for v in values(mock_send_ping) if v["mode"] == "values"]
    assert len(chunks) == parts
    assert sum(len(c["items"]) for c in chunks) + chunks[0]["dropped"] == 1000
    assert sender(entry).largest_chunk <= MAX_CHUNK_BYTES
    # Never more than 28 values pings in any 60 s; the rest waited a minute.
    assert all(
        sum(1 for t in sent_at if start <= t < start + 60) <= 28 for start in sent_at
    )
    assert sent_at[-1] - started >= 60


async def test_slow_answer_never_holds_reports(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """At start-up the reports wait 15 s at most; one read at a time later."""
    blocked = asyncio.Event()

    async def hang(monitor_id: str) -> SensorGroups | None:
        await blocked.wait()
        return groups()

    server.mock.side_effect = hang
    with patch(
        "custom_components.watchfor.heartbeats.SENSOR_GROUPS_FIRST_READ_SECONDS", 0
    ):
        entry = await start(
            hass, freezer, data={CONF_SENSOR_GROUPS: {MONITOR: groups().as_dict()}}
        )
    # The last answer stood: values, no v1 report.
    assert runner(entry).values is not None
    assert v1(mock_send_ping) == []
    heartbeats = manager(entry)
    assert not heartbeats._reading_groups
    # A read already running: the next one waits its turn.
    heartbeats._reading_groups = True
    count = server.mock.await_count
    await heartbeats._refresh_sensor_groups()
    assert server.mock.await_count == count
    heartbeats._reading_groups = False


# ------------------------------------------------------- eligibility (M1)


async def test_mixed_watch_stays_judged_in_home_assistant(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """A sensor plus a lock: not eligible, so nothing goes unjudged."""
    hass.states.async_set("lock.front_door", "locked")
    switches = [f"switch.plug_{n}" for n in range(6)]
    for entity_id in switches:
        hass.states.async_set(entity_id, "on")
    watch = {
        **HOME_WATCH,
        "target": {"entity_id": [LEAK, "lock.front_door", *switches]},
    }
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer, watches=[watch])
    heartbeats = manager(entry)
    assert not heartbeats.values_capable(runner(entry))
    assert runner(entry).values is None
    assert values(mock_send_ping) == []
    # Still the v1 report, saying it can't send values.
    [(_, body)] = v1(mock_send_ping)
    assert body["source"]["values_capable"] is False
    facts = heartbeats.sensor_groups_facts(runner(entry))
    assert facts is not None
    assert facts["state"] == "not_eligible"
    assert facts["blockers"] == ["lock.front_door", *switches]
    assert facts["blockers_more"] == 0
    assert [s["entity_id"] for s in facts["sensors"]] == [LEAK]
    # The lock part keeps being judged here: a lock change still reports v1.
    mock_send_ping.reset_mock()
    hass.states.async_set("lock.front_door", "unavailable")
    await advance(hass, freezer, 15)
    assert [signal for signal, _ in v1(mock_send_ping)] == ["fail"]
    # Configure › Sensor groups names what keeps it out.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "sensor_groups"}
    )
    line = result["description_placeholders"]["watches"]
    assert line.endswith(
        " · not eligible for WatchFor sensor groups: contains lock.front\\_door, "
        "switch.plug\\_0, switch.plug\\_1, switch.plug\\_2, switch.plug\\_3 and 2 "
        "more, which can't be sent. Home Assistant keeps judging this watch"
    )
    # When the lock leaves the watch, WatchFor may judge it (next read).
    entities = runner(entry).evaluator.entity_ids  # type: ignore[union-attr]
    entities.clear()
    entities.add(LEAK)
    assert heartbeats.values_capable(runner(entry))
    for _ in range(5):
        await advance(hass, freezer, 60)
    assert runner(entry).values is not None


async def test_a_person_makes_a_watch_not_eligible(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """People, phones and places are never sent: such a watch stays v1."""
    server.answers[MONITOR] = groups()
    watch = {**HOME_WATCH, "target": {"entity_id": [*SENSORS, "person.anna"]}}
    entry = await start(hass, freezer, watches=[watch])
    assert runner(entry).values is None
    assert values(mock_send_ping) == []
    facts = manager(entry).sensor_groups_facts(runner(entry))
    assert facts is not None
    assert facts["blockers"] == ["person.anna"]


async def test_many_blockers_are_counted(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    switches = [f"switch.s{n:02d}" for n in range(14)]
    for entity_id in switches:
        hass.states.async_set(entity_id, "on")
    server.answers[MONITOR] = groups()
    watch = {**HOME_WATCH, "target": {"entity_id": [LEAK, *switches]}}
    entry = await start(hass, freezer, watches=[watch])
    facts = manager(entry).sensor_groups_facts(runner(entry))
    assert facts is not None
    assert len(facts["blockers"]) == 10
    assert facts["blockers_more"] == 4


# ---------------------------------------------------------- send entity ids


async def test_entity_ids_can_stay_home(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    server: Server,
    mock_send_ping: AsyncMock,
) -> None:
    """Send entity IDs off: no ``id``, not even as a fallback name."""
    server.answers[MONITOR] = groups()
    entry = await start(hass, freezer, options={"send_entity_ids": False})
    assert manager(entry).send_entity_ids is False
    raw = next(c.args[3] for c in mock_send_ping.await_args_list if c.args[3])
    for entity_id in SENSORS:
        assert entity_id not in raw
    [snap] = values(mock_send_ping)
    assert all("id" not in i for i in snap["items"])
    names = {i["key"]: i["name"] for i in snap["items"]}
    # The freezer has no name of its own: its type stands in for it.
    assert "temperature" in names.values()
    assert "Kitchen leak" in names.values()
    # Deltas too.
    mock_send_ping.reset_mock()
    hass.states.async_set(LEAK, "on", {"device_class": "moisture"})
    await advance(hass, freezer, 3)
    [delta] = values(mock_send_ping)
    assert "id" not in delta["items"][0]
    assert delta["items"][0]["name"] == "moisture"
    # The card still lists them by entity id (that stays in Home Assistant).
    facts = manager(entry).sensor_groups_facts(runner(entry))
    assert facts is not None
    assert {s["entity_id"] for s in facts["sensors"]} == set(SENSORS)
