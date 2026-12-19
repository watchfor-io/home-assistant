"""Tests for setting up, unloading and removing a WatchFor entry."""

from __future__ import annotations

from datetime import timedelta
import time
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    OAuth2TokenRequestConnectionError,
)
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor import async_remove_config_entry_device
from custom_components.watchfor.api import (
    WatchForAuthenticationError,
    WatchForConnectionError,
    WatchForError,
)
from custom_components.watchfor.const import (
    AUTH_OAUTH,
    CONF_AUTH_TYPE,
    CONF_CLIENT_ID,
    CONF_HOME,
    CONF_ORGANIZATION_ID,
    CONF_ORGANIZATION_NAME,
    CONF_SERVER,
    DOMAIN,
)

from .conftest import (
    HOME_ID,
    HOME_URL,
    ORG_ID,
    ORG_NAME,
    SERVER,
    WATCH_KEY,
    MockClient,
    entry_data,
    entry_options,
    home_data,
    make_config_entry,
    setup_entry,
)

WATCH_KEYS = {"alive", "backups", "device_health", "system_health", WATCH_KEY}


def oauth_data(**overrides: Any) -> dict[str, Any]:
    """Data of an OAuth entry with a valid token."""
    data: dict[str, Any] = {
        CONF_AUTH_TYPE: AUTH_OAUTH,
        CONF_SERVER: SERVER,
        CONF_CLIENT_ID: "client-1",
        CONF_ORGANIZATION_ID: ORG_ID,
        CONF_ORGANIZATION_NAME: ORG_NAME,
        "auth_implementation": DOMAIN,
        "token": {
            "access_token": "oauth-access",
            "refresh_token": "oauth-refresh",
            "expires_in": 3600,
            "expires_at": time.time() + 3600,
        },
        CONF_HOME: home_data(),
    }
    data.update(overrides)
    return data


async def test_setup_and_unload(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """The organization, its monitors and hosts become devices."""
    entry = init_integration
    assert entry.state is ConfigEntryState.LOADED
    runtime = entry.runtime_data
    assert runtime.can_write is True
    assert runtime.home_only is False
    assert runtime.access == "write"
    assert runtime.can_change_home is True
    assert runtime.heartbeats.can_write is True
    assert runtime.heartbeats.home_only is False
    assert runtime.organization_id == ORG_ID
    assert runtime.organization_name == ORG_NAME

    org = device_registry.async_get_device_by_identifier(
        (DOMAIN, f"org_{ORG_ID}"), entry.entry_id
    )
    assert org is not None
    assert org.id == runtime.org_device_id
    assert org.name == f"WatchFor · {ORG_NAME}"
    assert org.configuration_url == f"{SERVER}/dashboard/organization"
    web = device_registry.async_get_device_by_identifier(
        (DOMAIN, "monitor_mon_web"), entry.entry_id
    )
    assert web is not None
    assert web.model == "Website (HTTP)"
    assert web.via_device_id == org.id
    host = device_registry.async_get_device_by_identifier(
        (DOMAIN, "host_host_1"), entry.entry_id
    )
    assert host is not None
    assert host.sw_version == "0.8.0"

    # Read-write key: a pause switch per monitor, a check button except heartbeats.
    assert hass.states.get("switch.website_monitoring").state == "on"
    assert hass.states.get("switch.nightly_job_monitoring").state == "off"
    assert hass.states.get("button.website_check_now") is not None
    assert hass.states.get("button.nightly_job_check_now") is None

    # Every watch runs (one mode): none needs a monitor of its own.
    assert set(runtime.heartbeats.runners) == WATCH_KEYS
    assert hass.services.has_service(DOMAIN, "acknowledge_incident")

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get("switch.website_monitoring").state == "unavailable"


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (
            WatchForAuthenticationError("revoked", status=401),
            ConfigEntryState.SETUP_ERROR,
        ),
        (WatchForConnectionError("down"), ConfigEntryState.SETUP_RETRY),
    ],
)
async def test_setup_errors(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_config_entry: MockConfigEntry,
    error: Exception,
    state: ConfigEntryState,
) -> None:
    """A revoked key starts reauth; a connection problem retries."""
    mock_client.get_me.side_effect = error
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is state
    flows = hass.config_entries.flow.async_progress()
    reauth = [f for f in flows if f["context"]["source"] == SOURCE_REAUTH]
    assert bool(reauth) is (state is ConfigEntryState.SETUP_ERROR)


