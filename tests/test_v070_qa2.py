"""0.7 QA final: an options save, Assist's words, restarts, private numbering."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest

from custom_components.watchfor.const import CONF_SHOW_HOSTS

from .conftest import MockClient
from .test_home import (  # noqa: F401
    home_ping,
    last_report,
    leak_home,
    passes,
    sent,
    settle,
)


async def test_an_options_save_is_not_a_restart(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Options saved, checks unchanged: no re-registration, no "unknown" burst.

    The reload goes on with the same boot (its count goes on) and the last
    verdicts with their since, so WatchFor's Activity shows nothing new.
    """
    entry = await leak_home(hass, freezer)
    # A problem, so the reload has something to keep (never "recovered").
    hass.states.async_set("binary_sensor.kitchen_leak", "on")
    await passes(hass, freezer, 6)
    before = last_report(home_ping)
    statuses = {c["key"]: c["status"] for c in before["checks"]}
    assert "unknown" not in statuses.values()
    mock_client.create_home.reset_mock()
    mock_client.put_home_checks.reset_mock()
    count = len(sent(home_ping))
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SHOW_HOSTS: False}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass, freezer, 1)
    await settle(hass, freezer, 65)
    after: list[dict[str, Any]] = [
        __import__("json").loads(body) for body, _ in sent(home_ping)[count:]
    ]
    assert after, "the load's first report"
    for doc in after:
        assert doc["boot"] == before["boot"]
        assert doc["seq"] > before["seq"]
        now = {c["key"]: c["status"] for c in doc["checks"]}
        assert now == statuses, now
        for c in doc["checks"]:
            assert c.get("pending") not in ("first_check", "starting")
    mock_client.create_home.assert_not_awaited()
    mock_client.put_home_checks.assert_not_awaited()


