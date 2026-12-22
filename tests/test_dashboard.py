"""The WatchFor dashboard: added by the person, never by WatchFor (0.7.3).

HACS review: Lovelace's dashboards collection is private to Home Assistant,
so WatchFor no longer creates or deletes a sidebar dashboard. After setup a
note says how to add it (Settings › Dashboards › Add dashboard › WatchFor);
a dashboard an earlier version added is the person's and stays.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.const import DATA_FRESH_SETUP, DOMAIN
from custom_components.watchfor.dashboard import (
    DASHBOARDS_PATH,
    NOTICE_DASHBOARD,
    STORE_KEY,
)

from .conftest import (
    ORG_ID,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)

STRATEGY = {"strategy": {"type": "custom:watchfor"}}
INTEGRATION = Path(__file__).parent.parent / "custom_components" / DOMAIN


async def _call(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    msg: dict[str, Any],
    token: str | None = None,
) -> Any:
    client = await (
        hass_ws_client(hass) if token is None else hass_ws_client(hass, token)
    )
    await client.send_json_auto_id(msg)
    answer = await client.receive_json()
    assert answer["success"], answer
    return answer["result"]


async def _notes(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> dict[str, dict[str, Any]]:
    notes = await _call(hass, hass_ws_client, {"type": "persistent_notification/get"})
    return {n["notification_id"]: n for n in notes}


@pytest.fixture(autouse=True)
async def notifications(hass: HomeAssistant) -> None:
    """Notifications as in a real installation."""
    assert await async_setup_component(hass, "persistent_notification", {})


def test_no_private_lovelace_access() -> None:
    """The integration reaches into no other integration's dashboards."""
    for path in INTEGRATION.rglob("*.py"):
        source = path.read_text()
        assert "components.lovelace" not in source, path
        assert "storage_collection" not in source, path
        assert '"websocket_api"' not in source, path


def test_no_private_hass_data_of_other_integrations() -> None:
    """0.7.3 (HACS review): the Supervisor's store and the automations only
    through their integrations' public helpers."""
    for path in INTEGRATION.rglob("*.py"):
        source = path.read_text()
        assert "hassio_store" not in source, path
        assert "automation.const" not in source, path
        assert "DATA_COMPONENT" not in source, path


