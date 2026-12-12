"""Tests for the WatchFor dashboard in the sidebar."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.components import websocket_api
from homeassistant.components.frontend import DATA_PANELS, async_register_built_in_panel
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import (
    CONF_DASHBOARD_ID,
    CONF_SIDEBAR_DASHBOARD,
    DOMAIN,
)
from custom_components.watchfor.dashboard import (
    async_find_watchfor_dashboards,
    async_remove_dashboard,
    async_sync_dashboard,
    dashboards_collection,
    is_watchfor_config,
)

from .conftest import MockClient, entry_data, entry_options, make_config_entry

STRATEGY = {"strategy": {"type": "custom:watchfor"}}


@pytest.fixture
async def lovelace(hass: HomeAssistant) -> Any:
    """Home Assistant's dashboards, as in a real installation."""
    assert await async_setup_component(hass, "lovelace", {})
    collection = dashboards_collection(hass)
    assert collection is not None
    return collection


def _entry(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    entry = make_config_entry(options=entry_options(**options))
    entry.add_to_hass(hass)
    return entry


async def _user_dashboard(
    hass: HomeAssistant, collection: Any, url_path: str, config: Any
) -> str:
    item = await collection.async_create_item(
        {"url_path": url_path, "title": "Mine", "allow_single_word": True}
    )
    if config is not None:
        await hass.data[LOVELACE_DATA].dashboards[url_path].async_save(config)
    return str(item["id"])


async def test_unavailable_without_dashboards(hass: HomeAssistant) -> None:
    """Without the dashboards integration nothing happens."""
    entry = _entry(hass)
    assert dashboards_collection(hass) is None
    assert await async_sync_dashboard(hass, entry) == "unavailable"
    assert await async_find_watchfor_dashboards(hass) == []
    assert await async_remove_dashboard(hass, entry) == "none"


async def test_unavailable_in_recovery_mode(hass: HomeAssistant, lovelace: Any) -> None:
    """Recovery mode never touches dashboards."""
    entry = _entry(hass)
    hass.config.recovery_mode = True
    try:
        assert await async_sync_dashboard(hass, entry) == "unavailable"
    finally:
        hass.config.recovery_mode = False


async def test_unexpected_handler(hass: HomeAssistant) -> None:
    """A create command that isn't the dashboards collection is ignored."""

    @websocket_api.websocket_command({"type": "lovelace/dashboards/create"})
    @websocket_api.async_response
    async def handler(hass: HomeAssistant, connection: Any, msg: Any) -> None:
        """Not the collection."""

    websocket_api.async_register_command(hass, handler)
    assert dashboards_collection(hass) is None


def test_is_watchfor_config() -> None:
    """Only the WatchFor strategy counts."""
    assert is_watchfor_config(STRATEGY)
    assert not is_watchfor_config({"strategy": {"type": "map"}})
    assert not is_watchfor_config({"strategy": "custom:watchfor"})
    assert not is_watchfor_config({"views": []})
    assert not is_watchfor_config(None)


async def test_create_keep_remove(hass: HomeAssistant, lovelace: Any) -> None:
    """On: one sidebar dashboard with the strategy; off: it is removed."""
    entry = _entry(hass)
    assert await async_sync_dashboard(hass, entry) == "created"
    dashboard_id = entry.data[CONF_DASHBOARD_ID]
    item = lovelace.data[dashboard_id]
    assert item["url_path"] == "watchfor"
    assert item["title"] == "WatchFor"
    assert item["icon"] == "mdi:pulse"
    assert item["show_in_sidebar"] is True
    assert item["require_admin"] is False
    assert item["mode"] == "storage"
    assert await hass.data[LOVELACE_DATA].dashboards["watchfor"].async_load(False) == (
        STRATEGY
    )
    panel = hass.data[DATA_PANELS]["watchfor"]
    assert panel.sidebar_title == "WatchFor"
    assert panel.show_in_sidebar is True
    assert await async_find_watchfor_dashboards(hass) == ["watchfor"]

    # Nothing changes while it is there.
    assert await async_sync_dashboard(hass, entry) == "kept"
    assert len(lovelace.data) == 1

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SIDEBAR_DASHBOARD: False}
    )
    assert await async_sync_dashboard(hass, entry) == "removed"
    assert CONF_DASHBOARD_ID not in entry.data
    assert "watchfor" not in hass.data[DATA_PANELS]
    assert lovelace.data == {}
    assert await async_sync_dashboard(hass, entry) == "off"


async def test_off_forgets_a_dashboard_already_gone(
    hass: HomeAssistant, lovelace: Any
) -> None:
    """Off, with our dashboard already deleted by hand: just forget it."""
    entry = _entry(hass, **{CONF_SIDEBAR_DASHBOARD: False})
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_DASHBOARD_ID: "watchfor"}
    )
    assert await async_sync_dashboard(hass, entry) == "off"
    assert CONF_DASHBOARD_ID not in entry.data