async def test_a_reload_carries_the_last_verdicts(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A reload keeps the boot, its count and the last verdicts (this process).

    A check without a verdict yet after the reload reads the last one, never
    "not checked yet"; a change of private mode, or a removed entry, starts
    afresh.
    """
    from homeassistant.util import dt as dt_util  # noqa: PLC0415

    from custom_components.watchfor.const import CONF_PRIVATE_MODE  # noqa: PLC0415
    from custom_components.watchfor.home import (  # noqa: PLC0415
        DATA_CARRY,
        async_remove_home_store,
    )

    from .conftest import make_config_entry, setup_entry  # noqa: PLC0415

    entry = await setup_entry(hass, make_config_entry())
    await passes(hass, freezer, 70)
    home = entry.runtime_data.heartbeats.home
    before = {c.key: c.status for c in home.current_checks(dt_util.utcnow())}
    boot, seq = home.boot, home.seq
    assert await hass.config_entries.async_unload(entry.entry_id)
    carry = hass.data[DATA_CARRY][entry.entry_id]
    assert (carry.boot, carry.seq) == (boot, seq)
    assert {k: c.status for k, c in carry.latest.items()} == before
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    home = entry.runtime_data.heartbeats.home
    assert home.boot == boot
    assert home.seq >= seq
    assert entry.entry_id not in hass.data[DATA_CARRY]
    # Private mode changed meanwhile: the verdicts (which may name sensors)
    # start afresh; the boot goes on.
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRIVATE_MODE: True}
    )
    hass.data[DATA_CARRY][entry.entry_id].latest["ghost"] = next(
        iter(hass.data[DATA_CARRY][entry.entry_id].latest.values())
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    home = entry.runtime_data.heartbeats.home
    assert home.boot == boot
    assert "ghost" not in home._latest
    # Removed: nothing carried.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await async_remove_home_store(hass, entry.entry_id)
    assert entry.entry_id not in hass.data[DATA_CARRY]


async def test_an_old_open_home_incident_never_flaps(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Review 3 (HIGH): one firing incident and 60 newer resolved ones.

    Read by status (firing, acknowledged), the old open one is there at
    every poll: never resolved and opened again, no events.
    """
    from datetime import timedelta  # noqa: PLC0415

    from homeassistant.core import Event  # noqa: F401, PLC0415
    from pytest_homeassistant.common import (  # noqa: PLC0415
        async_capture_events,
        async_fire_time_changed,
    )

    from custom_components.watchfor.api import Incident  # noqa: PLC0415
    from custom_components.watchfor.const import EVENT_INCIDENT  # noqa: PLC0415

    from .conftest import (  # noqa: PLC0415
        HOME_MONITOR,
        NOW,
        incident_payload,
        iso,
        make_config_entry,
        setup_entry,
    )

    def inc(number: int, status: str, minutes_ago: int) -> Incident:
        raw = incident_payload(number, status, HOME_MONITOR, "Maple Street")
        raw["rule"] = {"name": "Freezer"}
        raw["started_at"] = iso(NOW - timedelta(minutes=minutes_ago))
        return Incident.from_api(raw)

    old_open = inc(900, "firing", 6000)
    newer = [inc(1000 + n, "resolved", 100 - n) for n in range(60)]

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        rows = [old_open, *newer]
        if monitor_id := kwargs.get("monitor_id"):
            rows = [i for i in rows if i.monitor_id == monitor_id]
        if status := kwargs.get("status"):
            rows = [i for i in rows if i.status == status]
        rows.sort(key=lambda i: i.started_at, reverse=True)
        return rows[: kwargs.get("max_items", 100)]

    freezer.move_to(NOW)
    mock_client.list_incidents.side_effect = list_incidents
    entry = await setup_entry(hass, make_config_entry())
    events = async_capture_events(hass, EVENT_INCIDENT)
    seen = []
    for _ in range(7):
        freezer.tick(timedelta(seconds=61))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        seen.append(900 in entry.runtime_data.coordinator.data.incidents)
    assert all(seen), seen
    assert events == []


async def test_held_checks_say_their_verdict_when_the_hold_ends(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Review 3 (L2): "starting" ends with the hold, not when the watch next runs.

    Set up while Home Assistant starts: a check that was a problem and reads
    fine is held; one timer at the hold's end observes it again, and the
    report says OK at once.
    """
    from datetime import timedelta  # noqa: PLC0415

    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED  # noqa: PLC0415
    from homeassistant.core import CoreState  # noqa: PLC0415
    from homeassistant.util import dt as dt_util  # noqa: PLC0415
    from pytest_homeassistant.common import async_fire_time_changed  # noqa: PLC0415

    from custom_components.watchfor.home import _Track, key_map  # noqa: PLC0415
    from custom_components.watchfor.home_report import STATUS_PROBLEM  # noqa: PLC0415

    from .conftest import NOW, make_config_entry, setup_entry  # noqa: PLC0415

    freezer.move_to(NOW)
    hass.set_state(CoreState.starting)
    from custom_components.watchfor import home as home_module  # noqa: PLC0415

    scheduled: list[float] = []
    real = home_module.async_call_later

    def spy(hass_: HomeAssistant, delay: float, job: Any) -> Any:
        if getattr(job, "name", "") == "watchfor start hold":
            scheduled.append(delay)
        return real(hass_, delay, job)

    with patch.object(home_module, "async_call_later", side_effect=spy):
        entry = await setup_entry(hass, make_config_entry())
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = entry.runtime_data.heartbeats
    home = manager.home
    assert manager.booted_at is not None
    until = manager.booted_at + manager.restart_grace
    runner_key, key = next(
        (r, c) for r, c in key_map(entry.options).items() if c.startswith("watch_")
    )
    runner = manager.runners[runner_key]
    assert runner.result is not None
    assert runner.result.ok is True
    home._tracks[key] = _Track(status=STATUS_PROBLEM, since=dt_util.utcnow())
    home.observe(runner)
    assert (home._latest[key].status, home._latest[key].pending) == (
        "unknown",
        "starting",
    )
    # The card hears the same as WatchFor: "starting", until the hold's end.
    from custom_components.watchfor.websocket import build_payload  # noqa: PLC0415

    shown = next(
        w
        for w in build_payload(hass, entry.entry_id)["entries"][0]["watches"]
        if w["id"] == runner_key
    )
    assert (shown["state"], shown["pending"], shown["pending_until"]) == (
        "unknown",
        "starting",
        until.isoformat(),
    )
    # One timer at the hold's end (set at the start).
    assert scheduled, "a timer for the hold's end"
    assert scheduled[0] == pytest.approx((until - NOW).total_seconds() + 1, abs=5)
    # The hold ends: observed again at once (the watch itself didn't run).
    freezer.move_to(until + timedelta(seconds=2))
    home._hold_ended(dt_util.utcnow())
    assert home._latest[key].status == "ok"
    assert home._latest[key].pending == ""
    shown = next(
        w
        for w in build_payload(hass, entry.entry_id)["entries"][0]["watches"]
        if w["id"] == runner_key
    )
    assert shown["state"] == "ok"
    # Unloaded meanwhile: nothing more.
    home._stopped = True
    home._tracks[key] = _Track(status=STATUS_PROBLEM, since=dt_util.utcnow())
    home._hold_ended(dt_util.utcnow())
    async_fire_time_changed(hass)


async def test_a_language_change_renames_the_built_in_watches(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Home Assistant's language changed: a quiet reload in the new one.

    Any other change of the core config: nothing.
    """
    from custom_components.watchfor.const import PRESET_SYSTEM_HEALTH  # noqa: PLC0415

    from .conftest import make_config_entry, setup_entry  # noqa: PLC0415

    entry = await setup_entry(hass, make_config_entry())
    runners = entry.runtime_data.heartbeats.runners
    assert runners[PRESET_SYSTEM_HEALTH].name == "System health"
    boot = entry.runtime_data.heartbeats.home.boot
    await hass.config.async_update(location_name="Elsewhere")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.heartbeats.runners is runners
    await hass.config.async_update(language="lt")
    await hass.async_block_till_done(wait_background_tasks=True)
    runners = entry.runtime_data.heartbeats.runners
    assert runners[PRESET_SYSTEM_HEALTH].name == "Sistemos būklė"
    assert entry.runtime_data.heartbeats.home.boot == boot


@pytest.mark.parametrize(
    "lang", ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]
)
def test_the_app_qr_code_has_a_text(lang: str) -> None:
    """The QR image says what it is (alt text), in every language."""
    import re  # noqa: PLC0415

    from custom_components.watchfor import describe  # noqa: PLC0415

    text = describe.text(lang, "app_qr", url="data:image/png;base64,AA==")
    alt = re.search(r"!\[([^\]]+)\]\(data:image/png;base64,AA==\)", text)
    assert alt is not None
    assert "WatchFor" in alt.group(1)
    assert "Google Play" in alt.group(1)


async def test_waiting_and_removed_last_across_restarts(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Both told by Repairs again at every start, from the entry's own data."""
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    from custom_components.watchfor.const import CONF_HOME, DOMAIN  # noqa: PLC0415
    from custom_components.watchfor.websocket import build_payload  # noqa: PLC0415

    from .conftest import (  # noqa: PLC0415
        entry_data,
        home_data,
        make_config_entry,
        make_home,
        setup_entry,
    )

    mock_client.get_home.side_effect = None
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(state="waiting_for_slot")
    entry = await setup_entry(
        hass,
        make_config_entry(data=entry_data(home=home_data(state="waiting_for_slot"))),
    )
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"home_waiting_for_slot_{entry.entry_id}")
    payload = build_payload(hass, entry.entry_id)["entries"][0]
    assert payload["home"]["state"] == "waiting_for_slot"
    # "Home Assistant online" is pinged but not watched: never "OK".
    alive = next(w for w in payload["watches"] if w["id"] == "alive")
    assert (alive["state"], alive["pending"]) == ("unknown", "waiting_for_slot")
    removed = make_config_entry(
        data=entry_data(
            organization_id="org_two",
            **{CONF_HOME: {"removed": True, "registered": []}},
        )
    )
    removed.add_to_hass(hass)
    assert await hass.config_entries.async_setup(removed.entry_id)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, f"home_unmerged_{removed.entry_id}")


async def test_zigbee_down_since_is_kept_across_restarts(hass: HomeAssistant) -> None:
    """QA final: "since 05:31" never resets at a start (its state changed then)."""
    from homeassistant.util import dt as dt_util  # noqa: PLC0415

    from custom_components.watchfor.watches import ZigbeeEvaluator  # noqa: PLC0415

    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    was = dt_util.utcnow().replace(microsecond=0)
    kept = evaluator._clean_memory(
        {"down_since": {"z2m": was.isoformat(), "bad": "not a time"}}
    )
    assert evaluator._down_since == {"z2m": was}
    assert kept == {"down_since": {"z2m": was.isoformat()}}
    assert evaluator._clean_memory({"down_since": "junk"}) == {"down_since": {}}
    evaluator._down_since = {"z2m": was}
    evaluator._remember_down()
    assert evaluator.memory.data == {"down_since": {"z2m": was.isoformat()}}
    evaluator._remember_down()
