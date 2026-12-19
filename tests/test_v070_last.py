"""0.7.0 last push: a reload inside the start's hold, a quiet options save."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.watchfor.const import CONF_RESTART_GRACE_MINUTES
from custom_components.watchfor.home import _Track, key_map
from custom_components.watchfor.home_report import STATUS_PROBLEM

from .conftest import (
    FREEZER_ENTITY,
    NOW,
    MockClient,
    make_config_entry,
    setup_entry,
)
from .test_home import home_ping, sent  # noqa: F401


async def test_a_reload_inside_the_start_hold_keeps_it(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """QA (qa070n): restart, then an options save shortening the grace.

    A check that was a problem before the start stays "starting" through the
    reload until the hold set at the start ends (never the shorter one): no
    "OK" is sent that WatchFor would resolve on. (0.7.1: its sensor has no
    real reading yet, so the hold doesn't end early.)
    """
    freezer.move_to(NOW)
    hass.set_state(CoreState.starting)
    hass.states.async_set(FREEZER_ENTITY, "unknown")
    entry = await setup_entry(hass, make_config_entry())
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = entry.runtime_data.heartbeats
    home = manager.home
    booted = manager.booted_at
    assert booted is not None
    until = booted + manager.restart_grace
    runner_key, key = next(
        (r, c) for r, c in key_map(entry.options).items() if c.startswith("watch_")
    )
    home._tracks[key] = _Track(status=STATUS_PROBLEM, since=dt_util.utcnow())
    home.observe(manager.runners[runner_key])
    assert home._latest[key].pending == "starting"
    # A minute later: the grace is shortened (15 → 5 minutes), a reload.
    freezer.tick(timedelta(minutes=1))
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_RESTART_GRACE_MINUTES: 5}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = entry.runtime_data.heartbeats
    home = manager.home
    assert manager.booted_at == booted
    assert home._tracks[key].status == STATUS_PROBLEM
    # Six minutes after the start (past the new 5 minutes): still held.
    freezer.move_to(booted + timedelta(minutes=6))
    now = dt_util.utcnow()
    assert home._start_until(now) == until
    home.observe(manager.runners[runner_key])
    assert (home._latest[key].status, home._latest[key].pending) == (
        "unknown",
        "starting",
    )
    count = len(sent(home_ping))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    for body, _ in sent(home_ping)[count:]:
        doc = json.loads(body)
        check: dict[str, Any] = next(c for c in doc["checks"] if c["key"] == key)
        assert check["status"] != "ok"
    # The hold set at the start ends: the verdict as it is.
    freezer.move_to(until + timedelta(seconds=2))
    home.observe(manager.runners[runner_key])
    assert home._latest[key].status == "ok"


async def test_a_new_poll_interval_is_applied_in_place(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """QA: poll interval 60 → 61: no reload, no PUT, no Activity, no flap."""
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

    from .test_options_flow import _configure, _finish, _open, _schema  # noqa: PLC0415

    entry = await setup_entry(hass, make_config_entry())
    # Saved once as the form has it (its defaults stored): that one reloads.
    result = await _open(hass, entry, "advanced")
    defaults = {
        name: key.default()
        for name, key in _schema(result).items()
        if callable(getattr(key, "default", None)) and key.default() is not None
    }
    await _finish(hass, await _configure(hass, result, defaults))
    heartbeats = entry.runtime_data.heartbeats
    mock_client.put_home_checks.reset_mock()
    mock_client.create_home.reset_mock()
    states: list[str] = []

    def flap(event: Any) -> None:
        new = event.data.get("new_state")
        if new is not None and new.state in ("unavailable", "unknown"):
            states.append(event.data["entity_id"])

    unsub = hass.bus.async_listen("state_changed", flap)
    result = await _open(hass, entry, "advanced")
    await _finish(
        hass, await _configure(hass, result, {**defaults, "poll_interval": 61})
    )
    unsub()
    assert entry.options["poll_interval"] == 61
    # The same running watches (never a reload): the coordinator follows.
    assert entry.runtime_data.heartbeats is heartbeats
    assert entry.runtime_data.coordinator.update_interval == timedelta(seconds=61)
    mock_client.put_home_checks.assert_not_awaited()
    mock_client.create_home.assert_not_awaited()
    assert states == []
    assert er.async_get(hass)


async def test_a_reload_never_drops_the_host_check(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """QA: every save wrote "homeChecksRemoved: host resources" (it wasn't).

    The host's source is known before the home compares its checks, so a
    reload that changes no check sends no list at all.
    """
    from unittest.mock import patch  # noqa: PLC0415

    from custom_components.watchfor.const import CONF_SHOW_HOSTS  # noqa: PLC0415

    from .conftest import entry_data, home_data  # noqa: PLC0415
    from .test_v070_host import FakePsutil  # noqa: PLC0415

    with (
        patch(
            "custom_components.watchfor.host._load_psutil", return_value=FakePsutil()
        ),
        patch(
            "homeassistant.helpers.system_info.async_get_system_info",
            AsyncMock(return_value={"installation_type": "Home Assistant Container"}),
        ),
    ):
        entry = await setup_entry(
            hass,
            make_config_entry(
                data=entry_data(home=home_data(features=["host_resources"]))
            ),
        )
        assert mock_client.put_home_checks.await_count >= 1
        listed = {c["key"] for c in mock_client.put_home_checks.await_args.args[1]}
        assert "host_resources" in listed
        mock_client.put_home_checks.reset_mock()
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_SHOW_HOSTS: False}
        )
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    for call in mock_client.put_home_checks.await_args_list:
        assert "host_resources" in {c["key"] for c in call.args[1]}
    mock_client.put_home_checks.assert_not_awaited()


async def test_the_problem_since_the_home_has(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A watch's problem as WatchFor was told (its start), else nothing."""
    entry = await setup_entry(hass, make_config_entry())
    home = entry.runtime_data.heartbeats.home
    runner_key, key = next(
        (r, c) for r, c in key_map(entry.options).items() if c.startswith("watch_")
    )
    home._tracks[key] = _Track(status="ok")
    assert home.problem_since(runner_key) is None
    since = NOW - timedelta(hours=5)
    home._tracks[key] = _Track(status=STATUS_PROBLEM, problem_since=since)
    assert home.problem_since(runner_key) == since
    assert home.problem_since("nothing") is None
