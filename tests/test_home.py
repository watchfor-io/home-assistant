"""One home, one channel (0.6.0): home mode, the claim and the sender."""

from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta
import json
import time
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor.api import (
    Home,
    HomeClaim,
    HomePingAnswer,
    WatchForConflictError,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    WatchForValidationError,
)
from custom_components.watchfor.const import (
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_CRITICAL_SAFETY,
    CONF_BATTERY_THRESHOLD,
    CONF_HEARTBEATS,
    CONF_HOME,
    CONF_PRESETS,
    CONF_WATCHES,
    DOMAIN,
    VERSION,
)
from custom_components.watchfor.home import (
    MIN_GAP_SECONDS,
    MODE_HOME,
    MODE_LEGACY,
    check_defs,
    install_facts,
    legacy_claim,
    registration_body,
    watch_group,
)
from custom_components.watchfor.watches import WatchSpec

from .conftest import (
    SERVER,
    WATCH_KEY,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .home_contract import sender_issues

HOME_ID = "3c2b1a09-8f7e-4d6c-b5a4-938271605f4e"
HOME_URL = "https://ingest.watchfor.io/p/home-token-0123456789"
HOME_DASHBOARD = f"{SERVER}/dashboard/organization/homes/{HOME_ID}"


def home_entry_data(**home: Any) -> dict[str, Any]:
    """An entry in home mode (claimed, active)."""
    data = entry_data()
    data[CONF_HOME] = {
        "id": HOME_ID,
        "monitor_id": "hb_alive",
        "ping_url": HOME_URL,
        "state": "active",
        "alive_seconds": 60,
        "silence_seconds": 300,
        "dashboard_url": HOME_DASHBOARD,
        "claim": "linked",
        "mode": MODE_HOME,
        # The versions it last told WatchFor: these (0.6.4).
        "sent_facts": install_facts(),
        **home,
    }
    return data


def make_home(**fields: Any) -> Home:
    """A Home as POST /homes answers."""
    claim = fields.pop("claim", None)
    return Home(
        id=HOME_ID,
        monitor_id=fields.pop("monitor_id", "hb_alive"),
        state=fields.pop("state", "active"),
        alive_seconds=fields.pop("alive_seconds", 60),
        silence_seconds=300,
        dashboard_url=HOME_DASHBOARD,
        ping_url=fields.pop("ping_url", HOME_URL),
        claim=HomeClaim(claim) if claim else None,
        created_at=fields.pop("created_at", None),
        created=fields.pop("created", False),
        # None: an older server's answer (no list); a test passes what it needs.
        features=(
            tuple(features)
            if (features := fields.pop("features", None)) is not None
            else None
        ),
    )


@pytest.fixture
def home_ping(mock_client: MockClient) -> Generator[AsyncMock]:
    """Patch the home's pings (alive and reports); the home exists."""
    mock_client.get_home.side_effect = None
    mock_client.get_home.return_value = make_home()
    ping = AsyncMock(return_value=HomePingAnswer(200, 60, "active"))
    with patch("custom_components.watchfor.home.send_home_ping", new=ping):
        yield ping


def sent(ping: AsyncMock) -> list[tuple[str, bool]]:
    """The reports sent (body, priority), in order; alive pings left out."""
    return [
        (call.args[2], bool(call.kwargs.get("priority")))
        for call in ping.call_args_list
        if call.args[2]
    ]


def last_report(ping: AsyncMock) -> dict[str, Any]:
    body, _ = sent(ping)[-1]
    assert sender_issues(body) == []
    return json.loads(body)


def check(doc: dict[str, Any], key: str) -> dict[str, Any]:
    return next(c for c in doc["checks"] if c["key"] == key)


async def settle(hass: HomeAssistant, freezer: FrozenDateTimeFactory, s: float) -> None:
    """Move the clock on and let timers and tasks run."""
    freezer.tick(timedelta(seconds=s))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def passes(hass: HomeAssistant, freezer: FrozenDateTimeFactory, s: float) -> None:
    """``s`` seconds go by, in steps (a report waits 0.25 s after a change)."""
    for _ in range(int(s * 4)):
        await settle(hass, freezer, 0.25)


# ------------------------------------------------------------------ helpers


async def test_check_defs_and_groups(hass: HomeAssistant) -> None:
    """Presets map to named checks; watches to Safety or My watches."""
    registry = er.async_get(hass)
    leak = registry.async_get_or_create(
        "binary_sensor", "zha", "leak1", original_device_class="moisture"
    ).entity_id
    door = registry.async_get_or_create(
        "binary_sensor", "zha", "door1", original_device_class="door"
    ).entity_id
    options = entry_options(
        **{
            CONF_PRESETS: {"alive": True, "device_health": True, "zigbee": True},
            CONF_WATCHES: [
                {
                    "id": "aaaaaaaaaaaa",
                    "name": "Leak",
                    "target": {"entity_id": [leak]},
                    "condition": "state_is",
                    "value": "on",
                },
                {
                    "id": "bbbbbbbbbbbb",
                    "name": "Freezer door",
                    "target": {"entity_id": [door]},
                    "condition": "state_is",
                    "value": "on",
                },
                {
                    "id": "cccccccccccc",
                    "name": "Doors",
                    "target": {"entity_id": [door]},
                    "condition": "state_is",
                    "value": "on",
                    "group": "safety",
                    "waiting": True,
                    "waiting_since": "2026-12-12T10:00:00+00:00",
                },
            ],
        }
    )
    defs = check_defs(hass, options)
    assert [(d.key, d.group) for d in defs] == [
        ("devices_offline", "devices_offline"),
        ("batteries_low", "batteries_low"),
        ("batteries_critical", "batteries_critical"),
        ("zigbee", "devices_offline"),
        ("watch_aaaaaaaaaaaa", "safety"),
        ("watch_bbbbbbbbbbbb", "watches"),
        ("watch_cccccccccccc", "safety"),
    ]
    assert defs[-1].with_pause() == {
        "key": "watch_cccccccccccc",
        "origin": "watch",
        "group": "safety",
        "name": "Doors",
        "paused": True,
        "waiting_since": "2026-12-12T10:00:00Z",
    }
    assert watch_group(hass, WatchSpec.from_dict({"id": "x", "group": "watches"})) == (
        "watches"
    )
    assert (
        watch_group(
            hass,
            WatchSpec.from_dict(
                {"id": "x", "condition": "above", "target": {"entity_id": [leak]}}
            ),
        )
        == "watches"
    )
    body = registration_body(hass, "a" * 64, options, {"legacy_monitor_ids": {}})
    assert body["platform"] == "home_assistant"
    assert body["integration_version"] == VERSION
    assert body["claim"] == {"legacy_monitor_ids": {}}
    assert len(body["checks"]) == 7


def test_legacy_claim() -> None:
    """The online monitor becomes the home; Device health → devices offline."""
    data = entry_data()
    checks = [
        {"key": k} for k in ("backups", "system_health", "devices_offline", WATCH_KEY)
    ]
    assert legacy_claim(data, checks) == {
        "legacy_monitor_ids": {
            "backups": "hb_backups",
            "devices_offline": "hb_device_health",
            "system_health": "hb_system_health",
            WATCH_KEY: f"hb_{WATCH_KEY}",
        },
        "alive_monitor_id": "hb_alive",
    }
    # A watch removed since: not claimed (WatchFor would refuse the key).
    assert "backups" not in legacy_claim(data, checks[1:])["legacy_monitor_ids"]
    assert legacy_claim({CONF_HEARTBEATS: {}}, checks) is None
    assert legacy_claim(
        {CONF_HEARTBEATS: {"alive": {"monitor_id": "m1"}, "x": "bad"}}, checks
    ) == {"legacy_monitor_ids": {}, "alive_monitor_id": "m1"}


# -------------------------------------------------------------- home mode


async def test_home_mode_reports_everything_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """One report with every check; no ping per watch; the alive ping runs."""
    entry = await setup_entry(hass, make_config_entry(data=home_entry_data()))
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    assert len(sent(home_ping)) == 1
    assert doc["mode"] == "refresh"
    assert doc["schema"] == "watchfor.report/v3"
    assert doc["seq"] == 1
    assert len(doc["boot"]) >= 16
    assert {c["key"] for c in doc["checks"]} == {
        "backups",
        "system_health",
        "devices_offline",
        "batteries_low",
        "batteries_critical",
        WATCH_KEY,
    }
    assert check(doc, WATCH_KEY)["status"] == "ok"
    assert doc["source"]["instance"] == entry.runtime_data.heartbeats.home.instance
    assert mock_send_ping.call_count == 0
    alive = [c for c in home_ping.call_args_list if c.args[2] is None]
    assert alive
    assert alive[0].args[1] == HOME_URL
    # The checks list didn't change since registration: one PUT, remembered.
    mock_client.put_home_checks.assert_awaited_once()
    assert entry.data[CONF_HOME]["checks_sig"]


def _battery_home(hass: HomeAssistant) -> dict[str, str]:
    """Leak sensors and remotes with batteries; returns the leak sensor ids."""
    owner = MockConfigEntry(domain="shelly")
    owner.add_to_hass(hass)
    devices = dr.async_get(hass)
    registry = er.async_get(hass)
    ids: dict[str, str] = {}

    def device(name: str) -> str:
        return devices.async_get_or_create(
            config_entry_id=owner.entry_id, identifiers={("shelly", name)}, name=name
        ).id

    def entity(domain: str, uid: str, device_id: str, cls: str, state: str) -> str:
        entity_id = registry.async_get_or_create(
            domain, "shelly", uid, device_id=device_id, original_device_class=cls
        ).entity_id
        hass.states.async_set(entity_id, state)
        return entity_id

    for name, battery, leak in (
        ("Kitchen leak", "8", True),
        ("Bath leak", "4", True),
        ("Bedroom remote", "8", False),
        ("Living room remote", "4", False),
        ("Thermostat", "18", False),
        ("Hall motion", "25", False),
    ):
        device_id = device(name)
        uid = name.lower().replace(" ", "_")
        if leak:
            ids[name] = entity("binary_sensor", uid, device_id, "moisture", "off")
        entity("sensor", f"{uid}_battery", device_id, "battery", battery)
    lock = device("Door lock")
    entity("binary_sensor", "lock_battery", lock, "battery", "on")
    return ids


def _battery_options(leaks: dict[str, str], **extra: Any) -> dict[str, Any]:
    return entry_options(
        **{
            CONF_PRESETS: {"alive": True, "device_health": True},
            CONF_WATCHES: [
                {
                    "id": "aaaaaaaaaaaa",
                    "name": "Water leak",
                    "target": {"entity_id": sorted(leaks.values())},
                    "condition": "state_is",
                    "value": "on",
                    "severity": "critical",
                    "group": "safety",
                }
            ],
            **extra,
        }
    )


async def test_device_health_splits_into_three_checks(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Acceptance: leak 8 % / 4 % critical (safety), remote 8 % low, 25 % ok."""
    leaks = _battery_home(hass)
    await setup_entry(
        hass, make_config_entry(data=home_entry_data(), options=_battery_options(leaks))
    )
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    critical = check(doc, "batteries_critical")
    low = check(doc, "batteries_low")
    offline = check(doc, "devices_offline")
    assert offline["status"] == "ok"
    assert critical["status"] == "problem"
    assert {
        (i["name"], i["battery"]["pct"], i["battery"]["safety"])
        for i in critical["items"]
    } == {
        ("Kitchen leak", 8, True),
        ("Bath leak", 4, True),
        ("Living room remote", 4, False),
    }
    assert all(i["battery"]["level"] == "critical" for i in critical["items"])
    assert low["status"] == "problem"
    assert [(i["name"], i["battery"]["level"]) for i in low["items"]] == [
        ("Bedroom remote", "low"),
        ("Thermostat", "low"),
        ("Door lock", "low"),
        ("Hall motion", "ok"),
    ]
    # The binary "battery low" of the lock has no %: a level-only item.
    lock = next(i for i in low["items"] if i["name"] == "Door lock")
    assert lock["battery"] == {"level": "low", "safety": False}
    assert low["counts"] == {"problem": 3, "ok": 1}
    assert "Door lock" in low["summary"]
    assert critical["counts"] == {"problem": 3, "ok": 4}
    # Problems first: both battery checks before the OK ones.
    assert [c["status"] for c in doc["checks"][:2]] == ["problem", "problem"]
    assert doc["summary"] == (
        "test home · problems (2): Critical batteries, Low batteries"
    )


async def test_battery_limits_from_the_options(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Both levels are the person's: lower limits, fewer problems."""
    leaks = _battery_home(hass)
    options = _battery_options(
        leaks,
        **{
            CONF_BATTERY_THRESHOLD: 10,
            CONF_BATTERY_CRITICAL: 3,
            CONF_BATTERY_CRITICAL_SAFETY: 5,
        },
    )
    await setup_entry(hass, make_config_entry(data=home_entry_data(), options=options))
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    assert {i["name"] for i in check(doc, "batteries_critical")["items"]} == {
        "Bath leak"
    }
    assert {i["name"] for i in check(doc, "batteries_low")["items"] if not i["ok"]} == {
        "Kitchen leak",
        "Bedroom remote",
        "Door lock",
        "Living room remote",
    }


# ----------------------------------------------------------------- sending

LEAK = "binary_sensor.kitchen_leak"
LEAK_WATCH: dict[str, Any] = {
    "id": "aaaaaaaaaaaa",
    "name": "Water leak",
    "target": {"entity_id": [LEAK]},
    "condition": "state_is",
    "value": "on",
    "severity": "critical",
    "group": "safety",
}


async def leak_home(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, **home: Any
) -> MockConfigEntry:
    """A home with a leak watch, its first report sent."""
    created = er.async_get(hass).async_get_or_create(
        "binary_sensor",
        "shelly",
        "leak",
        original_device_class="moisture",
        suggested_object_id="kitchen_leak",
    )
    assert created.entity_id == LEAK
    hass.states.async_set(LEAK, "off")
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [LEAK_WATCH]}
    )
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(**home), options=options)
    )
    # The first report, then past the 5 s between two reports. The long
    # jump may fire a report right at its end; the steps after it wait that
    # gap out, so a change right after this goes within the test's window.
    await settle(hass, freezer, 3)
    await settle(hass, freezer, 10)
    await passes(hass, freezer, 6)
    home = entry.runtime_data.heartbeats.home
    assert time.monotonic() - home._last_attempt >= MIN_GAP_SECONDS
    return entry


