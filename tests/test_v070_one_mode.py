"""0.7: one mode. The entry migration, the access choice and what it allows.

Home Assistant connects to WatchFor only as a home. An entry from 0.5.x or
0.6.x drops its per-watch monitor references (WatchFor removes the old
monitors itself when the home is registered). Where the server offers it,
the connection may be "Read + this home only" (``homes:own``) or read only.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_USER,
    ConfigEntryState,
    ConfigFlowResult,
)
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant.typing import ClientSessionGenerator
from yarl import URL

from custom_components.watchfor.const import (
    CONF_ACCESS,
    CONF_CLIENT_ID,
    CONF_HOME,
    CONF_NAMES_PRIVATE,
    DOMAIN,
)

from .conftest import (
    API_KEY,
    HOME_ID,
    HOME_MONITOR,
    HOME_URL,
    ORG_ID,
    SERVER,
    MockClient,
    entry_data,
    entry_options,
    home_data,
    make_home,
    make_identity,
    setup_entry,
)
from .test_init import oauth_data

FLOW = "custom_components.watchfor.config_flow"
CLIENT_ID = "ha-client-123"
CALLBACK_PATH = "/auth/external/callback"
REDIRECT_URI = f"https://example.com{CALLBACK_PATH}"
TOKEN = {
    "access_token": "oauth-access-token",
    "refresh_token": "oauth-refresh-token",
    "token_type": "Bearer",
    "expires_in": 3600,
}
PACKAGE = {
    "alive": True,
    "backups": False,
    "device_health": True,
    "system_health": False,
    "show_monitors": True,
}

# What a 0.6.x entry kept that one mode has no use for (and leaves in place).
LEGACY_DATA = {
    "heartbeats": {
        "alive": {"monitor_id": "hb_alive", "ping_url": "https://watchfor.io/p/a"},
        "watch_abc123": {"monitor_id": "hb_w", "ping_url": "https://watchfor.io/p/w"},
    },
    "removed_monitors": {"hb_old": {"standard": "Home · Old"}},
    "sensor_groups": {"hb_w": {"enabled": True}},
    "sensor_key_salt": "0123456789abcdef",
}
LEGACY_HOME_KEYS = {
    "mode": "legacy",
    "claim": "deferred",
    "dropped": ["hb_gone"],
    "switches": [1.0],
    "unmerged": False,
}


def legacy_entry(*, version: int = 1, home: dict[str, Any] | None = None) -> Any:
    """An entry as 0.6.x left it (version 1.1)."""
    data = {**entry_data(), **LEGACY_DATA, CONF_NAMES_PRIVATE: False}
    if home is None:
        data.pop(CONF_HOME)
    else:
        data[CONF_HOME] = home
    return MockConfigEntry(
        domain=DOMAIN,
        title="Acme Home",
        unique_id=ORG_ID,
        data=data,
        options=entry_options(silence_minutes=10, send_entity_ids=False),
        version=version,
        minor_version=1,
    )


# ----------------------------------------------------------------- migration


async def test_migration_keeps_the_0_6_keys(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """1.1 → 1.2: nothing removed, so 0.6.x loads the entry again (rollback).

    The major stays 1: Home Assistant runs 0.6.x (1.1, no migration of its
    own) on a 1.2 entry as it is, and 0.6.x finds its heartbeats, its 0.6
    home keys and its options. 0.7 ignores them.
    """
    home = {
        **home_data(),
        **LEGACY_HOME_KEYS,
        # As 0.6.7 told WatchFor (0.7 tells it the new versions).
        "sent_facts": ["0.6.7", "2026.12.2"],
    }
    entry = legacy_entry(home=home)
    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, 2)
    for key, value in LEGACY_DATA.items():
        assert entry.data[key] == value
    assert entry.data[CONF_NAMES_PRIVATE] is False
    kept = entry.data[CONF_HOME]
    for key in ("claim", "dropped", "switches"):
        assert kept[key] == LEGACY_HOME_KEYS[key]
    assert kept["id"] == HOME_ID
    assert kept["ping_url"] == HOME_URL
    assert kept["state"] == "active"
    assert entry.options["silence_minutes"] == 10
    assert entry.options["send_entity_ids"] is False
    assert entry.options["presets"]["alive"] is True
    # 0.6.x's own loader: the same major and no newer minor of its own, so
    # Home Assistant takes the entry as it is (config_entries.async_migrate).
    assert entry.version == 1
    # The versions re-POST: the home's data whole, 0.6's keys still there,
    # "mode" home (0.6.x then reports through it at once after a downgrade).
    mock_client.create_home.assert_awaited_once()
    assert "claim" not in mock_client.create_home.await_args.args[0]
    kept = entry.data[CONF_HOME]
    assert kept["sent_facts"] != ["0.6.7", "2026.12.2"]
    assert kept["claim"] == "deferred"
    mock_client.delete_monitor.assert_not_called()
    mock_client.pause_monitor.assert_not_called()
    mock_client.update_monitor.assert_not_called()
    # Nothing is ever sent to an old per-watch monitor's token.
    assert {c.args[1] for c in mock_send_ping.await_args_list} == {HOME_URL}


async def test_a_legacy_install_registers_its_home(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A monitor per watch (no home): one POST /homes, no claim, no old ids."""
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(legacy_removed=2, created=True)
    entry = legacy_entry()
    await setup_entry(hass, entry)
    assert (entry.version, entry.minor_version) == (1, 2)
    mock_client.create_home.assert_awaited_once()
    body = mock_client.create_home.await_args.args[0]
    assert "claim" not in body
    assert "hb_alive" not in str(body)
    assert "hb_w" not in str(body)
    assert entry.data[CONF_HOME]["id"] == HOME_ID
    assert entry.data[CONF_HOME]["legacy_removed"] == 2
    # Kept for a downgrade; the home says "home" mode to 0.6.x.
    assert entry.data["heartbeats"] == LEGACY_DATA["heartbeats"]
    assert entry.data[CONF_HOME]["mode"] == "home"
    mock_client.delete_monitor.assert_not_called()
    mock_client.pause_monitor.assert_not_called()
    assert {c.args[1] for c in mock_send_ping.await_args_list} == {HOME_URL}