async def test_first_refresh_auth_failure(
    hass: HomeAssistant, mock_client: MockClient, mock_config_entry: MockConfigEntry
) -> None:
    """A 401 on the first poll also starts reauth."""
    mock_client.get_summary.side_effect = WatchForAuthenticationError("nope")
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    assert any(
        f["context"]["source"] == SOURCE_REAUTH
        for f in hass.config_entries.flow.async_progress()
    )


@pytest.mark.parametrize(
    ("role", "can_write"),
    [("owner", True), ("admin", True), ("member", False)],
)
async def test_setup_oauth(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    role: str,
    can_write: bool,
) -> None:
    """OAuth entries take write access from the role in the organization."""
    mock_client.list_organizations.return_value = [
        {"id": "org_other", "role": "owner"},
        {"id": ORG_ID, "role": role},
    ]
    entry = await setup_entry(hass, make_config_entry(data=oauth_data()))
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.can_write is can_write
    assert entry.runtime_data.access == ("write" if can_write else "read")
    assert (hass.states.get("switch.website_monitoring") is not None) is can_write
    client = entry.runtime_data.client
    assert client.organization_id == ORG_ID
    # The client asks the OAuth session for the (still valid) token.
    assert await client._authorization() == "Bearer oauth-access"


async def test_setup_oauth_organization_gone(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Losing access to the organization asks to sign in again."""
    mock_client.list_organizations.return_value = [{"id": "org_other"}]
    entry = make_config_entry(data=oauth_data())
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ConfigEntryAuthFailed("expired"), WatchForAuthenticationError),
        (OAuth2TokenRequestConnectionError(domain=DOMAIN), WatchForConnectionError),
    ],
)
async def test_oauth_token_refresh_errors(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    error: Exception,
    expected: type[Exception],
) -> None:
    """Refresh failures become WatchFor errors the coordinator understands."""
    mock_client.list_organizations.return_value = [{"id": ORG_ID, "role": "owner"}]
    entry = await setup_entry(hass, make_config_entry(data=oauth_data()))
    client = entry.runtime_data.client
    with (
        patch(
            "custom_components.watchfor.OAuth2Session.async_ensure_token_valid",
            side_effect=error,
        ),
        pytest.raises(expected),
    ):
        await client._authorization()


async def test_api_key_client(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """API-key entries send the key itself."""
    client = init_integration.runtime_data.client
    assert (
        await client._authorization() == f"Bearer {init_integration.data[CONF_API_KEY]}"
    )
    assert client.server == SERVER


# ------------------------------------------------------------------- removal


@pytest.mark.parametrize(
    ("mode", "deleted", "paused"),
    [(None, 1, 0), ("delete", 1, 0), ("pause", 0, 1), ("keep", 0, 0)],
)
async def test_remove_entry(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    mode: str | None,
    deleted: int,
    paused: int,
) -> None:
    """Removing the integration deletes, pauses or keeps its home.

    One mode (0.7.0): no monitor per watch is deleted or paused; WatchFor
    removed this install's old ones when the home was registered.
    """
    if mode is not None:
        hass.config_entries.async_update_entry(
            init_integration, options={**init_integration.options, "remove_mode": mode}
        )
        await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(init_integration.entry_id)
    await hass.async_block_till_done()
    assert mock_client.delete_home.await_count == deleted
    assert mock_client.pause_home.await_count == paused
    if deleted:
        mock_client.delete_home.assert_awaited_once_with(HOME_ID)
    if paused:
        mock_client.pause_home.assert_awaited_once_with(HOME_ID)
    mock_client.delete_monitor.assert_not_called()
    mock_client.pause_monitor.assert_not_called()


async def test_remove_entry_without_home(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Nothing to clean up without a home, from-outside checks or 0.6 refs."""
    entry = make_config_entry(
        data=entry_data(**{CONF_HOME: {}}), options=entry_options()
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_remove(entry.entry_id)
    mock_client.delete_home.assert_not_called()
    mock_client.delete_monitor.assert_not_called()


@pytest.mark.parametrize(
    ("mode", "deleted", "paused"),
    [("delete", ["x", "y"], []), ("pause", [], ["x", "y"]), ("keep", [], [])],
)
async def test_remove_entry_without_home_takes_the_0_6_monitors(
    hass: HomeAssistant,
    mock_client: MockClient,
    mode: str,
    deleted: list[str],
    paused: list[str],
) -> None:
    """No home (Homes 404, or removed): 0.6's monitors per watch go too.

    Nothing pings them any more, so they would alert; as 0.6.x did, they
    follow the remove mode. With a home, WatchFor removed them itself.
    """
    entry = make_config_entry(
        data=entry_data(
            **{CONF_HOME: {"unavailable": True}},
            heartbeats={
                "alive": {"monitor_id": "x"},
                "watch_a": {"monitor_id": "y"},
                "watch_b": {"monitor_id": "x"},
                "broken": {"ping_url": "https://watchfor.io/p/z"},
            },
        ),
        options={**entry_options(), "remove_mode": mode},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_remove(entry.entry_id)
    mock_client.delete_home.assert_not_called()
    assert [c.args[0] for c in mock_client.delete_monitor.await_args_list] == deleted
    assert [c.args[0] for c in mock_client.pause_monitor.await_args_list] == paused


@pytest.mark.parametrize(("mode", "call"), [("delete", "delete"), ("pause", "pause")])
async def test_remove_entry_outside_monitors(
    hass: HomeAssistant, mock_client: MockClient, mode: str, call: str
) -> None:
    """The HTTPS/certificate checks created at setup go (or pause) too."""
    entry = make_config_entry(
        data=entry_data(outside_monitors=["out_http", "out_ssl"]),
        options={**entry_options(), "remove_mode": mode},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    removed = getattr(mock_client, f"{call}_monitor")
    removed.assert_any_await("out_http")
    removed.assert_any_await("out_ssl")
    assert removed.await_count == 2
    getattr(mock_client, f"{call}_home").assert_awaited_once_with(HOME_ID)


async def test_remove_entry_failure_is_logged(
    hass: HomeAssistant, mock_client: MockClient, caplog: pytest.LogCaptureFixture
) -> None:
    """A failing cleanup never blocks the removal."""
    mock_client.delete_home.side_effect = WatchForError("server on fire")
    mock_client.delete_monitor.side_effect = WatchForError("gone fishing")
    entry = make_config_entry(data=entry_data(outside_monitors=["out_http"]))
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert "Could not delete the WatchFor home: server on fire" in caplog.text
    mock_client.delete_monitor.assert_awaited_once_with("out_http")


async def test_stale_watch_entities_are_removed(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: Any,
    entity_registry: er.EntityRegistry,
) -> None:
    """A removed watch leaves no dead problem sensor behind."""
    entry = make_config_entry()
    entry.add_to_hass(hass)
    stale = entity_registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{ORG_ID}_watch_watch_gone",
        config_entry=entry,
    )
    await setup_entry(hass, entry)
    assert entity_registry.async_get(stale.entity_id) is None
    kept = [
        e.unique_id
        for e in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if "_watch_" in e.unique_id
    ]
    assert f"{ORG_ID}_watch_{WATCH_KEY}" in kept
    assert f"{ORG_ID}_watch_alive" in kept


async def test_remove_config_entry_device(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Only devices Home Assistant no longer shows can be deleted by hand."""
    entry = init_integration

    def device(identifier: tuple[str, str]) -> dr.DeviceEntry:
        return device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={identifier}
        )

    assert not await async_remove_config_entry_device(
        hass, entry, device((DOMAIN, f"org_{ORG_ID}"))
    )
    assert not await async_remove_config_entry_device(
        hass, entry, device((DOMAIN, "monitor_mon_web"))
    )
    data = entry.runtime_data.coordinator.data
    host_id = next(iter(data.hosts))
    assert not await async_remove_config_entry_device(
        hass, entry, device((DOMAIN, f"host_{host_id}"))
    )
    assert await async_remove_config_entry_device(
        hass, entry, device((DOMAIN, "monitor_deleted"))
    )
    assert await async_remove_config_entry_device(
        hass, entry, device(("other", "thing"))
    )
    unloaded = make_config_entry()
    assert await async_remove_config_entry_device(
        hass, unloaded, device((DOMAIN, "monitor_mon_web"))
    )


@pytest.mark.parametrize(
    ("error", "state"),
    [
        (WatchForConnectionError("down"), ConfigEntryState.SETUP_RETRY),
        (
            WatchForAuthenticationError("revoked", status=401),
            ConfigEntryState.SETUP_ERROR,
        ),
    ],
)
async def test_online_heartbeat_survives_api_problems(
    hass: HomeAssistant,
    freezer: Any,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    error: Exception,
    state: ConfigEntryState,
) -> None:
    """WatchFor's API down or the key revoked: Home Assistant still says 'I'm here'."""
    mock_client.get_me.side_effect = error
    entry = make_config_entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is state

    def alive() -> list[Any]:
        # The home's alive ping: no body, to the home's token.
        return [
            c
            for c in mock_send_ping.await_args_list
            if c.args[1] == HOME_URL and c.args[2] is None
        ]

    assert len(alive()) == 1
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(alive()) == 2
    assert await hass.config_entries.async_remove(entry.entry_id)
