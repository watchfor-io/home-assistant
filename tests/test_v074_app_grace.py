"""0.7.4: an app that should start at boot, stopped, inside its 20 minutes.

The owner's Home Assistant restarted at 15:30; System health's start hold
ended, the dashboard said "OK" while the Paradox Alarm Interface app was
stopped (since 15:35), and WatchFor's warning came at 15:56. Now System
health is "checking" on the card for those minutes, naming the app and when
it is told; WatchFor is still told OK until then (by design: 20 minutes, as
Home Assistant reads "start at boot" again only every 15).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.watchfor.addons import STOPPED_AFTER, AddonWatch
from custom_components.watchfor.heartbeats import HeartbeatManager
from custom_components.watchfor.watches import (
    PENDING_STARTING,
    Grace,
    HealthNews,
    SystemHealthEvaluator,
)

from .conftest import NOW, MockClient, make_config_entry, setup_entry
from .test_v072_system_health import _app, supervised  # noqa: F401

PARADOX = "a0d7b954_paradox"


def _paradox(supervised: dict[str, Any], state: str = "stopped") -> None:  # noqa: F811
    supervised["addons"] = {
        PARADOX: _app("Paradox Alarm Interface", state=state),
        "core_mosquitto": _app("Mosquitto broker", state="started"),
    }
    supervised["refresh"]()


async def test_the_owners_restart(
    hass: HomeAssistant,
    supervised: dict[str, Any],  # noqa: F811
) -> None:
    """Held while Home Assistant starts; then "hasn't started yet", until when."""
    _paradox(supervised)
    watch = AddonWatch(hass, {})
    t0 = dt_util.utcnow()
    # The start hold (System health is checking anyway): no grace of its own.
    news = watch.news(t0, True, "en")
    assert news.held is True
    assert news.grace is None
    held_end = t0 + timedelta(minutes=5)
    watch.news(held_end, True, "en")
    # The hold over: what the card says instead of "OK".
    news = watch.news(held_end + timedelta(minutes=1), False, "en")
    assert news.items == ()
    assert news.held is False
    assert news.grace == Grace(
        "Paradox Alarm Interface",
        "not started yet",
        held_end + STOPPED_AFTER,
        "app_not_started",
        1,
    )
    # Running: nothing.
    _paradox(supervised, "started")
    assert watch.news(held_end + timedelta(minutes=2), False, "en").grace is None
    # Stopped again later: "stopped", 20 minutes from then.
    _paradox(supervised)
    later = held_end + timedelta(minutes=3)
    news = watch.news(later, False, "lt")
    assert news.grace is not None
    assert (news.grace.kind, news.grace.what) == ("app_stopped", "sustabdyta")
    assert news.grace.until == later + STOPPED_AFTER


async def test_a_reload_never_says_not_started(
    hass: HomeAssistant,
    supervised: dict[str, Any],  # noqa: F811
) -> None:
    """Set up while Home Assistant runs: an app stopped is "stopped"."""
    _paradox(supervised)
    watch = AddonWatch(hass, {})
    news = watch.news(dt_util.utcnow(), False, "en")
    assert news.grace is not None
    assert (news.grace.kind, news.grace.what) == ("app_stopped", "stopped")


async def test_several_apps_and_one_reported(
    hass: HomeAssistant,
    supervised: dict[str, Any],  # noqa: F811
) -> None:
    """Named together, the earliest time; one reported is a row, not a grace."""
    supervised["addons"] = {
        PARADOX: _app("Paradox Alarm Interface"),
        "core_mosquitto": _app("Mosquitto broker"),
    }
    supervised["refresh"]()
    watch = AddonWatch(hass, {})
    t0 = dt_util.utcnow()
    watch.news(t0, True, "en")
    news = watch.news(t0 + timedelta(minutes=1), False, "en")
    assert news.grace is not None
    assert news.grace.name == "Mosquitto broker, Paradox Alarm Interface"
    assert news.grace.count == 2
    assert news.grace.until == t0 + STOPPED_AFTER
    # Due, the Supervisor's own word not in yet: still in its grace, now.
    gate = asyncio.Event()
    supervised["gate"] = gate
    due = t0 + STOPPED_AFTER + timedelta(minutes=1)
    news = watch.news(due, False, "en")
    assert news.items == ()
    assert news.grace is not None
    assert news.grace.until == due
    # Confirmed; Paradox started meanwhile: Mosquitto's row, no grace.
    gate.set()
    await hass.async_block_till_done()
    supervised["addons"][PARADOX] = _app("Paradox Alarm Interface", state="started")
    supervised["refresh"]()
    news = watch.news(due + timedelta(seconds=30), False, "en")
    assert [i.key for i in news.items] == ["core_mosquitto"]
    assert news.grace is None


async def test_system_health_is_checking_not_ok(hass: HomeAssistant) -> None:
    """OK to WatchFor with the grace for the card; a problem or the hold wins."""
    system = SystemHealthEvaluator(hass, "system_health", "System health", {})
    system.memory = MagicMock(data={})
    now = dt_util.utcnow()
    grace = Grace(
        "Paradox Alarm Interface", "not started yet", now, "app_not_started", 1
    )
    news = HealthNews(grace=grace)
    system.sources = [lambda *_: news]
    result = system.evaluate(now)
    assert (result.ok, result.reason, result.grace) == (
        True,
        "No pending updates, repairs or failing integrations",
        grace,
    )
    # Something else is a problem: failing, as before.
    system.sources = [lambda *_: news, lambda *_: HealthNews(lines=("Bad",))]
    result = system.evaluate(now)
    assert (result.ok, result.reason) == (False, "Bad")
    # Held by the start: checking after the start, as before.
    system.sources = [lambda *_: HealthNews(held=True, grace=grace)]
    result = system.evaluate(now)
    assert (result.ok, result.pending) == (None, PENDING_STARTING)


CARD_FIXTURE = (
    Path(__file__).parents[1] / "frontend" / "test" / "fixtures" / "v074-app-grace.json"
)
# What the card reads of a watch in its grace (the rest is the harness's own).
GRACE_FIELDS = (
    "id",
    "state",
    "reason",
    "problems",
    "items",
    "pending",
    "pending_until",
    "grace_until",
    "grace_name",
    "grace_what",
    "grace_kind",
    "grace_count",
)


async def test_the_card_gets_the_app_grace(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    supervised: dict[str, Any],  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """System health grey on the card: which app, in what words, until when.

    Kept in frontend/test/fixtures for the card's tests and the harness (run
    with WATCHFOR_WRITE_FIXTURES=1 to write it again); times as minutes from
    the look.
    """
    found: dict[str, Any] = {}
    freezer.move_to(NOW)
    _paradox(supervised)
    entry = await setup_entry(hass, make_config_entry())
    manager: HeartbeatManager = entry.runtime_data.heartbeats
    runner = manager.runners["system_health"]
    for case, lang, booting, apps in (
        ("not_started", "en", True, [PARADOX]),
        ("not_started", "lt", True, [PARADOX]),
        ("stopped", "en", False, [PARADOX]),
        ("two", "en", True, [PARADOX, "core_mosquitto"]),
    ):
        hass.config.language = lang
        supervised["addons"] = {
            PARADOX: _app("Paradox Alarm Interface"),
            "core_mosquitto": _app(
                "Mosquitto broker",
                state="stopped" if "core_mosquitto" in apps else "started",
            ),
        }
        supervised["refresh"]()
        watch = AddonWatch(hass, {})
        manager.addons = watch
        runner.evaluator.sources = [watch.news]  # type: ignore[attr-defined]
        # The owner's case: the start hold ends 5 minutes in; looked at 6 min.
        watch.news(NOW, booting, lang)
        watch.news(NOW + timedelta(minutes=5), booting, lang)
        at = NOW + timedelta(minutes=6)
        runner.result = runner.evaluator.evaluate(at)
        (shown,) = [w for w in manager.watches_payload() if w["id"] == "system_health"]
        assert manager._card_state(runner) == "unknown"
        assert shown["pending"] == "grace"
        assert shown["grace_kind"] == (
            "app_stopped" if case == "stopped" else "app_not_started"
        )
        assert shown["grace_count"] == len(apps)
        # Its clock starts when the hold ends (a reload: at the first look).
        started = NOW + timedelta(minutes=5) if booting else NOW
        assert shown["grace_until"] == (started + STOPPED_AFTER).isoformat()
        picked = {k: shown[k] for k in GRACE_FIELDS if k in shown}
        for key in ("pending_until", "grace_until"):
            picked[key] = (datetime.fromisoformat(picked[key]) - at) // timedelta(
                minutes=1
            )
        found[f"{case}_{lang}"] = picked
    hass.config.language = "en"
    assert found["not_started_en"]["grace_name"] == "Paradox Alarm Interface"
    assert found["two_en"]["grace_name"] == "Mosquitto broker, Paradox Alarm Interface"
    if os.environ.get("WATCHFOR_WRITE_FIXTURES"):
        CARD_FIXTURE.write_text(
            json.dumps(found, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    assert json.loads(CARD_FIXTURE.read_text(encoding="utf-8")) == found