async def test_deleted_by_hand_is_not_recreated(
    hass: HomeAssistant, lovelace: Any
) -> None:
    """A person who deleted our dashboard doesn't get it back."""
    entry = _entry(hass)
    assert await async_sync_dashboard(hass, entry) == "created"
    await lovelace.async_delete_item(entry.data[CONF_DASHBOARD_ID])
    assert await async_sync_dashboard(hass, entry) == "gone"
    assert entry.options[CONF_SIDEBAR_DASHBOARD] is False
    assert CONF_DASHBOARD_ID not in entry.data
    assert lovelace.data == {}


async def test_user_dashboard_is_adopted_not_duplicated(
    hass: HomeAssistant, lovelace: Any
) -> None:
    """A WatchFor dashboard the person made: no second one, theirs untouched."""
    mine = await _user_dashboard(hass, lovelace, "dashboard-watchfor", STRATEGY)
    await _user_dashboard(hass, lovelace, "dashboard-empty", None)
    await _user_dashboard(hass, lovelace, "dashboard-other", {"views": []})
    entry = _entry(hass)
    assert await async_sync_dashboard(hass, entry) == "user_owned"
    assert CONF_DASHBOARD_ID not in entry.data
    assert "watchfor" not in hass.data[LOVELACE_DATA].dashboards

    # Turning the option off or removing the integration never touches it.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SIDEBAR_DASHBOARD: False}
    )
    assert await async_sync_dashboard(hass, entry) == "off"
    assert await async_remove_dashboard(hass, entry) == "none"
    assert mine in lovelace.data


async def test_address_taken(hass: HomeAssistant, lovelace: Any) -> None:
    """Another dashboard or panel at /watchfor: leave it alone."""
    await _user_dashboard(hass, lovelace, "watchfor", {"views": []})
    entry = _entry(hass)
    assert await async_sync_dashboard(hass, entry) == "taken"
    assert CONF_DASHBOARD_ID not in entry.data


async def test_panel_taken(hass: HomeAssistant, lovelace: Any) -> None:
    """A panel of another integration at /watchfor: nothing is created."""
    async_register_built_in_panel(hass, "iframe", frontend_url_path="watchfor")
    entry = _entry(hass)
    assert await async_sync_dashboard(hass, entry) == "taken"
    assert lovelace.data == {}


async def test_unreadable_dashboard_is_skipped(
    hass: HomeAssistant, lovelace: Any
) -> None:
    """A dashboard whose config can't be read doesn't block the search."""
    await _user_dashboard(hass, lovelace, "dashboard-broken", {"views": []})
    broken = hass.data[LOVELACE_DATA].dashboards["dashboard-broken"]
    with patch.object(
        broken, "async_load", AsyncMock(side_effect=HomeAssistantError("bad"))
    ):
        assert await async_find_watchfor_dashboards(hass) == []


async def test_remove_hands_over_to_another_organization(
    hass: HomeAssistant, lovelace: Any
) -> None:
    """Removing one organization keeps the dashboard for the other one."""
    first = _entry(hass)
    assert await async_sync_dashboard(hass, first) == "created"
    dashboard_id = first.data[CONF_DASHBOARD_ID]
    second = MockConfigEntry(
        domain=DOMAIN,
        title="Other",
        unique_id="org_other",
        data=entry_data(organization_id="org_other"),
        options=entry_options(),
    )
    second.add_to_hass(hass)
    second.mock_state(hass, ConfigEntryState.LOADED)
    try:
        assert await async_remove_dashboard(hass, first) == "handed_over"
        assert second.data[CONF_DASHBOARD_ID] == dashboard_id
        assert dashboard_id in lovelace.data
        assert await async_remove_dashboard(hass, second) == "removed"
        assert lovelace.data == {}
    finally:
        second.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_remove_when_already_gone(hass: HomeAssistant, lovelace: Any) -> None:
    """Our id points at nothing any more: nothing to remove."""
    entry = _entry(hass)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_DASHBOARD_ID: "gone"}
    )
    assert await async_remove_dashboard(hass, entry) == "none"


async def test_integration_creates_and_removes_it(
    hass: HomeAssistant,
    lovelace: Any,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Setup adds the sidebar dashboard; removing the integration removes it."""
    entry = make_config_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data[CONF_DASHBOARD_ID] in lovelace.data
    assert "watchfor" in hass.data[DATA_PANELS]

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert lovelace.data == {}
    assert "watchfor" not in hass.data[DATA_PANELS]


async def test_upgrade_with_user_dashboard_creates_none(
    hass: HomeAssistant,
    lovelace: Any,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """0.1.0 → 0.2.0 with /dashboard-watchfor: no duplicate, removal keeps it."""
    mine = await _user_dashboard(hass, lovelace, "dashboard-watchfor", STRATEGY)
    entry = make_config_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert list(lovelace.data) == [mine]
    assert CONF_DASHBOARD_ID not in entry.data

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert list(lovelace.data) == [mine]