async def test_no_report_while_new_options_load(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Held (new options loading): nothing goes, the next try waits the gap."""
    entry = await leak_home(hass, freezer)
    manager = entry.runtime_data.heartbeats
    home = manager.home
    count = len(sent(home_ping))
    manager._held = True
    await home._async_run()
    assert len(sent(home_ping)) == count
    assert home._wait_until == pytest.approx(time.monotonic() + MIN_GAP_SECONDS)
    manager._held = False


async def test_a_leak_goes_at_once_with_safety_priority(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A Safety change: within 3 s ± 0.5, ``priority`` and the header."""
    await leak_home(hass, freezer)
    assert len(sent(home_ping)) == 1
    hass.states.async_set(LEAK, "on")
    await passes(hass, freezer, 2.5)
    assert len(sent(home_ping)) == 1
    await passes(hass, freezer, 1)
    _, priority = sent(home_ping)[-1]
    doc = last_report(home_ping)
    assert priority is True
    assert doc["priority"] == "safety"
    assert doc["mode"] == "change"
    assert doc["seq"] == 2
    leak = check(doc, "watch_aaaaaaaaaaaa")
    assert leak["status"] == "problem"
    assert leak["severity"] == "critical"
    assert doc["checks"][0]["key"] == "watch_aaaaaaaaaaaa"
    # Dry again: an OK change (no new Safety status? it changed: priority).
    hass.states.async_set(LEAK, "off")
    await passes(hass, freezer, 6)
    doc = last_report(home_ping)
    leak = check(doc, "watch_aaaaaaaaaaaa")
    assert leak["status"] == "ok"
    # The episode rides along for 15 minutes (a lost report can't lose it).
    assert leak["last_problem"]["at"] < leak["last_problem"]["cleared_at"]
    # Every 10 minutes a refresh, without priority; after 15 minutes without
    # the episode.
    await settle(hass, freezer, 600)
    doc = last_report(home_ping)
    assert doc["mode"] == "refresh"
    assert "priority" not in doc
    assert check(doc, "watch_aaaaaaaaaaaa")["last_problem"]
    await settle(hass, freezer, 600)
    assert "last_problem" not in check(last_report(home_ping), "watch_aaaaaaaaaaaa")


async def test_a_problem_never_reported_still_reaches_watchfor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Wet and dry again while reports wait: ``last_problem`` carries it."""
    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    count = len(sent(home_ping))
    # Reports wait (a Retry-After) while the leak comes and goes.
    home._wait_until = time.monotonic() + 3600
    hass.states.async_set(LEAK, "on")
    await passes(hass, freezer, 3.5)
    hass.states.async_set(LEAK, "off")
    await passes(hass, freezer, 3.5)
    assert len(sent(home_ping)) == count
    home._wait_until = 0
    home._plan()
    await passes(hass, freezer, 1)
    doc = last_report(home_ping)
    leak = check(doc, "watch_aaaaaaaaaaaa")
    assert leak["status"] == "ok"
    assert leak["last_problem"]["summary"] == "Kitchen leak: on"


async def test_answers_of_the_ingest(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """202 waits its Retry-After; 429, 5xx and refusals retry with the newest."""
    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    # 202: kept by WatchFor (newest wins); the next change waits 37 s.
    home_ping.return_value = HomePingAnswer(
        202, 300, "active", coalesced=True, retry_after=37
    )
    hass.states.async_set(LEAK, "on")
    await passes(hass, freezer, 3.5)
    assert home.coalesced == 1
    assert home.last_result == "coalesced"
    # The alive period follows the header (also from a report's answer).
    assert entry.data[CONF_HOME]["alive_seconds"] == 300
    count = len(sent(home_ping))
    home_ping.return_value = HomePingAnswer(200, 300, "active")
    hass.states.async_set(LEAK, "off")
    await passes(hass, freezer, 10)
    assert len(sent(home_ping)) == count
    await passes(hass, freezer, 30)
    assert len(sent(home_ping)) == count + 1
    # 429 (Valkey down at the ingest): again after Retry-After, the newest.
    home_ping.side_effect = [WatchForRateLimitError("slow", retry_after=12), None]
    hass.states.async_set(LEAK, "on")
    await passes(hass, freezer, 3.5)
    assert home.last_error == "rate_limited"
    home_ping.side_effect = None
    await passes(hass, freezer, 13)
    assert home.last_result == "published"
    assert check(last_report(home_ping), "watch_aaaaaaaaaaaa")["status"] == "problem"
    # Unreachable and 5xx: again in 30 s.
    for error in (
        WatchForConnectionError("down"),
        WatchForError("bad gateway", status=502),
    ):
        home_ping.side_effect = error
        home.request_change()
        await passes(hass, freezer, 6)
        assert home.last_result == "not_sent"
        home_ping.side_effect = None
        await passes(hass, freezer, 31)
        assert home.last_result == "published"
    # A refusal (4xx): backs off, doubling.
    home_ping.side_effect = WatchForError("bad", status=400)
    home.request_change()
    await passes(hass, freezer, 6)
    assert home.last_error == "400"
    assert home._backoff == 30
    home.request_change()
    await passes(hass, freezer, 31)
    assert home._backoff == 60
    home_ping.side_effect = None
    await passes(hass, freezer, 61)
    assert home._backoff == 0


async def test_the_client_budget(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """20 general reports a minute; Safety news may use the 4 reserved ones."""
    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    now = time.monotonic()
    home._general.extend([now] * 20)
    count = len(sent(home_ping))
    home.request_change()
    await passes(hass, freezer, 6)
    # No safety news: it waits for the general budget (coalesced locally).
    assert len(sent(home_ping)) == count
    hass.states.async_set(LEAK, "on")
    await passes(hass, freezer, 4)
    assert len(sent(home_ping)) == count + 1
    assert sent(home_ping)[-1][1] is True
    # Safety reserve used up as well: the change waits, newest only.
    home._safety.extend([time.monotonic()] * 4)
    hass.states.async_set(LEAK, "off")
    await passes(hass, freezer, 10)
    assert len(sent(home_ping)) == count + 1
    await passes(hass, freezer, 60)
    assert len(sent(home_ping)) == count + 2
    assert check(last_report(home_ping), "watch_aaaaaaaaaaaa")["status"] == "ok"


# ------------------------------------------------------- claim and legacy


async def legacy_setup(hass: HomeAssistant) -> MockConfigEntry:
    """A 0.5 entry: a monitor per watch (alive + 4 watches)."""
    return await setup_entry(hass, make_config_entry())


async def test_no_homes_keeps_a_monitor_per_watch(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """``/homes`` → 404: legacy mode, nothing lost; asked again after 6 h."""
    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    entry = await legacy_setup(hass)
    body = mock_client.create_home.await_args.args[0]
    assert body["claim"]["alive_monitor_id"] == "hb_alive"
    assert body["claim"]["legacy_monitor_ids"]["devices_offline"] == "hb_device_health"
    assert mock_client.create_home.await_args.kwargs["idempotency_key"]
    assert CONF_HOME not in entry.data
    assert mock_send_ping.call_count > 0
    assert home_ping.call_count == 0
    await settle(hass, freezer, 3600)
    assert mock_client.create_home.await_count == 1
    await settle(hass, freezer, 6 * 3600)
    assert mock_client.create_home.await_count == 2


async def test_refusals_and_outages_retry(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A refusal waits 6 h, an outage 30 min; an answer without a home: nothing."""
    mock_client.create_home.side_effect = WatchForValidationError("bad", status=400)
    await legacy_setup(hass)
    await settle(hass, freezer, 3600)
    assert mock_client.create_home.await_count == 1
    mock_client.create_home.side_effect = WatchForConnectionError("down")
    await settle(hass, freezer, 6 * 3600)
    assert mock_client.create_home.await_count == 2
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(ping_url="")
    await settle(hass, freezer, 31 * 60)
    assert mock_client.create_home.await_count == 3


async def test_claim_linked_and_active_switches_to_one_channel(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Acceptance: alive + watches upgrade with one POST /homes; then one channel."""
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(claim="linked")
    entry = await legacy_setup(hass)
    await settle(hass, freezer, 1)
    assert mock_client.create_home.await_count == 1
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    assert entry.runtime_data.heartbeats.home.active
    pings = mock_send_ping.call_count
    await settle(hass, freezer, 700)
    assert mock_send_ping.call_count == pings
    assert {c["key"] for c in last_report(home_ping)["checks"]} >= {
        "devices_offline",
        WATCH_KEY,
    }


async def test_a_deferred_claim_keeps_legacy_until_the_home_is_active(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Waiting for a slot: legacy pings go on, the home's alive ping tells."""
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        claim="deferred", state="waiting_for_slot"
    )
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    home_ping.return_value = HomePingAnswer(200, 180, "waiting_for_slot")
    entry = await legacy_setup(hass)
    await settle(hass, freezer, 1)
    assert entry.data[CONF_HOME]["mode"] == MODE_LEGACY
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_waiting_for_slot_{entry.entry_id}"
    )
    alive = [c for c in home_ping.call_args_list if c.args[2] is None]
    assert alive
    assert sent(home_ping) == []
    pings = mock_send_ping.call_count
    await settle(hass, freezer, 600)
    assert mock_send_ping.call_count > pings
    # Asked again after 30 minutes (still deferred).
    await settle(hass, freezer, 1200)
    assert mock_client.create_home.await_count == 2
    # A slot: the next alive answer says active; WatchFor confirms; one channel.
    home_ping.return_value = HomePingAnswer(200, 60, "active")
    mock_client.get_home.return_value = make_home(state="active")
    await settle(hass, freezer, 181)
    await settle(hass, freezer, 1)
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_waiting_for_slot_{entry.entry_id}"
    )


