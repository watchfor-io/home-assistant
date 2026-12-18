"""0.6.4: the versions WatchFor shows follow an update; no System health at a restart."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.watchfor.api import WatchForError
from custom_components.watchfor.const import CONF_HOME, VERSION
from custom_components.watchfor.home import install_facts
from custom_components.watchfor.watches import SystemHealthEvaluator

from .conftest import MockClient, make_config_entry, setup_entry
from .test_home import (  # noqa: F401
    home_entry_data,
    home_ping,
    make_home,
    settle,
    unregistered_setup,
)


async def test_an_update_sends_the_versions_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Started with another version than last told: POST /homes, no claim."""
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    entry = await setup_entry(
        hass,
        make_config_entry(data=home_entry_data(sent_facts=["0.6.2", "2026.12.1"])),
    )
    await settle(hass, freezer, 5)
    mock_client.create_home.assert_awaited_once()
    body = mock_client.create_home.await_args.args[0]
    assert body["integration_version"] == VERSION
    assert "claim" not in body
    assert entry.data[CONF_HOME]["sent_facts"] == install_facts()
    assert "mode" not in entry.data[CONF_HOME]


async def test_the_same_versions_send_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Told already: no POST at a start."""
    await setup_entry(hass, make_config_entry(data=home_entry_data()))
    await settle(hass, freezer, 5)
    mock_client.create_home.assert_not_awaited()


async def test_a_refused_post_is_tried_at_the_next_start(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Not delivered: what was sent last stays, so the next start sends it."""
    mock_client.create_home.side_effect = WatchForError("down", status=503)
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(sent_facts=["0.6.2", "x"]))
    )
    await settle(hass, freezer, 5)
    mock_client.create_home.assert_awaited_once()
    assert entry.data[CONF_HOME]["sent_facts"] == ["0.6.2", "x"]


async def test_registering_remembers_the_versions(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The registration's POST told them: the next start sends nothing more."""
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    entry = await unregistered_setup(hass)
    await settle(hass, freezer, 5)
    assert entry.data[CONF_HOME]["sent_facts"] == install_facts()


async def test_an_old_update_waits_out_a_restart(hass: HomeAssistant) -> None:
    """Pending for weeks: not counted until 5 minutes after the start (0.6.5)."""
    start = dt_util.utcnow()
    hass.states.async_set("update.core", "on", {"latest_version": "2027.1.0"})
    hass.set_state(CoreState.starting)
    try:
        evaluator = SystemHealthEvaluator(hass, "system_health", "System", {})
    finally:
        hass.set_state(CoreState.running)
    evaluator.ha_started(start)
    evaluator.memory.data["updates"] = {
        "update.core": {
            "version": "2027.1.0",
            "since": (start - timedelta(days=40)).isoformat(),
        }
    }
    held = evaluator.evaluate(start + timedelta(minutes=1))
    assert held.ok is None
    assert held.until == start + timedelta(minutes=5)
    later = evaluator.evaluate(start + timedelta(minutes=6))
    assert later.ok is False
    assert "2027.1.0" in later.reason
