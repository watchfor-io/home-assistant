"""0.6.6: a home watch's own incidents (warnings too), from the home monitor's list."""

from __future__ import annotations

from collections.abc import Generator
import time
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import HomePingAnswer, WatchForError
from custom_components.watchfor.api.models import Incident
from custom_components.watchfor.const import CONF_PRIVATE_MODE
from custom_components.watchfor.history import DATA_BUDGET, FETCHES_PER_MINUTE

from .conftest import (
    HOME_MONITOR,
    WATCH_ID,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)


@pytest.fixture
def home_ping(mock_client: MockClient) -> Generator[AsyncMock]:
    """Patch the home's pings (alive and reports); the home exists."""
    ping = AsyncMock(return_value=HomePingAnswer(200, 60, "active"))
    with patch("custom_components.watchfor.home.send_home_ping", new=ping):
        yield ping


def _incident(
    incident_id: int,
    rule: str,
    *,
    severity: str = "warning",
    started: str,
    resolved: str | None = None,
    reason: str = "",
) -> Incident:
    return Incident.from_api(
        {
            "id": incident_id,
            "status": "resolved" if resolved else "firing",
            "severity": severity,
            "message": rule,
            "monitor": {"id": HOME_MONITOR, "name": "Home"},
            "rule": {"name": rule, "severity": severity},
            "started_at": started,
            "resolved_at": resolved,
            "reported_reason": reason,
        }
    )


# The owner's day: System health warned twice (one still open); the freezer
# had a critical one and its sensors went once.
OWNER = [
    _incident(
        6256,
        "System health",
        started="2026-12-18T17:52:00Z",
        reason="1 integration failing",
    ),
    _incident(6250, "Freezer", severity="critical", started="2026-12-18T15:00:00Z"),
    _incident(
        6248,
        "System health",
        started="2026-12-18T06:10:00Z",
        resolved="2026-12-18T13:35:00Z",
        reason="1 update waiting",
    ),
    _incident(6201, "Freezer: sensors gone", started="2026-12-16T08:00:00Z"),
]