async def test_a_blocked_claim_changes_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """409 claim_blocked: no home; monitors per watch go on; Repairs says why."""
    mock_client.create_home.side_effect = WatchForConflictError(
        "claim_blocked",
        status=409,
        code="conflict",
        reason="claim_blocked",
        details={
            "claim_result": {
                "status": "blocked",
                "blocked": [
                    {
                        "key": "backups",
                        "monitor_id": "hb_backups",
                        "reason": "recipients",
                    }
                ],
            }
        },
    )
    entry = await legacy_setup(hass)
    await settle(hass, freezer, 1)
    assert CONF_HOME not in entry.data
    issue_id = f"home_claim_blocked_{entry.entry_id}"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert "notifications" in issue.translation_placeholders["reason"]
    assert home_ping.call_count == 0
    pings = mock_send_ping.call_count
    await settle(hass, freezer, 600)
    assert mock_send_ping.call_count > pings
    # Fixed in WatchFor; asked again after 6 hours: linked, one channel.
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(claim="linked")
    await settle(hass, freezer, 6 * 3600)
    await settle(hass, freezer, 1)
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    assert not ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


async def test_a_410_without_a_known_home_asks_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A lost answer, then 410s: POST /homes again now (it answers the claim)."""
    entry = await legacy_setup(hass)
    calls = mock_client.create_home.await_count
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(claim="linked")
    mock_send_ping.side_effect = WatchForError("gone", status=410)
    await settle(hass, freezer, 600)
    await settle(hass, freezer, 1)
    assert mock_client.create_home.await_count == calls + 1
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"heartbeat_missing_{entry.entry_id}_backups"
    )


async def test_fresh_registration_goes_straight_to_one_channel(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Nothing to keep fed (no monitor could be made): home mode at once."""
    mock_client.create_heartbeat.side_effect = WatchForForbiddenError(
        "Plan limit reached", status=403
    )
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(state="waiting_first_report")
    entry = await setup_entry(
        hass, make_config_entry(data=entry_data(**{CONF_HEARTBEATS: {}}))
    )
    await settle(hass, freezer, 1)
    assert "claim" not in mock_client.create_home.await_args.args[0]
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    await settle(hass, freezer, 3)
    assert sent(home_ping)


