"""0.6.1: private mode without a home (Homes off) names no place either."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest

from custom_components.watchfor.api import WatchForError, WatchForNotFoundError
from custom_components.watchfor.const import (
    CONF_NAMES_PRIVATE,
    CONF_OUTSIDE_MONITORS,
    CONF_PRIVATE_MODE,
)
from custom_components.watchfor.heartbeats import monitor_name

from .conftest import (
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import settle


@pytest.fixture(autouse=True)
def _location(hass: HomeAssistant) -> None:
    hass.config.location_name = "12 Oak Street"


def renames(mock_client: MockClient) -> dict[str, str]:
    return {
        c.args[0]: c.args[1].get("name")
        for c in mock_client.update_monitor.await_args_list
    }


async def test_turning_private_on_renames_every_monitor(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Monitors per watch: "Home · …", generic watch names, no rule text."""
    options = entry_options(**{CONF_PRIVATE_MODE: True})
    entry = await setup_entry(hass, make_config_entry(options=options))
    await settle(hass, freezer, 5)
    names = renames(mock_client)
    assert names["hb_alive"] == "Home · Home Assistant online"
    assert names["hb_watch_abc123"] == "Home · Watch 1"
    assert all(n.startswith("Home · ") for n in names.values())
    bodies = [c.args[1] for c in mock_client.update_monitor.await_args_list]
    assert "Oak" not in json.dumps(bodies)
    assert "Freezer" not in json.dumps(bodies)
    assert entry.data[CONF_NAMES_PRIVATE] is True
    # The v1 reports name no place either.
    sent = [c.args[3] for c in mock_send_ping.await_args_list if c.args[3]]
    assert sent
    assert all("Oak" not in b for b in sent)
    # Next start: nothing to rename.
    mock_client.update_monitor.reset_mock()
    await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass, freezer, 5)
    assert not renames(mock_client)


async def test_turning_private_off_gives_the_names_back(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Back to the location and the watches' own names."""
    data = entry_data(**{CONF_NAMES_PRIVATE: True})
    await setup_entry(hass, make_config_entry(data=data))
    await settle(hass, freezer, 5)
    names = renames(mock_client)
    assert names["hb_alive"] == "12 Oak Street · Home Assistant online"
    assert names["hb_watch_abc123"] == "12 Oak Street · Freezer"


async def test_standard_mode_renames_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Never private: names stay as they are; the mode is remembered."""
    entry = await setup_entry(hass, make_config_entry())
    await settle(hass, freezer, 5)
    assert not renames(mock_client)
    assert entry.data[CONF_NAMES_PRIVATE] is False


async def test_a_refused_rename_is_tried_at_the_next_start(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Best effort: logged; a monitor already gone counts as done."""
    calls = 0

    async def update(monitor_id: str, body: dict) -> object:
        nonlocal calls
        calls += 1
        if monitor_id == "hb_backups":
            raise WatchForNotFoundError("gone", status=404)
        if monitor_id == "hb_alive":
            raise WatchForError("no", status=500)
        return None

    mock_client.update_monitor.side_effect = update
    entry = await setup_entry(
        hass, make_config_entry(options=entry_options(**{CONF_PRIVATE_MODE: True}))
    )
    await settle(hass, freezer, 5)
    assert calls >= 2
    assert "Could not rename a WatchFor monitor for private mode" in caplog.text
    assert CONF_NAMES_PRIVATE not in entry.data


async def test_outside_checks_swap_their_home_part(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The from-outside checks, read from WatchFor: "12 Oak Street · …" ↔ "Home · …".

    One that can't be read is tried again at the next start.
    """
    from custom_components.watchfor.api import Monitor  # noqa: PLC0415

    data = entry_data(**{CONF_OUTSIDE_MONITORS: ["out_http", "out_ssl", "out_gone"]})
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=data, options=entry_options(**{CONF_PRIVATE_MODE: True})
        ),
    )
    await settle(hass, freezer, 5)
    manager = entry.runtime_data.heartbeats
    names = {
        "out_http": "12 Oak Street · Remote access (HTTPS)",
        "out_ssl": "Someone else's name",
    }

    async def get_monitor(monitor_id: str) -> Monitor:
        if monitor_id not in names:
            raise WatchForNotFoundError("gone", status=404)
        return Monitor.from_api({"id": monitor_id, "name": names[monitor_id]})

    mock_client.get_monitor.side_effect = get_monitor
    mock_client.update_monitor.reset_mock()
    assert await manager._async_rename_outside(True) is False  # out_gone: again
    assert renames(mock_client) == {"out_http": "Home · Remote access (HTTPS)"}
    names["out_http"] = "Home · Remote access (HTTPS)"
    del names["out_ssl"]
    names["out_ssl"] = "Home · Certificate"
    mock_client.update_monitor.reset_mock()
    entry.data[CONF_OUTSIDE_MONITORS].remove("out_gone")
    assert await manager._async_rename_outside(False) is True
    assert renames(mock_client) == {
        "out_http": "12 Oak Street · Remote access (HTTPS)",
        "out_ssl": "12 Oak Street · Certificate",
    }


def test_names_by_mode(hass: HomeAssistant) -> None:
    """The one rule: "Home" in private mode."""
    private = entry_options(**{CONF_PRIVATE_MODE: True})
    assert monitor_name(hass, "Maintenance") == "12 Oak Street · Maintenance"
    assert monitor_name(hass, "Maintenance", private) == "Home · Maintenance"
    assert monitor_name(hass, "Maintenance", entry_options()) == (
        "12 Oak Street · Maintenance"
    )


async def test_a_private_restart_window_without_a_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The window HA opens on stop: "Home · Home Assistant restart"."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(**{CONF_NAMES_PRIVATE: True}),
            options=entry_options(**{CONF_PRIVATE_MODE: True}),
        ),
    )
    await settle(hass, freezer, 5)
    assert entry.runtime_data.heartbeats._restart_window_name() == (
        "Home · Home Assistant restart"
    )
