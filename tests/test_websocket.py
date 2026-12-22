"""Tests for the card's websocket commands and the history endpoint."""

from __future__ import annotations

from datetime import timedelta
import time
from typing import Any
from unittest.mock import ANY, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import Incident, WatchForError
from custom_components.watchfor.const import (
    CONF_ORGANIZATION_ID,
    DOMAIN,
    SIGNAL_STATUS_UPDATED,
)
from custom_components.watchfor.history import build_bars, downsample
from custom_components.watchfor.websocket import (
    FRESH_PUSH_SECONDS,
    build_entry_payload,
    build_payload,
    home_health_only,
)

from .conftest import (
    HOME_ID,
    NOW,
    ORG_ID,
    MockClient,
    entry_data,
    entry_options,
    incident_payload,
    iso,
    make_config_entry,
    make_home,
    make_summary,
    setup_entry,
)

MONITOR_KEYS = {
    "last_check_failed",
    "id",
    "name",
    "type",
    "category",
    "target",
    "status",
    "response_time_ms",
    "uptime_pct_30d",
    "last_check_at",
    "ssl_days_left",
    "ssl_expires_at",
    "domain_days_left",
    "domain_expires_at",
    "open_incident",
    "entity_id",
    "device_id",
    "triggers",
    "tags",
    "dashboard_url",
    "maintenance",
    "in_home_assistant",
}
DASH = "https://watchfor.io/dashboard/organization"


@pytest.fixture
async def loaded(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
) -> MockConfigEntry:
    """The fake organization, loaded at a fixed time."""
    return init_integration


@pytest.fixture(autouse=True)
def fixed_time(freezer: FrozenDateTimeFactory) -> None:
    """Freeze time before the integration is set up."""
    freezer.move_to(NOW)