async def test_the_home_removed_in_watchfor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Unmerged or deleted: a monitor per watch again, and Repairs offers it back."""
    entry = await leak_home(hass, freezer)
    mock_client.get_home.side_effect = WatchForNotFoundError("gone", status=404)
    home_ping.side_effect = WatchForError("gone", status=404)
    await settle(hass, freezer, 60)
    await settle(hass, freezer, 1)
    assert entry.data[CONF_HOME]["mode"] == MODE_LEGACY
    assert entry.data[CONF_HOME]["unmerged"] is True
    issue_id = f"home_unmerged_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    # Not registered again by itself (that would undo the unmerge).
    assert mock_client.create_home.await_count == 0
    # "Group again" in Repairs: registers anew (with the claim).
    from custom_components.watchfor.repairs import async_create_fix_flow  # noqa: PLC0415

    flow = await async_create_fix_flow(hass, issue_id, {"entry_id": entry.entry_id})
    flow.hass = hass
    result = await flow.async_step_init()
    assert result["type"] == "form"
    home_ping.side_effect = None
    mock_client.get_home.side_effect = None
    result = await flow.async_step_init({})
    assert result["type"] == "create_entry"
    await settle(hass, freezer, 1)
    assert mock_client.create_home.await_count == 1
    flow = await async_create_fix_flow(hass, issue_id, {"entry_id": "nope"})
    flow.hass = hass
    assert (await flow.async_step_init({}))["type"] == "abort"


# ---------------------------------------------------------- schedule watch

COFFEE = "input_boolean.coffee"
SCHEDULE_WATCH: dict[str, Any] = {
    "id": "dddddddddddd",
    "name": "Morning coffee",
    "target": {"entity_id": [COFFEE]},
    "condition": "happens_by",
    "deadline": "07:00",
    "trigger": "state",
}


async def test_a_missed_deadline_is_a_problem_until_it_happens(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Acceptance: a deadline missed while running → ``event_missing``."""
    freezer.move_to("2026-12-14T14:00:00+00:00")  # 06:00 in US/Pacific
    hass.states.async_set(COFFEE, "off")
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [SCHEDULE_WATCH]}
    )
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(), options=options)
    )
    await settle(hass, freezer, 3)
    key = "watch_dddddddddddd"
    first = check(last_report(home_ping), key)
    assert first["status"] == "ok"
    assert first["summary"] == "Expected by 07:00"
    # 07:01 passes without coffee.
    for _ in range(63):
        await settle(hass, freezer, 60)
    missed = check(last_report(home_ping), key)
    assert missed["status"] == "problem"
    assert missed["summary"] == "Did not happen by 07:00"
    assert missed["items"][0]["kind"] == "event_missing"
    assert missed["items"][0]["since"] == "2026-12-14T15:00:00Z"
    # Still a problem after a reload (remembered), until it happens.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass, freezer, 1)
    assert check(last_report(home_ping), key)["status"] == "problem"
    hass.states.async_set(COFFEE, "on")
    await passes(hass, freezer, 6)
    happened = check(last_report(home_ping), key)
    assert happened["status"] == "ok"
    assert happened["summary"].startswith("Happened")
    # The next morning it happened in time: no problem at 07:01.
    freezer.move_to("2026-12-15T14:30:00+00:00")
    hass.states.async_set(COFFEE, "off")
    await passes(hass, freezer, 2)
    for _ in range(35):
        await settle(hass, freezer, 60)
    assert check(last_report(home_ping), key)["status"] == "ok"