async def test_fresh_setup_says_how_to_add_it(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Right after the config flow: a note with a link to Settings › Dashboards."""
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    await setup_entry(hass, make_config_entry())
    note = (await _notes(hass, hass_ws_client))[NOTICE_DASHBOARD]
    assert note["title"] == "Add your WatchFor dashboard"
    assert note["message"] == (
        f"Open [Settings › Dashboards]({DASHBOARDS_PATH}), press **Add dashboard**, "
        "pick **WatchFor** and press **Create**. It builds itself from your home "
        "and your WatchFor monitors, with what needs attention at the top."
    )


async def test_the_note_speaks_the_home_language(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """In Home Assistant's language, with its own words for the buttons."""
    hass.config.language = "lt"
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    await setup_entry(hass, make_config_entry())
    note = (await _notes(hass, hass_ws_client))[NOTICE_DASHBOARD]
    assert note["title"] == "Pridėkite WatchFor skydelį"
    assert (
        "[Nustatymai › Prietaisų skydeliai](/config/lovelace/dashboards)"
        in (note["message"])
    )
    assert "**Pridėti prietaisų skydelį**" in note["message"]
    assert "**Sukurti**" in note["message"]


async def test_a_restart_or_reload_says_nothing(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Only a new setup brings the note (an upgrade or a restart doesn't)."""
    entry = await setup_entry(hass, make_config_entry())
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert NOTICE_DASHBOARD not in await _notes(hass, hass_ws_client)


async def test_opening_the_dashboard_dismisses_it(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Any user opening the WatchFor dashboard: the note has done its job."""
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    await setup_entry(hass, make_config_entry())
    assert NOTICE_DASHBOARD in await _notes(hass, hass_ws_client)
    result = await _call(
        hass,
        hass_ws_client,
        {"type": "watchfor/dashboard_opened"},
        hass_read_only_access_token,
    )
    assert result == {"dismissed": "add_dashboard"}
    assert NOTICE_DASHBOARD not in await _notes(hass, hass_ws_client)
    # Again (another page): nothing left to dismiss, no error.
    result = await _call(hass, hass_ws_client, {"type": "watchfor/dashboard_opened"})
    assert result == {"dismissed": "add_dashboard"}


async def test_the_note_goes_with_the_last_organization(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Removing one of two organizations keeps it; removing the last drops it."""
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    entry = await setup_entry(hass, make_config_entry())
    other = make_config_entry(data=entry_data(organization_id="org_other"))
    other.add_to_hass(hass)
    assert await hass.config_entries.async_remove(other.entry_id)
    await hass.async_block_till_done()
    assert NOTICE_DASHBOARD in await _notes(hass, hass_ws_client)
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert NOTICE_DASHBOARD not in await _notes(hass, hass_ws_client)


@pytest.mark.parametrize("sidebar", [True, False])
async def test_a_dashboard_an_earlier_version_added_stays(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    sidebar: bool,
) -> None:
    """0.7.2 → 0.7.3: the /watchfor dashboard is the person's; never touched.

    Not when the old option is off (0.7.2 removed it then), not when WatchFor
    is removed (0.7.2 removed it then too).
    """
    assert await async_setup_component(hass, "lovelace", {})
    item = await _call(
        hass,
        hass_ws_client,
        {
            "type": "lovelace/dashboards/create",
            "url_path": "watchfor",
            "title": "WatchFor",
            "icon": "mdi:pulse",
            "allow_single_word": True,
        },
    )
    await _call(
        hass,
        hass_ws_client,
        {"type": "lovelace/config/save", "url_path": "watchfor", "config": STRATEGY},
    )
    entry = make_config_entry(
        data=entry_data(dashboard_id=item["id"]),
        options=entry_options(sidebar_dashboard=sidebar),
    )
    await setup_entry(hass, entry)
    # The old keys stay as stored (a downgrade finds them), never read.
    assert entry.data["dashboard_id"] == item["id"]
    assert entry.options["sidebar_dashboard"] is sidebar
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    dashboards = await _call(hass, hass_ws_client, {"type": "lovelace/dashboards/list"})
    assert [d["url_path"] for d in dashboards] == ["watchfor"]
    config = await _call(
        hass, hass_ws_client, {"type": "lovelace/config", "url_path": "watchfor"}
    )
    assert config == STRATEGY


async def test_setup_adds_no_dashboard(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A new install: no dashboard appears by itself (the person adds it)."""
    assert await async_setup_component(hass, "lovelace", {})
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    await setup_entry(hass, make_config_entry())
    assert await _call(hass, hass_ws_client, {"type": "lovelace/dashboards/list"}) == []


# ------------------------------------------- 0.7.4: a dashboard already there


def other_organization(**data: Any) -> MockConfigEntry:
    """A second organization's entry (its own unique id)."""
    entry = make_config_entry(data=entry_data(organization_id="org_other", **data))
    return MockConfigEntry(
        domain=DOMAIN,
        title="Other",
        unique_id="org_other",
        data=dict(entry.data),
        options=dict(entry.options),
        version=1,
        minor_version=2,
    )


async def test_no_note_once_a_dashboard_was_opened(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A WatchFor dashboard opened here: another organization's setup says nothing.

    0.7.3 known: the note came after every setup, also with a WatchFor
    dashboard there; a tab opened before it never hid it.
    """
    await setup_entry(hass, make_config_entry())
    await _call(hass, hass_ws_client, {"type": "watchfor/dashboard_opened"})
    opened = hass_storage[STORE_KEY]["data"]["opened"]
    # Again (another page): remembered once, from the first time.
    await _call(hass, hass_ws_client, {"type": "watchfor/dashboard_opened"})
    assert hass_storage[STORE_KEY]["data"] == {"opened": opened}
    hass.data[DATA_FRESH_SETUP] = {"org_other"}
    await setup_entry(hass, other_organization())
    assert NOTICE_DASHBOARD not in await _notes(hass, hass_ws_client)


async def test_no_note_after_a_restart_either(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """What was remembered is read from storage."""
    hass_storage[STORE_KEY] = {
        "version": 1,
        "key": STORE_KEY,
        "data": {"opened": "2026-12-20T10:00:00+00:00"},
    }
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    await setup_entry(hass, make_config_entry())
    assert NOTICE_DASHBOARD not in await _notes(hass, hass_ws_client)


async def test_no_note_beside_an_earlier_versions_dashboard(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """0.7.2 added one in the sidebar (its id kept in the entry): it is there."""
    await setup_entry(hass, make_config_entry(data=entry_data(dashboard_id="abc")))
    hass.data[DATA_FRESH_SETUP] = {"org_other"}
    await setup_entry(hass, other_organization())
    assert NOTICE_DASHBOARD not in await _notes(hass, hass_ws_client)


async def test_forgotten_with_the_last_organization(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Removed and added again: the note comes back (the card hides it if one is still there)."""
    entry = await setup_entry(hass, make_config_entry())
    await _call(hass, hass_ws_client, {"type": "watchfor/dashboard_opened"})
    assert STORE_KEY in hass_storage
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert STORE_KEY not in hass_storage
    hass.data[DATA_FRESH_SETUP] = {ORG_ID}
    await setup_entry(hass, make_config_entry())
    assert NOTICE_DASHBOARD in await _notes(hass, hass_ws_client)