async def test_automate_offers_only_enabled_entities(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A disabled entity's triggers are not offered by the card's Automate…."""
    registry = er.async_get(hass)
    for unique_id in (
        f"{ORG_ID}_monitor_mon_api_ssl_days_left",
        f"{ORG_ID}_watch_backups",
    ):
        found = registry.async_get_entity_id(
            "binary_sensor" if "watch" in unique_id else "sensor", DOMAIN, unique_id
        )
        assert found is not None
        registry.async_update_entity(found, disabled_by=er.RegistryEntryDisabler.USER)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    entry = (await client.receive_json())["result"]["entries"][0]
    api = next(m for m in entry["monitors"] if m["id"] == "mon_api")
    assert "certificate_expires" not in api["triggers"]
    assert "went_down" in api["triggers"]
    watches = {w["id"]: w["triggers"] for w in entry["watches"]}
    assert watches["backups"] == []
    assert watches["alive"] == ["watch_problem", "watch_ok"]


async def test_status_payload(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The card's snapshot: organization, monitors, hosts and watches."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    response = await client.receive_json()
    assert response["success"] is True
    entries = response["result"]["entries"]
    assert len(entries) == 1
    entry = entries[0]
    assert set(entry) == {
        "entry_id",
        "organization",
        "updated_at",
        "open_incidents",
        "health_score",
        "monitors_total",
        "monitors_truncated",
        "expiry_pending",
        "expiring",
        "monitors",
        "incidents",
        "hosts",
        "watches",
        "home",
        "homes_unavailable",
        "upgraded",
        "home_blocked",
        "home_removed",
        "access",
        "other_homes",
        "host",
        "extras",
        "available",
        "z2m_availability",
        "long_offline",
        "silenced",
    }
    # 0.7: the home, what the connection may change, Homes available.
    assert entry["access"] == "write"
    assert entry["homes_unavailable"] is False
    # A new install (no 0.6 refs): never told to stay on 0.6.x.
    assert entry["upgraded"] is False
    assert entry["home_blocked"] is False
    assert entry["home_removed"] is False
    assert entry["home"] == {
        "state": "active",
        "url": f"{DASH}/homes/{HOME_ID}",
        "last_report_at": ANY,
        "monitor_id": "hb_home",
        # 0.7.1: its Alerting page (the test user is an administrator).
        "alerting_url": f"{DASH}/homes/{HOME_ID}?tab=alerting",
        "over_limit": [],
        "check_limit": 64,
    }
    # No Zigbee2MQTT here: no tip. Nothing ignored or paused, nothing left
    # behind.
    assert entry["z2m_availability"] is None
    assert entry["long_offline"] == []
    assert entry["silenced"] == {"rows": [], "reminder": None}
    assert entry["entry_id"] == loaded.entry_id
    assert entry["organization"] == {
        "id": "org_acme",
        "name": "Acme Home",
        "dashboard_url": DASH,
    }
    assert entry["updated_at"] == "2026-12-11T12:00:00+00:00"
    assert entry["open_incidents"] == 1
    assert entry["health_score"] == 80
    assert entry["monitors_total"] == 5
    assert entry["monitors_truncated"] is False
    assert entry["expiry_pending"] == 0
    assert entry["available"] is True

    monitors = entry["monitors"]
    assert all(set(m) == MONITOR_KEYS for m in monitors)
    # Problems first, then pending, paused and up (by name).
    assert [(m["name"], m["status"]) for m in monitors] == [
        ("API", "down"),
        ("New DNS", "pending"),
        ("Nightly job", "paused"),
        ("Certificate", "up"),
        ("Website", "up"),
    ]
    assert monitors[0] == {
        "id": "mon_api",
        "name": "API",
        "type": "http",
        "category": "website",
        "target": "https://api.example.com/health",
        "status": "down",
        "response_time_ms": None,
        "uptime_pct_30d": None,
        "last_check_at": None,
        "ssl_days_left": 12,
        "ssl_expires_at": None,
        "domain_days_left": None,
        "domain_expires_at": None,
        "open_incident": {
            "id": 101,
            "url": f"{DASH}/incidents/101",
            "title": "API: Status code",
            "started_at": "2026-12-11T09:00:00+00:00",
            "acknowledged": False,
            "severity": "critical",
        },
        "entity_id": "binary_sensor.api_status",
        "device_id": ANY,
        # What "Automate…" offers: the enabled entities' triggers only.
        "triggers": [
            "went_down",
            "recovered",
            "certificate_expires",
            "incident_opened",
            "incident_acknowledged",
            "incident_resolved",
        ],
        "tags": ["prod"],
        "dashboard_url": f"{DASH}/monitors/mon_api",
        "maintenance": False,
        "last_check_failed": False,
        "in_home_assistant": True,
    }
    website = monitors[4]
    assert website["response_time_ms"] == 123
    assert website["uptime_pct_30d"] == 99.95
    assert website["last_check_at"] == "2026-12-11T11:59:30+00:00"
    assert monitors[3]["ssl_days_left"] == 30

    assert entry["hosts"] == [
        {
            "id": "host_2",
            "name": "backup-box",
            "status": "offline",
            "cpu_pct": None,
            "mem_pct": None,
            "disk_pct": None,
            "last_seen_at": None,
            "entity_id": "binary_sensor.backup_box_online",
            "device_id": ANY,
            "triggers": ["went_offline", "came_online", "disk_above"],
            "dashboard_url": f"{DASH}/hosts/host_2",
        },
        {
            "id": "host_1",
            "name": "server-1",
            "status": "online",
            "cpu_pct": 12.5,
            "mem_pct": 40.0,
            "disk_pct": 71.2,
            "last_seen_at": "2026-12-11T11:59:00+00:00",
            "entity_id": "binary_sensor.server_1_online",
            "device_id": ANY,
            "triggers": ["went_offline", "came_online", "disk_above"],
            "dashboard_url": f"{DASH}/hosts/host_1",
        },
    ]
    # Device ids let the card open Home Assistant's automation editor.
    devices = dr.async_get(hass)
    api_device = devices.async_get(monitors[0]["device_id"])
    assert api_device is not None
    assert (DOMAIN, "monitor_mon_api") in api_device.identifiers
    assert [w["id"] for w in entry["watches"]] == [
        "alive",
        "backups",
        "device_health",
        "system_health",
        "watch_abc123",
    ]
    assert entry["watches"][1] == {
        "id": "backups",
        "name": "Backups",
        "kind": "preset",
        "state": "failing",
        "reason": "Automatic backups are not set up in Home Assistant",
        "check_names": ["Backups"],
        "check_keys": ["backups"],
        "severity": "warning",
        "missing": [],
        "icon": "mdi:backup-restore",
        "icon_hint": "backup",
        "last_ping_at": ANY,
        "ping_every_s": 600,
        "alert_after_s": None,
        "entity_id": "binary_sensor.watchfor_acme_home_backups",
        "device_id": loaded.runtime_data.org_device_id,
        "triggers": ["watch_problem", "watch_ok"],
        "last_success_at": None,
        "problems": 1,
        "items": [
            {
                "kind": "backup",
                "ok": False,
                "name": "Backups",
                "state": "not_set_up",
                "icon": "mdi:backup-restore",
                "integration": "backup",
            }
        ],
    }
    assert entry["incidents"] == [
        {
            "id": 101,
            "title": "API: Status code",
            "monitor_id": "mon_api",
            "monitor_name": "API",
            "rule_name": "Status code",
            # Not a home check's rule: no key.
            "check_key": None,
            "home_words": False,
            "lang": "en",
            "missed_time": None,
            "severity": "critical",
            "acknowledged": False,
            "started_at": entry["incidents"][0]["started_at"],
            "reason": entry["incidents"][0]["reason"],
            "url": f"{DASH}/incidents/101",
        }
    ]
    assert entry["expiring"] == [
        {
            "monitor_id": "mon_ssl",
            "name": "Certificate",
            "kind": "certificate",
            "target": "",
            "expires_at": entry["expiring"][0]["expires_at"],
            "days_left": 20,
        }
    ]

    await client.send_json_auto_id({"type": "watchfor/status", "entry_id": "nope"})
    response = await client.receive_json()
    assert response["result"] == {"entries": []}


async def test_incident_list_order_and_cap(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    """Unacknowledged first, then newest; never more than 50; several per monitor."""
    coordinator = loaded.runtime_data.coordinator
    rows = {}
    for n in range(60):
        payload = incident_payload(
            incident_id=1000 + n, status="acknowledged" if n % 2 else "firing"
        )
        payload["started_at"] = iso(NOW - timedelta(minutes=n))
        rows[1000 + n] = Incident.from_api(payload)
    coordinator.data.incidents = rows
    listed = build_payload(hass, None)["entries"][0]["incidents"]
    assert len(listed) == 50
    flags = [x["acknowledged"] for x in listed]
    # All 30 unacknowledged come first, newest first; then the newest acknowledged.
    assert flags == [False] * 30 + [True] * 20
    assert [x["id"] for x in listed[:3]] == [1000, 1002, 1004]
    assert [x["id"] for x in listed[30:32]] == [1001, 1003]
    # Every one of them is the same monitor's, with its own id.
    assert {x["monitor_id"] for x in listed} == {"mon_api"}
    assert len({x["id"] for x in listed}) == 50


async def test_status_edge_cases(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """Incidents missing from the list, ssl days from the summary, no data."""
    coordinator = loaded.runtime_data.coordinator
    coordinator.data.incidents.clear()
    coordinator.data.metrics.clear()
    payload = build_payload(hass, None)["entries"][0]
    api = payload["monitors"][0]
    assert api["open_incident"]["title"] == "HTTP 500"
    certificate = next(m for m in payload["monitors"] if m["id"] == "mon_ssl")
    assert certificate["ssl_days_left"] == 20

    coordinator.data = None
    payload = build_payload(hass, loaded.entry_id)["entries"][0]
    assert payload["monitors"] == []
    assert payload["hosts"] == []
    assert payload["open_incidents"] == 0
    assert payload["health_score"] is None
    assert payload["monitors_total"] == 0
    assert payload["monitors_truncated"] is False
    assert payload["expiry_pending"] == 0
    assert payload["updated_at"] == dt_util.utcnow().isoformat()


async def test_subscribe_status(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The payload is pushed on subscribe and only when it changes."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "watchfor/subscribe_status", "entry_id": loaded.entry_id}
    )
    response = await client.receive_json()
    assert response["success"] is True
    subscription = response["id"]
    event = await client.receive_json()
    assert event["type"] == "event"
    assert event["event"]["entries"][0]["health_score"] == 80

    async def next_message() -> dict[str, Any]:
        """The next message (a pong proves nothing was pushed before it)."""
        await client.send_json_auto_id({"type": "ping"})
        return await client.receive_json()

    async def drain() -> list[dict[str, Any]]:
        """Every payload pushed before a pong."""
        await client.send_json_auto_id({"type": "ping"})
        events = []
        while (message := await client.receive_json())["type"] != "pong":
            assert message["type"] == "event"
            events.append(message["event"])
        return events

    first = event["event"]["entries"][0]
    # A poll without changes tells no listener (always_update=False): its
    # newer "Updated" time goes at the next freshness tick at the latest, the
    # alive ping's time with the ping (0.7.5: an open dashboard said
    # "Updated 3 min ago · last ping 5 min ago" until a reload).
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    events = await drain()
    freezer.tick(timedelta(seconds=FRESH_PUSH_SECONDS))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    events += await drain()
    assert 1 <= len(events) <= 2
    latest = events[-1]["entries"][0]
    polled = loaded.runtime_data.coordinator.data.updated_at.isoformat()
    assert latest["updated_at"] == polled != first["updated_at"]
    assert latest["watches"][0]["id"] == "alive"
    assert latest["watches"][0]["last_ping_at"] > first["watches"][0]["last_ping_at"]
    # Only once: the next tick without a poll pushes nothing.
    freezer.tick(timedelta(seconds=FRESH_PUSH_SECONDS - 25))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert await drain() == []

    # A watch changing state is pushed; repeating the signal is not.
    runner = loaded.runtime_data.heartbeats.runners["system_health"]
    runner.result = None
    async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)
    message = await next_message()
    assert message["type"] == "event"
    assert message["event"]["entries"][0]["watches"][3]["state"] == "unknown"
    assert (await client.receive_json())["type"] == "pong"
    async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)
    assert (await next_message())["type"] == "pong"

    # A changed summary is pushed.
    mock_client.get_summary.return_value = make_summary(fleet={"health_score": 95})
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    # (The watches tick re-evaluated system health first, which is pushed too.)
    scores = [e["entries"][0]["health_score"] for e in await drain()]
    assert len(scores) >= 2
    assert scores[-1] == 95

    await client.send_json_auto_id(
        {"type": "unsubscribe_events", "subscription": subscription}
    )
    assert (await client.receive_json())["success"] is True
    mock_client.get_summary.return_value = make_summary(fleet={"health_score": 50})
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert (await next_message())["type"] == "pong"


# ------------------------------------------------------------------ history


UPTIME = {
    "uptime_percent": 99.5,
    "avg_response_time_ms": 210,
    "incident_count": 0,
    "series_bucket_seconds": 300,
    "response_time_series": [
        {
            "at": iso(NOW - timedelta(minutes=10)),
            "avg_ms": 200,
            "max_ms": 300,
            "checks": 5,
        },
        {"at": iso(NOW - timedelta(minutes=5)), "avg_ms": None, "failed": 1},
        {"avg_ms": 1},
        "junk",
    ],
    "incidents": [
        {
            "started_at": iso(NOW - timedelta(hours=2, minutes=30)),
            "resolved_at": iso(NOW - timedelta(hours=2)),
            "severity": "critical",
        },
        {"started_at": iso(NOW - timedelta(minutes=20)), "severity": "warning"},
        {"started_at": None},
        "junk",
    ],
}


async def test_history(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Response times and uptime bars, cached per monitor and range."""
    mock_client.get_monitor_uptime.return_value = UPTIME
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "watchfor/history", "monitor_id": "mon_web"}
    )
    response = await client.receive_json()
    assert response["success"] is True
    result = response["result"]
    mock_client.get_monitor_uptime.assert_awaited_once_with(
        "mon_web", {"period": "24h", "series": "true"}
    )
    assert result["monitor_id"] == "mon_web"
    assert result["range"] == "24h"
    assert result["uptime_pct"] == 99.5
    assert result["avg_response_ms"] == 210
    assert result["incident_count"] == 3
    assert result["bucket_seconds"] == 300
    assert result["points"] == [
        {
            "t": iso(NOW - timedelta(minutes=10)),
            "avg_ms": 200,
            "max_ms": 300,
            "checks": 5,
            "failed": 0,
        },
        {
            "t": iso(NOW - timedelta(minutes=5)),
            "avg_ms": None,
            "max_ms": None,
            "checks": 0,
            "failed": 1,
        },
    ]
    bars = result["bars"]
    assert len(bars) == 24
    assert bars[21] == {
        "start": "2026-12-11T09:00:00+00:00",
        "end": "2026-12-11T10:00:00+00:00",
        "status": "down",
        "uptime_pct": 50.0,
        "downtime_s": 1800,
    }
    assert bars[22]["status"] == "up"
    assert bars[23]["status"] == "degraded"
    assert bars[23]["uptime_pct"] == 100.0

    # Cached: the same question does not reach WatchFor again.
    await client.send_json_auto_id(
        {"type": "watchfor/history", "monitor_id": "mon_web"}
    )
    assert (await client.receive_json())["result"] == result
    mock_client.get_monitor_uptime.assert_awaited_once()

    await client.send_json_auto_id(
        {
            "type": "watchfor/history",
            "monitor_id": "mon_web",
            "range": "30d",
            "entry_id": loaded.entry_id,
        }
    )
    result = (await client.receive_json())["result"]
    assert mock_client.get_monitor_uptime.await_args.args == (
        "mon_web",
        {"period": "30d"},
    )
    assert len(result["bars"]) == 30