async def _ws(client: Any, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def _setup(hass: HomeAssistant, **options: Any) -> None:
    await setup_entry(
        hass,
        make_config_entry(data=entry_data(), options=entry_options(**options)),
    )


async def test_system_health_lists_its_own_warnings_newest_first(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Warnings too, newest first, with a link each and one to all of them."""
    await _setup(hass)
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = OWNER
    client = await hass_ws_client(hass)
    answer = (
        await _ws(
            client, {"type": "watchfor/watch/incidents", "watch": "system_health"}
        )
    )["result"]
    assert answer["supported"] is True
    assert answer["total"] == 2
    assert [(i["id"], i["severity"], i["status"]) for i in answer["incidents"]] == [
        (6256, "warning", "firing"),
        (6248, "warning", "resolved"),
    ]
    first, second = answer["incidents"]
    assert first["resolved_at"] is None
    assert first["reason"] == "1 integration failing"
    assert second["resolved_at"].startswith("2026-12-18T13:35")
    assert first["url"].endswith("/incidents/6256")
    assert answer["all_url"].endswith("tab=incidents")
    # One read of the home monitor, the last 30 days.
    kwargs = mock_client.list_incidents.call_args.kwargs
    assert kwargs["monitor_id"] == HOME_MONITOR
    assert kwargs["since"] is not None


async def test_a_watch_keeps_its_gone_rule_and_the_read_is_shared(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """ "Freezer" and "Freezer: sensors gone"; a second watch reads the cache."""
    await _setup(hass)
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = OWNER
    client = await hass_ws_client(hass)
    await _ws(client, {"type": "watchfor/watch/incidents", "watch": "system_health"})
    reads = mock_client.list_incidents.await_count
    answer = (
        await _ws(
            client, {"type": "watchfor/watch/incidents", "watch": f"watch_{WATCH_ID}"}
        )
    )["result"]
    assert [i["id"] for i in answer["incidents"]] == [6250, 6201]
    assert mock_client.list_incidents.await_count == reads
    # A watch with no check of its own (the home itself), or none at all.
    answer = (
        await _ws(client, {"type": "watchfor/watch/incidents", "watch": "alive"})
    )["result"]
    assert (answer["supported"], answer["incidents"]) == (True, [])


async def test_private_names_match_too(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Private mode: the rule is "Watch 1", as registered."""
    await _setup(hass, **{CONF_PRIVATE_MODE: True})
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [
        _incident(1, "Watch 1", started="2026-12-18T10:00:00Z"),
        _incident(2, "Watch 2", started="2026-12-18T11:00:00Z"),
    ]
    client = await hass_ws_client(hass)
    answer = (
        await _ws(
            client, {"type": "watchfor/watch/incidents", "watch": f"watch_{WATCH_ID}"}
        )
    )["result"]
    assert [i["id"] for i in answer["incidents"]] == [1]


async def test_errors_budget_and_legacy(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """An API error and an empty budget say so; nothing loaded is not found."""
    await _setup(hass)
    mock_client.list_incidents.side_effect = WatchForError("down", code="unavailable")
    client = await hass_ws_client(hass)
    answer = (
        await _ws(
            client, {"type": "watchfor/watch/incidents", "watch": "system_health"}
        )
    )["result"]
    assert (answer["error"], answer["incidents"]) == ("unavailable", [])
    hass.data[DATA_BUDGET] = [time.monotonic()] * FETCHES_PER_MINUTE
    answer = (
        await _ws(
            client, {"type": "watchfor/watch/incidents", "watch": "system_health"}
        )
    )["result"]
    assert answer["error"] == "rate_limited"
    assert 0 < answer["retry_after"] <= 60
    answer = await _ws(
        client,
        {
            "type": "watchfor/watch/incidents",
            "watch": "system_health",
            "entry_id": "nope",
        },
    )
    assert answer["error"]["code"] == "not_found"


async def test_not_a_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Without an active home: nothing to list here."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    [entry] = hass.config_entries.async_entries("watchfor")
    # No home to report to any more (removed in WatchFor: id and token gone).
    home = {
        k: v
        for k, v in entry.data["home"].items()
        if k not in ("id", "ping_url", "state")
    }
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "home": {**home, "removed": True}}
    )
    assert entry.runtime_data.heartbeats.home.active is False
    msg = {"type": "watchfor/watch/incidents", "watch": "system_health"}
    answer = (await _ws(client, msg))["result"]
    assert (answer["supported"], answer["incidents"]) == (False, [])


def _keyed(
    incident_id: int,
    rule: str,
    metric: str,
    *,
    started: str,
    detected: str | None = None,
) -> Incident:
    """A home rule that says the check it judges (its metric), named in some language."""
    return Incident.from_api(
        {
            **({"root_cause": {"detected": detected}} if detected else {}),
            "id": incident_id,
            "status": "firing",
            "severity": "warning",
            "message": rule,
            "monitor": {"id": HOME_MONITOR, "name": "Home"},
            "rule": {"name": rule, "severity": "warning", "metric": metric},
            "started_at": started,
        }
    )


async def test_a_reason_in_the_homes_own_words_only(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """0.7.3 review: the card leads with a reason only when it is the home's own words.

    WatchFor's fixed English ("Sensors gone from Home Assistant", its line
    for an empty summary, a private home's counts) never replaces the
    check's name in the card's language.
    """
    await _setup(hass)
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [
        _keyed(
            7101,
            "Atsarginės kopijos",
            "metrics['home.check.backups.problem']",
            started="2026-12-19T22:16:00Z",
            detected="Paskutinė kopija prieš 9 d.",
        ),
        _keyed(
            7102,
            "Atsarginės kopijos",
            "metrics['home.check.backups.problem']",
            started="2026-12-19T21:16:00Z",
            detected="Home Assistant reports a problem",
        ),
        _keyed(
            7103,
            "Atsarginės kopijos: jutikliai dingo",
            "home.check.backups.gone",
            started="2026-12-19T20:16:00Z",
            detected="Sensors gone from Home Assistant",
        ),
        _keyed(
            7104,
            "Atsarginės kopijos",
            "metrics['home.check.backups.problem']",
            started="2026-12-19T19:16:00Z",
        ),
    ]
    client = await hass_ws_client(hass)
    msg = {"type": "watchfor/watch/incidents", "watch": "backups"}
    rows = (await _ws(client, msg))["result"]["incidents"]
    # 0.7.3 QA: the language its words are in (the card names it in the
    # user's when theirs differs); no deadline here.
    assert {(i["lang"], i["missed_time"]) for i in rows} == {("en", None)}
    assert [(i["id"], i["home_words"]) for i in rows] == [
        (7101, True),
        (7102, False),
        (7103, False),
        (7104, False),
    ]
    # A private home: WatchFor rebuilds its summaries (counts, in English).
    entry = hass.config_entries.async_entries("watchfor")[0]
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRIVATE_MODE: True}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    rows = (await _ws(client, msg))["result"]["incidents"]
    assert [i["home_words"] for i in rows] == [False] * 4


async def test_a_deadline_incident_says_the_time_it_missed(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """0.7.3 QA: a "must happen by" watch's incident carries the deadline it missed.

    The card words it itself (in the user's language and time format), also
    once the event happened and on closed ones: the time as the incident
    said it, a private home's (WatchFor's counts, no time) the watch's.
    """
    coffee = {
        "id": "dddddddddddd",
        "name": "Morning coffee",
        "target": {"entity_id": ["input_boolean.coffee"]},
        "condition": "happens_by",
        "deadline": "7:30",
        "trigger": "state",
    }
    other = {**coffee, "id": "eeeeeeeeeeee", "name": "Hall light", "condition": "on"}
    other.pop("deadline")
    await _setup(hass, watches=[coffee, other])
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [
        _keyed(
            7201,
            "Morning coffee",
            "metrics['home.check.watch_dddddddddddd.problem']",
            started="2026-12-19T05:35:00Z",
            detected="Neįvyko iki 06:00",
        ),
        _keyed(
            7202,
            "Morning coffee: sensors gone",
            "home.check.watch_dddddddddddd.gone",
            started="2026-12-18T05:35:00Z",
            detected="Sensors gone from Home Assistant",
        ),
        _keyed(
            7203,
            "Morning coffee",
            "metrics['home.check.watch_dddddddddddd.problem']",
            started="2026-12-17T05:35:00Z",
            detected="1 check reports a problem",
        ),
    ]
    client = await hass_ws_client(hass)
    msg = {"type": "watchfor/watch/incidents", "watch": "watch_dddddddddddd"}
    rows = (await _ws(client, msg))["result"]["incidents"]
    assert [(i["id"], i["missed_time"]) for i in rows] == [
        (7201, "06:00"),
        (7202, None),
        (7203, "07:30"),
    ]
    home = hass.config_entries.async_entries("watchfor")[0].runtime_data.heartbeats.home
    hall = _keyed(
        7204,
        "Hall light",
        "metrics['home.check.watch_eeeeeeeeeeee.problem']",
        started="2026-12-17T05:35:00Z",
        detected="Hall light: off",
    )
    assert home.missed_time(hall) is None
    gone_check = _keyed(
        7205,
        "Nothing",
        "metrics['home.check.watch_ffffffffffff.problem']",
        started="2026-12-17T05:35:00Z",
    )
    assert home.missed_time(gone_check) is None


async def test_a_watch_finds_its_incidents_by_key_after_a_rename(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """0.7.2 QA: a rule named in another language (or before a rename) is still the watch's.

    Backups' rule was made while Home Assistant spoke Lithuanian
    ("Atsarginės kopijos"); in English the dialog said "No incidents in the
    last 30 days" beside the open one. A rule says its check's key: that
    decides, never a name another check happens to share.
    """
    await _setup(hass)
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = [
        _keyed(
            7001,
            "Atsarginės kopijos",
            "metrics['home.check.backups.problem']",
            started="2026-12-19T22:16:00Z",
        ),
        # Named "Backups" (a rule of another check, by its key): not Backups'.
        _keyed(
            7002,
            "Backups",
            "metrics['home.check.system_health.problem']",
            started="2026-12-19T21:00:00Z",
        ),
        _keyed(
            7003,
            "Atsarginės kopijos: jutikliai dingo",
            "home.check.backups.gone",
            started="2026-12-18T08:00:00Z",
        ),
    ]
    client = await hass_ws_client(hass)
    backups = (
        await _ws(client, {"type": "watchfor/watch/incidents", "watch": "backups"})
    )["result"]
    assert [i["id"] for i in backups["incidents"]] == [7001, 7003]
    # 0.7.3: each row says its check, so the card leads with what happened
    # (the rule's Lithuanian name on an English card, and the other way round).
    assert {i["check_key"] for i in backups["incidents"]} == {"backups"}
    health = (
        await _ws(
            client, {"type": "watchfor/watch/incidents", "watch": "system_health"}
        )
    )["result"]
    assert [i["id"] for i in health["incidents"]] == [7002]

    # An incident event names the check by its key too (the blueprints'
    # "<home>: <check>"), in Home Assistant's words of today.
    home = hass.config_entries.async_entries("watchfor")[0].runtime_data.heartbeats.home
    assert home.check_for_rule("Atsarginės kopijos", "backups") == (
        "backups",
        "Backups",
    )
    assert home.check_for_rule("Backups", "system_health") == (
        "system_health",
        "System health",
    )
    assert home.check_for_rule("Backups", "no_such_check") is None
    assert home.check_for_rule(None, None) is None