async def test_a_home_removed_in_0_6_registers_again(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """0.6 "unmerged" (back to monitors per watch): one mode registers again."""
    entry = legacy_entry(home={"unmerged": True, "mode": "legacy", "registered": []})
    await setup_entry(hass, entry)
    assert "unmerged" not in entry.data[CONF_HOME]
    mock_client.create_home.assert_awaited_once()
    assert "claim" not in mock_client.create_home.await_args.args[0]


async def test_a_home_removed_in_watchfor_waits_for_repairs(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Removed in WatchFor (0.7): a restart never adds it back unasked."""
    data = entry_data()
    data[CONF_HOME] = {"removed": True, "registered": ["devices_offline"]}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Acme Home",
        unique_id=ORG_ID,
        data=data,
        options=entry_options(),
        version=1,
        minor_version=2,
    )
    await setup_entry(hass, entry)
    mock_client.create_home.assert_not_awaited()
    assert entry.runtime_data.heartbeats.home.active is False
    # Without a home: the advanced settings name no home page.
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "advanced"}
    )
    assert result["description_placeholders"]["home_note"] == ""


async def test_a_newer_entry_is_refused(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """An entry of a later major (a downgrade) isn't read."""
    entry = legacy_entry(version=2, home=home_data())
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert entry.version == 2
    assert "heartbeats" in entry.data


async def test_migrate_refuses_a_newer_version(hass: HomeAssistant) -> None:
    """Called for a newer entry anyway: it isn't touched."""
    from custom_components.watchfor import async_migrate_entry  # noqa: PLC0415

    entry = legacy_entry(version=2, home=home_data())
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry) is False
    assert "heartbeats" in entry.data


async def test_a_current_entry_is_left_alone(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Minor 2 needs nothing (a later minor neither: it loads as it is)."""
    entry = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            unique_id=ORG_ID,
            data=entry_data(),
            options=entry_options(),
            version=1,
            minor_version=2,
        ),
    )
    assert (entry.version, entry.minor_version) == (1, 2)
    assert entry.data[CONF_HOME] == {**home_data(), **entry.data[CONF_HOME]}
    from custom_components.watchfor import async_migrate_entry  # noqa: PLC0415

    later = legacy_entry(home=home_data())
    later.add_to_hass(hass)
    hass.config_entries.async_update_entry(later, minor_version=3)
    assert await async_migrate_entry(hass, later) is True
    assert later.minor_version == 3


# ------------------------------------------------------------ access at setup


@pytest.fixture
async def oauth_ready(hass: HomeAssistant) -> None:
    """Register the OAuth callback view."""
    assert await async_setup_component(hass, "auth", {})


@pytest.fixture
def setup_entry_patched() -> Any:
    """Do not set up the entry the flow creates."""
    with patch(
        "custom_components.watchfor.async_setup_entry", return_value=None
    ) as setup:
        yield setup


async def _start(hass: HomeAssistant, step: str) -> ConfigFlowResult:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


def _scope(hass: HomeAssistant, result: ConfigFlowResult) -> tuple[str, str]:
    """The scope the authorize URL asks for, and the state to come back with."""
    assert result["type"] is FlowResultType.EXTERNAL_STEP
    state = config_entry_oauth2_flow._encode_jwt(
        hass, {"flow_id": result["flow_id"], "redirect_uri": REDIRECT_URI}
    )
    return dict(URL(result["url"]).query)["scope"], state


async def _signed_in(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    result: ConfigFlowResult,
    state: str,
) -> ConfigFlowResult:
    client = await hass_client_no_auth()
    resp = await client.get(f"{CALLBACK_PATH}?code=abcd&state={state}")
    assert resp.status == 200
    aioclient_mock.post(f"{SERVER}/api/auth/oauth2/token", json=TOKEN)
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    await hass.async_block_till_done()
    return await hass.config_entries.flow.async_configure(result["flow_id"])


def _keys(result: ConfigFlowResult) -> set[str]:
    return {str(key) for key in result["data_schema"].schema}


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
async def test_no_choice_where_not_offered(
    hass: HomeAssistant, mock_client: MockClient, no_home_only_offer: AsyncMock
) -> None:
    """Not offered (the default): straight to sign-in, read + write, as before."""
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID) as get_id:
        result = await _start(hass, "oauth")
    scope, _ = _scope(hass, result)
    assert scope == "read write offline_access"
    get_id.assert_awaited_once_with(hass, SERVER, home_only=False)
    no_home_only_offer.assert_awaited_once_with(hass, SERVER)


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready", "auto_share_names")
@pytest.mark.parametrize(
    ("choice", "scope", "access", "home_only", "presets"),
    [
        ("access_write", "read write offline_access", "write", False, True),
        ("access_home_only", "read homes:own offline_access", "home_only", True, True),
        ("access_read", "read offline_access", "read", False, False),
    ],
)
async def test_the_access_choice(
    hass: HomeAssistant,
    mock_client: MockClient,
    no_home_only_offer: AsyncMock,
    setup_entry_patched: AsyncMock,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    choice: str,
    scope: str,
    access: str,
    home_only: bool,
    presets: bool,
) -> None:
    """Offered: three choices, each asks for its own scopes and is kept."""
    no_home_only_offer.return_value = True
    mock_client.list_organizations.return_value = [{"id": ORG_ID, "role": "owner"}]
    if home_only:
        mock_client.get_me.return_value = make_identity(scope="homes:own")
    result = await _start(hass, "oauth")
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "access"
    assert result["menu_options"] == ["access_write", "access_home_only", "access_read"]
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID) as get_id:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": choice}
        )
    get_id.assert_awaited_once_with(hass, SERVER, home_only=home_only)
    asked, state = _scope(hass, result)
    assert asked == scope
    result = await _signed_in(hass, hass_client_no_auth, aioclient_mock, result, state)
    assert result["step_id"] == "package"
    # Watches only where the home may be set up.
    assert ("alive" in _keys(result)) is presets
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], PACKAGE if presets else {"show_monitors": True}
    )
    if presets:
        assert result["step_id"] == "watched"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "finish"}
        )
        mock_client.create_home.assert_awaited_once()
    else:
        assert result["description"] == "created_read_only"
        mock_client.create_home.assert_not_awaited()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_ACCESS] == access


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
@pytest.mark.parametrize("role", ["member", "viewer"])
async def test_roles_still_gate_this_home_only(
    hass: HomeAssistant,
    mock_client: MockClient,
    no_home_only_offer: AsyncMock,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    role: str,
) -> None:
    """A member picking "this home only" still may not set the home up."""
    no_home_only_offer.return_value = True
    mock_client.list_organizations.return_value = [{"id": ORG_ID, "role": role}]
    result = await _start(hass, "oauth")
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "access_home_only"}
        )
    _, state = _scope(hass, result)
    result = await _signed_in(hass, hass_client_no_auth, aioclient_mock, result, state)
    assert "alive" not in _keys(result)


@pytest.mark.parametrize(
    ("offers", "text"),
    [
        (False, "Choose the scope **Read + write**"),
        (True, "**Read + this home only**"),
    ],
)
async def test_the_key_page_says_which_key(
    hass: HomeAssistant,
    mock_client: MockClient,
    no_home_only_offer: AsyncMock,
    offers: bool,
    text: str,
) -> None:
    """The API-key page names the key to make: three where offered."""
    no_home_only_offer.return_value = offers
    result = await _start(hass, "api_key")
    assert text in result["description_placeholders"]["scopes"]


@pytest.mark.usefixtures("auto_share_names")
async def test_a_home_only_key(
    hass: HomeAssistant, mock_client: MockClient, setup_entry_patched: AsyncMock
) -> None:
    """A ``homes:own`` key sets up the home, but never other monitors."""
    mock_client.get_me.return_value = make_identity(scope="homes:own")
    await hass.config.async_update(external_url="https://home.example.com")
    mock_client.run_diagnostic.return_value = {"success": True}
    mock_client.list_locations.return_value = {
        "data": [{"id": "eu-1", "region": "Europe", "country_code": "DE"}]
    }
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    # Not the read-only detour: it may change this home.
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert "alive" in _keys(result)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE, "check_reachable": True}
    )
    assert result["step_id"] == "outside"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"outside_checks": True}
    )
    assert result["step_id"] == "watched"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_home"
    mock_client.create_home.assert_awaited_once()
    # WatchFor would refuse them: not even asked for.
    mock_client.create_monitor.assert_not_called()
    assert "outside_monitors" not in result["data"]


@pytest.mark.usefixtures("auto_share_names")
async def test_no_homes_still_makes_the_outside_checks(
    hass: HomeAssistant, mock_client: MockClient, setup_entry_patched: AsyncMock
) -> None:
    """No homes for the organization yet: the from-outside checks still come."""
    from custom_components.watchfor.api import (  # noqa: PLC0415
        WatchForNotFoundError,
    )

    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    await hass.config.async_update(external_url="https://home.example.com")
    mock_client.run_diagnostic.return_value = {"success": True}
    mock_client.list_locations.return_value = {
        "data": [{"id": "eu-1", "region": "Europe", "country_code": "DE"}]
    }
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE, "check_reachable": True}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"outside_checks": True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_no_home"
    assert mock_client.create_monitor.await_count == 2
    assert result["description_placeholders"]["created"].count("•") == 2
    assert len(result["data"]["outside_monitors"]) == 2
    assert result["data"][CONF_HOME]["unavailable"] is True


# ------------------------------------------------------- access when running


async def test_a_home_only_key_at_runtime(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """``homes:own``: the home changes, monitors and incidents don't.

    No pause switch or check-now button; a planned restart's window covers
    the home's own monitor only (WatchFor refuses any other).
    """
    mock_client.get_me.return_value = make_identity(scope="homes:own")
    entry = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            unique_id=ORG_ID,
            data=entry_data(outside_monitors=["out_http"]),
            options=entry_options(),
            version=1,
            minor_version=2,
        ),
    )
    runtime = entry.runtime_data
    assert runtime.can_write is False
    assert runtime.home_only is True
    assert runtime.access == "home_only"
    assert runtime.can_change_home is True
    assert runtime.heartbeats.can_write is True
    assert runtime.heartbeats.home_only is True
    assert runtime.heartbeats._own_monitors() == [HOME_MONITOR]
    assert hass.states.get("switch.website_monitoring") is None
    assert hass.states.get("button.website_check_now") is None
    # The home's checks still go to WatchFor.
    mock_client.put_home_checks.assert_awaited()


@pytest.mark.parametrize(
    ("scope", "role", "stored", "access"),
    [
        ("homes:own", "owner", "home_only", "home_only"),
        ("homes:own", "member", "home_only", "read"),
        ("read", "owner", "read", "read"),
        ("write", "admin", "write", "write"),
        # Entries from before 0.7 (no access stored): as before, by role.
        ("write", "owner", None, "write"),
    ],
)
async def test_oauth_access_at_runtime(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    scope: str,
    role: str,
    stored: str | None,
    access: str,
) -> None:
    """A sign-in's access: the token's scope, the role and the choice made."""
    mock_client.get_me.return_value = make_identity(scope=scope)
    mock_client.list_organizations.return_value = [{"id": ORG_ID, "role": role}]
    data = oauth_data()
    if stored is not None:
        data[CONF_ACCESS] = stored
    entry = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            unique_id=ORG_ID,
            data=data,
            options=entry_options(),
            version=1,
            minor_version=2,
        ),
    )
    runtime = entry.runtime_data
    assert runtime.access == access
    assert runtime.can_change_home is (access != "read")
    assert runtime.heartbeats.home_only is (access == "home_only")


# ---------------------------------------------- changing it: the options flow


async def _oauth_entry(hass: HomeAssistant, mock_client: MockClient) -> Any:
    mock_client.list_organizations.return_value = [{"id": ORG_ID, "role": "owner"}]
    return await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            title="Acme Home",
            unique_id=ORG_ID,
            data={**oauth_data(), CONF_ACCESS: "write"},
            options=entry_options(),
            version=1,
            minor_version=2,
        ),
    )


async def test_options_offer_a_change_of_access(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    no_home_only_offer: AsyncMock,
) -> None:
    """Offered and signed in: "Access" starts a new sign-in (reauth)."""
    no_home_only_offer.return_value = True
    entry = await _oauth_entry(hass, mock_client)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["menu_options"][-1] == "access"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "access"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "access"
    assert result["description_placeholders"] == {"current": "Read + write"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_started"
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]


async def test_options_without_the_offer_or_sign_in(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    no_home_only_offer: AsyncMock,
) -> None:
    """No "Access" where it isn't offered, nor for an API key (its own scope)."""
    entry = await _oauth_entry(hass, mock_client)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert "access" not in result["menu_options"]
    hass.config_entries.options.async_abort(result["flow_id"])
    no_home_only_offer.return_value = True
    key_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="org_key",
        data=entry_data(organization_id="org_key"),
        options=entry_options(),
        version=1,
        minor_version=2,
    )
    await setup_entry(hass, key_entry)
    result = await hass.config_entries.options.async_init(key_entry.entry_id)
    assert "access" not in result["menu_options"]


@pytest.mark.usefixtures(
    "current_request_with_host", "oauth_ready", "setup_entry_patched"
)
async def test_reauth_changes_the_access(
    hass: HomeAssistant,
    mock_client: MockClient,
    no_home_only_offer: AsyncMock,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Signing in again where it's offered: pick the access; it is kept."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Acme Home",
        unique_id=ORG_ID,
        data={**oauth_data(), CONF_ACCESS: "write"},
        version=2,
    )
    entry.add_to_hass(hass)
    no_home_only_offer.return_value = True
    mock_client.list_organizations.return_value = [{"id": ORG_ID, "role": "owner"}]
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    with patch(f"{FLOW}.async_forget_client_id"):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "access"
    with patch(f"{FLOW}.async_get_client_id", return_value="client-own"):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "access_home_only"}
        )
    _, state = _scope(hass, result)
    client = await hass_client_no_auth()
    resp = await client.get(f"{CALLBACK_PATH}?code=abcd&state={state}")
    assert resp.status == 200
    aioclient_mock.post(f"{SERVER}/api/auth/oauth2/token", json=TOKEN)
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_ACCESS] == "home_only"
    assert entry.data[CONF_CLIENT_ID] == "client-own"
    assert entry.data[CONF_HOME]["id"] == HOME_ID