async def test_history_incident_titles(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Recent incidents say what happened and why, how bad, with a link."""
    mock_client.get_monitor_uptime.return_value = {
        "incidents": [
            {"id": 101, "started_at": iso(NOW - timedelta(hours=3))},
            {
                "id": 900,
                "started_at": iso(NOW - timedelta(days=2)),
                "resolved_at": iso(NOW - timedelta(days=2) + timedelta(minutes=4)),
                "severity": "warning",
            },
            {"id": 901, "started_at": iso(NOW - timedelta(days=3))},
        ]
    }
    mock_client.list_incidents.reset_mock()
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [
        Incident.from_api(
            {
                "id": 900,
                "status": "resolved",
                "severity": "warning",
                "message": "Game server latency exceeded 20 ms (Africa)",
                "monitor": {"id": "mon_api", "name": "API"},
                "rule": {"name": "Ping (Africa)"},
                "root_cause": {
                    "detected": "The server took 145 ms to answer its status query"
                },
            }
        )
    ]
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "watchfor/history", "monitor_id": "mon_api", "range": "30d"}
    )
    recent = (await client.receive_json())["result"]["recent_incidents"]
    mock_client.list_incidents.assert_awaited_once_with(
        monitor_id="mon_api", max_items=20
    )
    assert recent == [
        {
            "id": 101,
            "title": "Status code",
            # 0.6.7: WatchFor's own words only (the raw response body never).
            "reason": "HTTP 500 from origin",
            "rule_name": "Status code",
            "started_at": iso(NOW - timedelta(hours=3)),
            "resolved_at": None,
            "severity": "critical",
            "downtime_ms": None,
            "url": f"{DASH}/incidents/101",
        },
        {
            "id": 900,
            "title": "Ping (Africa)",
            "reason": "The server took 145 ms to answer its status query",
            "rule_name": "Ping (Africa)",
            "started_at": iso(NOW - timedelta(days=2)),
            "resolved_at": iso(NOW - timedelta(days=2) + timedelta(minutes=4)),
            "severity": "warning",
            "downtime_ms": None,
            "url": f"{DASH}/incidents/900",
        },
        {
            "id": 901,
            "title": None,
            "reason": None,
            "rule_name": None,
            "started_at": iso(NOW - timedelta(days=3)),
            "resolved_at": None,
            "severity": None,
            "downtime_ms": None,
            "url": f"{DASH}/incidents/901",
        },
    ]

    # WatchFor can't list them: the times still show, without words.
    mock_client.list_incidents.side_effect = WatchForError("down")
    await client.send_json_auto_id(
        {"type": "watchfor/history", "monitor_id": "mon_web", "range": "30d"}
    )
    recent = (await client.receive_json())["result"]["recent_incidents"]
    assert [r["title"] for r in recent] == ["Status code", None, None]
    mock_client.list_incidents.side_effect = None

    # The other ranges share the monitor's list (one request a minute).
    mock_client.list_incidents.reset_mock()
    mock_client.list_incidents.side_effect = None
    mock_client.get_monitor_uptime.return_value = {
        "incidents": [{"id": 900, "started_at": iso(NOW - timedelta(hours=1))}]
    }
    await client.send_json_auto_id(
        {"type": "watchfor/history", "monitor_id": "mon_api", "range": "24h"}
    )
    recent = (await client.receive_json())["result"]["recent_incidents"]
    assert recent[0]["title"] == "Ping (Africa)"
    mock_client.list_incidents.assert_not_awaited()
    # A minute later it is asked again.
    with patch(
        "custom_components.watchfor.history.time.monotonic",
        return_value=time.monotonic() + 61,
    ):
        await client.send_json_auto_id(
            {"type": "watchfor/history", "monitor_id": "mon_api", "range": "7d"}
        )
        await client.receive_json()
    asked = [
        c
        for c in mock_client.list_incidents.await_args_list
        if c.kwargs.get("monitor_id") == "mon_api"
    ]
    assert len(asked) == 1

    # Only open (known) incidents: nothing more to ask.
    mock_client.list_incidents.reset_mock()
    mock_client.get_monitor_uptime.return_value = {
        "incidents": [{"id": 101, "started_at": iso(NOW)}]
    }
    await client.send_json_auto_id(
        {"type": "watchfor/history", "monitor_id": "mon_ssl", "range": "30d"}
    )
    assert (await client.receive_json())["result"]["recent_incidents"][0]["title"]
    mock_client.list_incidents.assert_not_awaited()


async def test_history_titles_count_against_the_budget(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """With the minute's budget spent, rows keep their times, without words."""
    from custom_components.watchfor.history import (  # noqa: PLC0415
        DATA_BUDGET,
        FETCHES_PER_MINUTE,
        _listed_incidents,
    )

    hass.data[DATA_BUDGET] = [time.monotonic()] * FETCHES_PER_MINUTE
    mock_client.list_incidents.reset_mock()
    for on_demand in (False, True):
        assert (
            await _listed_incidents(hass, loaded, "mon_api", on_demand=on_demand) == {}
        )
    mock_client.list_incidents.assert_not_awaited()


async def test_history_errors_and_budget(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Errors are returned as data; a card's bars at most 14 fetches a minute (0.7.3)."""
    client = await hass_ws_client(hass)
    mock_client.get_monitor_uptime.side_effect = [
        WatchForError("nope", code="forbidden"),
        WatchForError("down"),
    ]
    for code in ("forbidden", "unavailable"):
        await client.send_json_auto_id(
            {"type": "watchfor/history", "monitor_id": "mon_api", "range": "7d"}
        )
        result = (await client.receive_json())["result"]
        assert result == {"monitor_id": "mon_api", "range": "7d", "error": code}

    mock_client.get_monitor_uptime.side_effect = None
    mock_client.get_monitor_uptime.return_value = {}
    for n in range(12):
        await client.send_json_auto_id(
            {"type": "watchfor/history", "monitor_id": f"m{n}"}
        )
        result = (await client.receive_json())["result"]
        assert "error" not in result
        assert result["points"] == []
        assert result["incident_count"] == 0
    await client.send_json_auto_id({"type": "watchfor/history", "monitor_id": "m99"})
    result = (await client.receive_json())["result"]
    assert result["error"] == "rate_limited"
    assert result["retry_after"] == 60


async def test_history_cache_is_bounded(
    hass: HomeAssistant, loaded: MockConfigEntry, mock_client: MockClient
) -> None:
    """The cache keeps at most 64 answers."""
    from custom_components.watchfor import history  # noqa: PLC0415

    mock_client.get_monitor_uptime.return_value = {}
    for n in range(70):
        hass.data.pop(history.DATA_BUDGET, None)
        await history.async_get_history(hass, loaded, f"m{n}", "24h")
    assert len(hass.data[history.DATA_CACHE]) == 64


async def test_history_unknown_monitor_with_two_entries(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """With several organizations the monitor must be known to one of them."""
    second = MockConfigEntry(
        domain=DOMAIN,
        title="Second",
        unique_id="org_two",
        data=entry_data(**{CONF_ORGANIZATION_ID: "org_two"}, heartbeats={}),
        options=entry_options(
            presets={
                "alive": False,
                "backups": False,
                "device_health": False,
                "system_health": False,
            },
            watches=[],
        ),
    )
    await setup_entry(hass, second)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/history", "monitor_id": "ghost"})
    response = await client.receive_json()
    assert response["success"] is False
    assert response["error"]["code"] == "not_found"

    mock_client.get_monitor_uptime.return_value = {}
    await client.send_json_auto_id(
        {"type": "watchfor/history", "monitor_id": "mon_api"}
    )
    assert (await client.receive_json())["success"] is True

    await client.send_json_auto_id({"type": "watchfor/status"})
    entries = (await client.receive_json())["result"]["entries"]
    assert [e["organization"]["id"] for e in entries] == ["org_acme", "org_two"]


def test_downsample() -> None:
    """Long series are merged to at most 120 points (weighted averages)."""
    points = [
        {
            "t": n,
            "avg_ms": 100 if n % 2 else None,
            "max_ms": n,
            "checks": 1,
            "failed": n % 3 == 0,
        }
        for n in range(250)
    ]
    merged = downsample(points)
    assert len(merged) == 84
    assert merged[0] == {"t": 0, "avg_ms": 100, "max_ms": 2, "checks": 3, "failed": 1}
    empty = downsample([{"t": n, "avg_ms": None, "checks": None} for n in range(3)], 1)
    assert empty == [{"t": 0, "avg_ms": None, "max_ms": None, "checks": 0, "failed": 0}]
    assert downsample(points[:5]) == points[:5]


def test_build_bars() -> None:
    """Bars split the range; critical time is downtime, warnings degrade."""
    bars = build_bars([], "7d", NOW)
    assert len(bars) == 28
    assert {b["status"] for b in bars} == {"up"}
    assert bars[-1]["end"] == NOW.isoformat()


async def test_subscription_survives_reload(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The card keeps getting updates after the integration reloads."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/subscribe_status"})
    assert (await client.receive_json())["success"] is True
    assert (await client.receive_json())["type"] == "event"

    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_client.get_summary.return_value = make_summary(fleet={"health_score": 42})
    await loaded.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()

    scores = []
    await client.send_json_auto_id({"type": "ping"})
    while (message := await client.receive_json())["type"] != "pong":
        scores.extend(e["health_score"] for e in message["event"]["entries"])
    assert 42 in scores


async def test_subscription_pushes_once_reloaded(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """QA (real HA): an options change from the card (Ignore, Stop ignoring)
    reloads the entry; its first payload is pushed as soon as the entry is
    loaded, never only at WatchFor's next poll (the card waited 87 s)."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/subscribe_status"})
    assert (await client.receive_json())["success"] is True
    assert (await client.receive_json())["type"] == "event"

    # What the reloaded entry reads at setup: different from before.
    mock_client.get_summary.return_value = make_summary(fleet={"health_score": 42})
    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    scores = []
    await client.send_json_auto_id({"type": "ping"})
    while (message := await client.receive_json())["type"] != "pong":
        scores.extend(e["health_score"] for e in message["event"]["entries"])
    assert 42 in scores


async def test_subscription_quiet_while_entry_unloaded(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Between unload and setup the card keeps its last payload."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/subscribe_status"})
    assert (await client.receive_json())["success"] is True
    assert (await client.receive_json())["type"] == "event"
    assert await hass.config_entries.async_unload(loaded.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)
    await client.send_json_auto_id({"type": "ping"})
    assert (await client.receive_json())["type"] == "pong"


# ------------------------------------------------- 0.7: access, Homes, limit


async def test_payload_tells_the_access(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    """write, home_only or read: the card hides what the connection can't do."""
    runtime = loaded.runtime_data
    assert build_entry_payload(hass, loaded)["access"] == "write"
    runtime.can_write = False
    runtime.home_only = True
    payload = build_entry_payload(hass, loaded)
    assert payload["access"] == "home_only"
    # Home health only (admins-only monitors): still said.
    assert home_health_only(payload)["access"] == "home_only"
    runtime.home_only = False
    assert build_entry_payload(hass, loaded)["access"] == "read"
    runtime.can_write = True


async def test_payload_when_homes_are_not_available(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: Any
) -> None:
    """POST /homes said 404: no home, and the card says why nothing is sent."""
    from custom_components.watchfor.api import WatchForNotFoundError  # noqa: PLC0415

    mock_client.create_home.side_effect = WatchForNotFoundError("x", status=404)
    data = entry_data()
    data.pop("home")
    entry = await setup_entry(hass, make_config_entry(data=data))
    payload = build_entry_payload(hass, entry)
    assert payload["home"] is None
    assert payload["homes_unavailable"] is True
    hidden = home_health_only(payload)
    assert (hidden["home"], hidden["homes_unavailable"]) == (None, True)
    # Registered later (the daily ask): no longer unavailable.
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    home = entry.runtime_data.heartbeats.home
    home._register_after = None
    await home.async_register()
    await hass.async_block_till_done(wait_background_tasks=True)
    payload = build_entry_payload(hass, entry)
    assert payload["homes_unavailable"] is False
    assert payload["home"]["monitor_id"] == "hb_home"


async def test_payload_names_the_watches_over_the_limit(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: Any
) -> None:
    """66 checks for a home of 64: the last two watches, by name, never sent."""
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    hass.states.async_set("sensor.t", "20")
    watches = [
        {
            "id": f"w{n:02d}",
            "name": f"Room {n:02d}",
            "target": {"entity_id": ["sensor.t"]},
            "condition": "above",
            "value": "30",
        }
        for n in range(66)
    ]
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(presets={"alive": True}, watches=watches)
        ),
    )
    home = build_entry_payload(hass, entry)["home"]
    assert home["check_limit"] == 64
    assert home["over_limit"] == ["Room 64", "Room 65"]
    assert home_health_only(build_entry_payload(hass, entry))["home"]["over_limit"] == [
        "Room 64",
        "Room 65",
    ]
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_too_many_checks_{entry.entry_id}"
    )
    assert issue is not None
    assert issue.translation_placeholders == {
        "count": "2",
        "limit": "64",
        "watches": "Room 64, Room 65",
    }