# ------------------------------------------------------------- the rest


async def test_the_alive_ping(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Every alive period; the period follows the header; 429 waits; 404 stops."""
    from custom_components.watchfor.home import async_get_home_pinger  # noqa: PLC0415

    entry = await leak_home(hass, freezer)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    assert pinger.pings_sent == 1

    def alive() -> int:
        return sum(1 for c in home_ping.call_args_list if c.args[2] is None)

    await settle(hass, freezer, 60)
    assert alive() == 2
    home_ping.return_value = HomePingAnswer(200, 180, "active")
    await settle(hass, freezer, 60)
    assert pinger.period == 180
    assert entry.data[CONF_HOME]["alive_seconds"] == 180
    await settle(hass, freezer, 120)
    assert alive() == 3
    await settle(hass, freezer, 60)
    assert alive() == 4
    home_ping.side_effect = WatchForRateLimitError("slow", retry_after=600)
    await settle(hass, freezer, 180)
    assert pinger.last_error == "rate_limited"
    count = alive()
    await settle(hass, freezer, 300)
    assert alive() == count
    home_ping.side_effect = WatchForConnectionError("down")
    await settle(hass, freezer, 301)
    assert pinger.last_error is not None
    home_ping.side_effect = WatchForError("gone", status=404)
    mock_client.get_home.side_effect = WatchForError("down", status=503)
    await settle(hass, freezer, 180)
    assert pinger.missing
    # The home itself is still there (a read failed): nothing changes.
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    diag = entry.runtime_data.heartbeats.home.diagnostics()
    assert diag["mode"] == MODE_HOME
    assert diag["alive_last_error"] == "404"
    # Disabled entry: the ping stops by itself at its next turn.
    home_ping.side_effect = None
    pinger.missing = False
    pinger._schedule(1)
    await hass.config_entries.async_set_disabled_by(
        entry.entry_id,
        __import__(
            "homeassistant.config_entries", fromlist=["ConfigEntryDisabler"]
        ).ConfigEntryDisabler.USER,
    )
    await hass.async_block_till_done()


async def test_verdicts_of_waiting_silent_and_undecided_watches(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Waiting → paused; silent (sensor removed) → OK; a moment's doubt keeps."""
    from custom_components.watchfor.watches import WatchResult  # noqa: PLC0415

    entry = await leak_home(hass, freezer)
    manager = entry.runtime_data.heartbeats
    home = manager.home
    runner = manager.runners["watch_aaaaaaaaaaaa"]
    now = __import__("homeassistant.util.dt", fromlist=["utcnow"]).utcnow()
    runner.result = WatchResult(None, "Waiting for a sensor", waiting=True)
    assert home.checks_of(runner, now)[0].status == "paused"
    runner.result = WatchResult(None, "Removed", silent=True, gone="all")
    silent = home.checks_of(runner, now)[0]
    assert silent.status == "ok"
    runner.result = WatchResult(None, "", hold=True)
    assert home.checks_of(runner, now)[0].status == "ok"
    home._tracks.clear()
    assert home.checks_of(runner, now)[0].status == "unknown"
    runner.result = WatchResult(None, "starting")
    assert home.checks_of(runner, now)[0].status == "unknown"
    runner.result = WatchResult(
        False, "Gone", gone="all", gone_only=True, severity="notify"
    )
    gone = home.checks_of(runner, now)[0]
    assert gone.cause == "sensors_gone"
    assert gone.severity == "notify"
    assert gone.fix_url.startswith("https://my.home-assistant.io/")
    runner.result = None
    assert home.checks_of(runner, now)[0].status == "unknown"
    # A key the options don't have (removed meanwhile): no check.
    runner.key = "watch_ffffffffffff"
    assert home.checks_of(runner, now) == []
    runner.key = "watch_aaaaaaaaaaaa"


async def test_check_sync_and_home_reads(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """PUT /checks only on change; errors keep going; a read-only key can't."""
    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    assert mock_client.put_home_checks.await_count == 1
    await home.async_sync_checks()
    assert mock_client.put_home_checks.await_count == 1
    home._set_data(checks_sig="old")
    mock_client.put_home_checks.side_effect = WatchForError("down", status=500)
    await home.async_sync_checks()
    assert entry.data[CONF_HOME]["checks_sig"] == "old"
    # A state read: waiting for a slot shows in Repairs; an outage changes nothing.
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    await home._async_verify(force=True)
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_waiting_for_slot_{entry.entry_id}"
    )
    mock_client.get_home.side_effect = WatchForError("down", status=503)
    await home._async_verify(force=True)
    await home._async_verify()
    assert entry.data[CONF_HOME]["state"] == "waiting_for_slot"
    # A 404 while homes are switched off (the token works): nothing changes,
    # the list is sent again later.
    mock_client.put_home_checks.side_effect = WatchForNotFoundError("x", status=404)
    await home.async_sync_checks()
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    assert home._checks_retry_at is not None
    # The home gone while syncing (the token is gone too): legacy mode.
    home_ping.side_effect = WatchForError("gone", status=404)
    await home.async_sync_checks()
    await hass.async_block_till_done()
    assert entry.data[CONF_HOME]["mode"] == MODE_LEGACY


async def test_planned_restart_covers_the_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """One maintenance window, on the home monitor only."""
    entry = await leak_home(hass, freezer)
    manager = entry.runtime_data.heartbeats
    await manager._on_stop(None)
    kwargs = mock_client.create_maintenance_window.await_args.kwargs
    assert kwargs["monitor_ids"] == ["hb_alive"]
    assert manager._own_monitors() == ["hb_alive"]
    entry.runtime_data.heartbeats.home._set_data(monitor_id="")
    assert manager._own_monitors() == []


async def test_registration_names_and_keys(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Names go cleaned (never empty); each attempt has its own key."""
    hass.config.location_name = "  \u200b "
    options = entry_options(
        **{
            CONF_PRESETS: {"alive": True},
            CONF_WATCHES: [{**LEAK_WATCH, "name": "\u200b\u200b"}],
        }
    )
    await setup_entry(hass, make_config_entry(options=options))
    body = mock_client.create_home.await_args.args[0]
    assert body["name"] == "Home"
    assert body["checks"][0]["name"] == "watch_aaaaaaaaaaaa"
    first = mock_client.create_home.await_args.kwargs["idempotency_key"]
    await settle(hass, freezer, 7 * 3600)
    assert mock_client.create_home.await_args.kwargs["idempotency_key"] != first


async def test_the_first_report_waits_three_seconds_after_load(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A new boot's first report: at least 3 s after the load (contract)."""
    await setup_entry(hass, make_config_entry(data=home_entry_data()))
    await settle(hass, freezer, 2)
    assert sent(home_ping) == []
    await settle(hass, freezer, 1.5)
    assert len(sent(home_ping)) == 1