async def test_what_a_person_opens_finds_room(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A big dashboard's bars spend their share; a dialog's fetches still load (0.7.3).

    The owner's dashboard spent the whole minute on 24 h bars and the one
    server they clicked said "Many charts were read in the last minute". The
    bars may use 14 of the 20; what a person opens the rest, never more than
    the 20 in all.
    """
    from custom_components.watchfor.history import (  # noqa: PLC0415
        BACKGROUND_SHARE,
        DATA_BUDGET,
        FETCHES_PER_MINUTE,
    )

    hass.data[DATA_BUDGET] = []
    client = await hass_ws_client(hass)
    mock_client.get_monitor_uptime.return_value = {}
    answers = []
    for n in range(BACKGROUND_SHARE + 6):
        await client.send_json_auto_id(
            {"type": "watchfor/history", "monitor_id": f"bar{n}"}
        )
        answers.append((await client.receive_json())["result"])
    assert sum("error" not in a for a in answers) == BACKGROUND_SHARE
    assert {a["error"] for a in answers[BACKGROUND_SHARE:]} == {"rate_limited"}
    assert all(0 < a["retry_after"] <= 60 for a in answers[BACKGROUND_SHARE:])
    # The dialog's history and the latest check still load.
    await client.send_json_auto_id(
        {
            "type": "watchfor/history",
            "monitor_id": "mon_api",
            "range": "30d",
            "on_demand": True,
        }
    )
    assert "error" not in (await client.receive_json())["result"]
    await client.send_json_auto_id({"type": "watchfor/latest", "monitor_id": "mon_ssl"})
    assert "error" not in (await client.receive_json())["result"]
    # A burst of clicks still keeps to the total.
    for n in range(FETCHES_PER_MINUTE):
        await client.send_json_auto_id(
            {
                "type": "watchfor/history",
                "monitor_id": f"d{n}",
                "range": "7d",
                "on_demand": True,
            }
        )
        last = (await client.receive_json())["result"]
    assert last["error"] == "rate_limited"
    assert len(hass.data[DATA_BUDGET]) == FETCHES_PER_MINUTE
    # A bar asked while the clicks fill the minute waits for its own share.
    await client.send_json_auto_id({"type": "watchfor/history", "monitor_id": "late"})
    assert (await client.receive_json())["result"]["error"] == "rate_limited"
