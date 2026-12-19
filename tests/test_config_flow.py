"""Tests for the WatchFor config flow (setup, reauth, reconfigure)."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import (
    SOURCE_USER,
    ConfigEntryState,
    ConfigFlowResult,
)
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_entry_oauth2_flow, entity_registry as er
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant.typing import ClientSessionGenerator
from yarl import URL

from custom_components.watchfor.api import (
    WatchForAuthenticationError,
    WatchForClient,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
)
from custom_components.watchfor.auth import OAuthUnavailableError
from custom_components.watchfor.const import (
    AUTH_API_KEY,
    AUTH_OAUTH,
    CONF_ACCESS,
    CONF_AUTH_TYPE,
    CONF_CLIENT_ID,
    CONF_HOME,
    CONF_ORGANIZATION_ID,
    CONF_ORGANIZATION_NAME,
    CONF_SERVER,
    DOMAIN,
)

from .conftest import (
    API_KEY,
    HOME_DASHBOARD,
    HOME_ID,
    ORG_ID,
    ORG_NAME,
    SERVER,
    MockClient,
    entry_data,
    make_identity,
    make_plan,
    make_summary,
)

pytestmark = pytest.mark.usefixtures("auto_share_names")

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
ORGS = [
    {"id": "org_other", "name": "Other", "plan": "Free", "role": "member"},
    {
        "id": ORG_ID,
        "name": ORG_NAME,
        "plan": "Pro",
        "role": "owner",
        "is_default": True,
    },
]


@pytest.fixture(autouse=True)
def mock_setup_entry() -> Generator[AsyncMock]:
    """Do not set up the entry the flow creates."""
    with patch(
        "custom_components.watchfor.async_setup_entry", return_value=None
    ) as setup:
        yield setup


async def _finish(hass: HomeAssistant, result: ConfigFlowResult) -> ConfigFlowResult:
    """With a home, setup ends at "What's watched": finish it."""
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "watched"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )


async def _start(hass: HomeAssistant, step: str) -> ConfigFlowResult:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def _finish_analysis(
    hass: HomeAssistant, result: ConfigFlowResult
) -> ConfigFlowResult:
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    assert result["step_id"] == "analyze"
    assert result["progress_action"] == "analyze"
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "package"
    return result


async def _api_key_to_package(
    hass: HomeAssistant, key: str = API_KEY
) -> ConfigFlowResult:
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: key}
    )
    return await _finish_analysis(hass, result)


def _schema_keys(result: ConfigFlowResult) -> set[str]:
    return {str(key) for key in result["data_schema"].schema}


# --------------------------------------------------------------- menu/server


async def test_user_menu(hass: HomeAssistant) -> None:
    """The first step offers OAuth and an API key."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["oauth", "api_key"]
    assert result["description_placeholders"] == {
        "signup_url": "https://watchfor.io/auth/sign-up?ref=home-assistant"
    }


@pytest.mark.parametrize(
    "server",
    [
        "http://watchfor.example",
        "ftp://watchfor.example",
        "https://",
        "http://192.168.1.5:3000",
    ],
)
async def test_server_must_be_https(
    hass: HomeAssistant, mock_client: MockClient, server: str
) -> None:
    """Another server (Advanced) must use https (http only on this machine)."""
    result = await _start(hass, "api_key")
    assert "advanced" in _schema_keys(result)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY, "advanced": {CONF_SERVER: server}}
    )
    assert result["errors"] == {"base": "invalid_server"}
    mock_client.get_me.assert_not_called()


@pytest.mark.parametrize(
    ("server", "normalized"),
    [
        (
            "https://staging.watchfor.example/api/v1/",
            "https://staging.watchfor.example",
        ),
        ("http://localhost:3000", "http://localhost:3000"),
        ("http://127.0.0.1:3000/", "http://127.0.0.1:3000"),
    ],
)
async def test_other_server(
    hass: HomeAssistant, mock_client: MockClient, server: str, normalized: str
) -> None:
    """A valid other server is normalized and stored."""
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY, "advanced": {CONF_SERVER: server}}
    )
    result = await _finish_analysis(hass, result)
    assert result["step_id"] == "package"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "alive": False,
            "backups": False,
            "device_health": False,
            "system_health": False,
            "show_monitors": True,
        },
    )
    result = await _finish(hass, result)
    assert result["data"][CONF_SERVER] == normalized


# ------------------------------------------------------------------- API key


async def test_api_key_full_flow(
    hass: HomeAssistant, mock_client: MockClient, mock_setup_entry: AsyncMock
) -> None:
    """A write key: analysis, pre-ticked package, one home (no monitor per watch)."""
    result = await _start(hass, "api_key")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "api_key"
    assert result["errors"] == {}
    assert result["description_placeholders"] == {
        "keys_url": f"{SERVER}/dashboard/organization/settings?tab=api-keys",
        "signup_url": f"{SERVER}/auth/sign-up?ref=home-assistant",
        "scopes": (
            "Choose the scope **Read + write** so Home Assistant can set up this "
            "home in WatchFor and acknowledge incidents."
        ),
    }
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: f"  {API_KEY}  "}
    )
    result = await _finish_analysis(hass, result)

    keys = _schema_keys(result)
    assert {"alive", "backups", "device_health", "system_health"} <= keys
    assert {"show_monitors", "advanced"} <= keys
    assert "outside_checks" not in keys
    assert "suggestions" not in keys
    assert "monitor_scope" not in keys
    placeholders = result["description_placeholders"]
    assert placeholders["plan"] == "Pro"
    assert placeholders["used"] == "5"
    assert placeholders["limit"] == "50"
    assert placeholders["free_slots"] == "45"
    assert placeholders["monitors"] == "5"
    assert placeholders["hosts"] == "2"
    assert placeholders["found"] == "—"
    assert placeholders["url"] == "—"
    assert placeholders["needed"] == "0"
    assert "isn't reachable from the internet" in placeholders["outside"]
    mock_client.run_diagnostic.assert_not_called()

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "alive": True,
            "backups": False,
            "device_health": True,
            "system_health": False,
            "show_monitors": True,
            "advanced": {"extra_tags": ["Garage ", "  "]},
        },
    )
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == ORG_NAME
    assert result["result"].unique_id == ORG_ID
    data = result["data"]
    home = data.pop(CONF_HOME)
    assert data == {
        CONF_AUTH_TYPE: AUTH_API_KEY,
        CONF_SERVER: SERVER,
        CONF_API_KEY: API_KEY,
        CONF_ORGANIZATION_ID: ORG_ID,
        CONF_ORGANIZATION_NAME: ORG_NAME,
    }
    assert home["id"] == HOME_ID
    assert home["ping_url"]
    # 0.6.x's word for it, for a downgrade (0.7 never reads it).
    assert home["mode"] == "home"
    assert "claim" not in home
    assert result["options"] == {
        "presets": {
            "alive": True,
            "backups": False,
            "device_health": True,
            "system_health": False,
            "zigbee": False,
        },
        "watches": [],
        "show_monitors": True,
        "show_hosts": True,
        "monitor_scope": "all",
        "monitor_tags": ["home-assistant"],
        "sidebar_dashboard": True,
        "extra_tags": ["garage"],
        "ignore_orphaned": True,
        # New installs leave phones out of the battery check.
        "battery_integrations_excluded": ["mobile_app"],
        "private_mode": False,
        "device_integrations_excluded": [],
    }
    # One POST /homes, no claim, no monitor per watch.
    mock_client.create_home.assert_awaited_once()
    body = mock_client.create_home.await_args.args[0]
    assert "claim" not in body
    assert {c["key"] for c in body["checks"]} == {
        "devices_offline",
        "batteries_low",
        "batteries_critical",
    }
    mock_client.create_monitor.assert_not_called()
    assert result["description"] == "created_home"
    placeholders = result["description_placeholders"]
    assert placeholders["home_url"] == HOME_DASHBOARD
    assert placeholders["created"] == "—"
    await hass.async_block_till_done()
    assert len(mock_setup_entry.mock_calls) == 1


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (WatchForAuthenticationError("bad key", status=401), "invalid_auth"),
        (WatchForConnectionError("down"), "cannot_connect"),
        (WatchForError("boom", status=500), "cannot_connect"),
    ],
)
async def test_api_key_errors(
    hass: HomeAssistant, mock_client: MockClient, error: Exception, expected: str
) -> None:
    """Errors are shown on the form and the flow recovers."""
    mock_client.get_me.side_effect = error
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}

    mock_client.get_me.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    await hass.async_block_till_done()


async def test_api_key_without_organization(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """A key that names no organization is rejected."""
    mock_client.get_me.return_value = make_identity(org_id="")
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_api_key_already_configured(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """The same organization cannot be added twice."""
    MockConfigEntry(domain=DOMAIN, unique_id=ORG_ID, data=entry_data()).add_to_hass(
        hass
    )
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_read_only_key(hass: HomeAssistant, mock_client: MockClient) -> None:
    """A read-only key explains the limits; no home, nothing made in WatchFor."""
    mock_client.get_me.return_value = make_identity(scope="read")
    await hass.config.async_update(external_url="https://home.example.com")
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "read_only"
    assert result["description_placeholders"] == {
        "keys_url": f"{SERVER}/dashboard/organization/settings?tab=api-keys"
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await _finish_analysis(hass, result)
    # Read-only: no presets, no outside check, no advanced section.
    assert _schema_keys(result) == {"show_monitors", "sidebar_dashboard"}
    mock_client.run_diagnostic.assert_not_called()

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"show_monitors": False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_read_only"
    assert CONF_HOME not in result["data"]
    assert result["options"]["show_monitors"] is False
    assert result["options"]["presets"] == {
        "alive": False,
        "backups": False,
        "device_health": False,
        "system_health": False,
        "zigbee": False,
    }
    mock_client.create_home.assert_not_called()
    mock_client.create_monitor.assert_not_called()


# ---------------------------------------------------------------- analysis


async def test_analysis_without_plan_or_summary(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Plan and summary failures fall back to unlimited / zero."""
    mock_client.get_plan.side_effect = WatchForForbiddenError("no")
    mock_client.get_summary.side_effect = WatchForConnectionError("down")
    result = await _api_key_to_package(hass)
    placeholders = result["description_placeholders"]
    assert placeholders["plan"] == "?"
    assert placeholders["limit"] == "∞"
    assert placeholders["free_slots"] == "∞"
    assert placeholders["used"] == "0"
    assert placeholders["monitors"] == "0"


async def test_analysis_summary_fails_uses_plan_usage(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Without a summary the plan's usage stands in for the monitor count."""
    mock_client.get_plan.return_value = make_plan(max_monitors=None)
    mock_client.get_summary.side_effect = WatchForConnectionError("down")
    result = await _api_key_to_package(hass)
    placeholders = result["description_placeholders"]
    assert placeholders["monitors"] == "5"
    assert placeholders["used"] == "5"
    assert placeholders["limit"] == "∞"


async def test_large_organization_asks_for_scope(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Organizations with more than 25 monitors+hosts choose a scope."""
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 30, "up": 30}
    )
    result = await _api_key_to_package(hass)
    assert "monitor_scope" in _schema_keys(result)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "alive": False,
            "backups": False,
            "device_health": False,
            "system_health": False,
            "show_monitors": True,
            "monitor_scope": "tags",
        },
    )
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"]["monitor_scope"] == "tags"
    assert result["options"]["extra_tags"] == []


PACKAGE_OFF = {
    "alive": False,
    "backups": False,
    "device_health": False,
    "system_health": False,
    "show_monitors": True,
}


async def test_outside_needs_consent(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """A public address is offered for a check, but nothing is sent unasked."""
    await hass.config.async_update(external_url="https://home.example.com/")
    result = await _api_key_to_package(hass)
    assert "check_reachable" in _schema_keys(result)
    assert "outside_checks" not in _schema_keys(result)
    placeholders = result["description_placeholders"]
    assert placeholders["url"] == "https://home.example.com"
    assert "test it once from outside" in placeholders["outside"]
    mock_client.run_diagnostic.assert_not_called()
    # Not ticked: straight to the end, still nothing sent.
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE_OFF, "check_reachable": False}
    )
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    mock_client.run_diagnostic.assert_not_called()
    mock_client.list_locations.assert_not_called()


async def test_outside_unreachable(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """After consent: an unreachable address is explained, not offered."""
    await hass.config.async_update(external_url="https://home.example.com/")
    mock_client.run_diagnostic.return_value = {"success": False, "error": "timeout"}
    result = await _api_key_to_package(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE_OFF, "check_reachable": True}
    )
    assert result["step_id"] == "outside"
    assert _schema_keys(result) == set()
    assert "couldn't reach it (timeout)" in result["description_placeholders"]["result"]
    mock_client.run_diagnostic.assert_awaited_once_with(
        "http-headers", {"target": "https://home.example.com"}
    )
    mock_client.list_locations.assert_not_called()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    mock_client.create_monitor.assert_not_called()


async def test_outside_reachable_creates_monitors_and_suggestions(
    hass: HomeAssistant,
    mock_client: MockClient,
    entity_registry: er.EntityRegistry,
) -> None:
    """Reachable home: region picked, HTTPS + certificate monitors created."""
    hass.config.language = "lt"
    await hass.config.async_update(external_url="https://home.example.com")
    entity_registry.async_get_or_create(
        "binary_sensor", "zha", "leak-1", original_device_class="moisture"
    )
    mock_client.run_diagnostic.return_value = {"success": True}
    mock_client.list_locations.return_value = {
        "data": [
            {"id": "eu-1", "region": "Europe", "country_code": "DE"},
            {"id": "eu-2", "region": "Europe", "country_code": "LT"},
            {"id": "us-1", "region": "North America", "country_code": "US"},
        ]
    }
    result = await _api_key_to_package(hass)
    assert {"check_reachable", "suggestions"} <= _schema_keys(result)
    assert result["description_placeholders"]["found"] == "nuotėkio jutiklių: 1"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            **PACKAGE_OFF,
            "alive": True,
            "suggestions": ["leak"],
            "check_reachable": True,
        },
    )
    assert result["step_id"] == "outside"
    assert "outside_checks" in _schema_keys(result)
    assert result["description_placeholders"]["region"] == "Europe"
    assert "atsako iš interneto" in result["description_placeholders"]["result"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"outside_checks": True}
    )
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    watches = result["options"]["watches"]
    assert len(watches) == 1
    assert watches[0]["target"] == {"entity_id": ["binary_sensor.zha_leak_1"]}
    # The leak watch is one of the home's checks; it has no monitor.
    assert result["data"][CONF_HOME]["id"] == HOME_ID
    assert "leak" in result["data"][CONF_HOME]["registered"]
    assert result["description"] == "created_home_more"
    bodies = [call.args[0] for call in mock_client.create_monitor.await_args_list]
    assert [(b["type"], b["target"]) for b in bodies] == [
        ("http", "https://home.example.com"),
        ("ssl", "home.example.com"),
    ]
    assert bodies[0]["locations"] == ["eu-1", "eu-2"]
    assert bodies[0]["interval"] == 300
    assert bodies[1]["interval"] == 3600
    assert bodies[0]["tags"][0] == "home-assistant"
    assert bodies[0]["tags"][1].startswith("ha-")
    assert "Nuotolinė prieiga (HTTPS)" in result["description_placeholders"]["created"]
    assert len(result["data"]["outside_monitors"]) == 2


async def test_outside_over_plan_is_skipped(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """If the two outside checks don't fit the plan, they are left out."""
    await hass.config.async_update(external_url="https://home.example.com")
    mock_client.run_diagnostic.return_value = {"success": True}
    mock_client.list_locations.return_value = {
        "data": [{"id": "eu-1", "region": "Europe", "country_code": "LT"}]
    }
    mock_client.get_plan.return_value = make_plan(max_monitors=6)
    result = await _api_key_to_package(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE_OFF, "check_reachable": True}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"outside_checks": True}
    )
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    mock_client.create_monitor.assert_not_called()


async def test_outside_monitor_failure_and_no_locations(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """A failing outside monitor is skipped; no locations means no list."""
    await hass.config.async_update(external_url="https://home.example.com")
    mock_client.run_diagnostic.return_value = {"success": True}
    calls: list[dict[str, Any]] = []

    async def create(body: dict[str, Any]) -> Any:
        calls.append(body)
        raise WatchForError("refused")

    mock_client.create_monitor.side_effect = create
    result = await _api_key_to_package(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE_OFF, "check_reachable": True}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"outside_checks": True}
    )
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(calls) == 2
    assert all("locations" not in body for body in calls)
    assert result["description"] == "created_home"
    assert result["description_placeholders"]["created"] == "—"


async def test_package_has_no_plan_limit(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """A home is one slot, however many watches: a nearly full plan is fine."""
    mock_client.get_plan.return_value = make_plan(max_monitors=6)
    result = await _api_key_to_package(hass)
    assert result["description_placeholders"]["free_slots"] == "1"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "alive": True,
            "backups": True,
            "device_health": True,
            "system_health": True,
            "show_monitors": True,
        },
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "watched"
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"]["presets"]["backups"] is True


# -------------------------------------------------------------------- OAuth


@pytest.fixture
async def oauth_ready(hass: HomeAssistant) -> None:
    """Register the OAuth callback view."""
    assert await async_setup_component(hass, "auth", {})


async def _oauth_external(
    hass: HomeAssistant, result: ConfigFlowResult
) -> ConfigFlowResult:
    """Check the authorize URL and send the browser back to Home Assistant."""
    assert result["type"] is FlowResultType.EXTERNAL_STEP
    state = config_entry_oauth2_flow._encode_jwt(
        hass, {"flow_id": result["flow_id"], "redirect_uri": REDIRECT_URI}
    )
    url = URL(result["url"])
    assert str(url.with_query(None)) == f"{SERVER}/api/auth/oauth2/authorize"
    query = dict(url.query)
    assert query.pop("code_challenge")
    assert query == {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "state": state,
        "scope": "read write offline_access",
        "resource": f"{SERVER}/api/v1",
        "code_challenge_method": "S256",
    }
    return {"state": state, **result}


async def _oauth_callback(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    result: ConfigFlowResult,
) -> ConfigFlowResult:
    state = (await _oauth_external(hass, result))["state"]
    client = await hass_client_no_auth()
    resp = await client.get(f"{CALLBACK_PATH}?code=abcd&state={state}")
    assert resp.status == 200
    aioclient_mock.post(f"{SERVER}/api/auth/oauth2/token", json=TOKEN)
    return await hass.config_entries.flow.async_configure(result["flow_id"])


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
async def test_oauth_token_failure_forgets_client(
    hass: HomeAssistant,
    mock_client: MockClient,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A failed code exchange (e.g. invalid_client) re-registers next time."""
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID):
        result = await _start(hass, "oauth")
    state = (await _oauth_external(hass, result))["state"]
    client = await hass_client_no_auth()
    resp = await client.get(f"{CALLBACK_PATH}?code=abcd&state={state}")
    assert resp.status == 200
    aioclient_mock.post(
        f"{SERVER}/api/auth/oauth2/token",
        status=401,
        json={"error": "invalid_client"},
    )
    with patch(f"{FLOW}.async_forget_client_id") as forget:
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.ABORT
    forget.assert_awaited_once_with(hass, SERVER)


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
async def test_oauth_rejected_forgets_client(
    hass: HomeAssistant,
    mock_client: MockClient,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    """WatchFor sends the browser back with an error: register fresh next time."""
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID):
        result = await _start(hass, "oauth")
    state = (await _oauth_external(hass, result))["state"]
    client = await hass_client_no_auth()
    resp = await client.get(f"{CALLBACK_PATH}?error=invalid_client&state={state}")
    assert resp.status == 200
    with patch(f"{FLOW}.async_forget_client_id") as forget:
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "user_rejected_authorize"
    forget.assert_awaited_once_with(hass, SERVER)


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
async def test_oauth_single_organization(
    hass: HomeAssistant,
    mock_client: MockClient,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Sign in with one organization: straight to the analysis."""
    seen: list[str] = []

    async def list_organizations(self: WatchForClient) -> list[dict[str, Any]]:
        # The client authenticates with the access token just obtained.
        seen.append(await self._authorization())
        return [{"id": ORG_ID, "name": None, "plan": "Free", "role": "member"}]

    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID) as get_id:
        result = await _start(hass, "oauth")
    get_id.assert_awaited_once_with(hass, SERVER, home_only=False)
    with patch.object(WatchForClient, "list_organizations", list_organizations):
        result = await _oauth_callback(
            hass, hass_client_no_auth, aioclient_mock, result
        )
    assert seen == ["Bearer oauth-access-token"]
    result = await _finish_analysis(hass, result)
    # A member cannot create monitors: read-only package.
    assert _schema_keys(result) == {"show_monitors", "sidebar_dashboard"}

    token_request = aioclient_mock.mock_calls[0][2]
    assert token_request["resource"] == f"{SERVER}/api/v1"
    assert token_request["client_id"] == CLIENT_ID
    assert token_request["code_verifier"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"show_monitors": True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_read_only"
    assert result["title"] == "WatchFor"
    data = result["data"]
    assert data[CONF_AUTH_TYPE] == AUTH_OAUTH
    # Not offered by this server: read + write, as before 0.7.
    assert data[CONF_ACCESS] == "write"
    assert data[CONF_CLIENT_ID] == CLIENT_ID
    assert data[CONF_SERVER] == SERVER
    assert data[CONF_ORGANIZATION_ID] == ORG_ID
    assert data[CONF_ORGANIZATION_NAME] == "WatchFor"
    assert data["auth_implementation"] == DOMAIN
    assert data["token"]["access_token"] == "oauth-access-token"


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
@pytest.mark.parametrize(
    ("orgs", "expected_default"),
    [
        (ORGS, ORG_ID),
        ([{**org, "is_default": False} for org in ORGS], "org_other"),
    ],
)
async def test_oauth_several_organizations(
    hass: HomeAssistant,
    mock_client: MockClient,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    orgs: list[dict[str, Any]],
    expected_default: str,
) -> None:
    """Several organizations: pick one (the default is pre-selected)."""
    mock_client.list_organizations.return_value = orgs
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID):
        result = await _start(hass, "oauth")
    result = await _oauth_callback(hass, hass_client_no_auth, aioclient_mock, result)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "organization"
    schema = result["data_schema"].schema
    key = next(iter(schema))
    assert key.default() == expected_default
    options = schema[key].config["options"]
    assert options[1] == {"value": ORG_ID, "label": f"{ORG_NAME} (Pro, owner)"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"organization": ORG_ID}
    )
    result = await _finish_analysis(hass, result)
    assert "alive" in _schema_keys(result)  # owner may write
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "alive": True,
            "backups": False,
            "device_health": False,
            "system_health": False,
            "show_monitors": True,
        },
    )
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == ORG_NAME
    assert result["result"].unique_id == ORG_ID


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
@pytest.mark.parametrize(
    ("orgs", "side_effect", "reason"),
    [
        ([], None, "no_organization"),
        ([], WatchForConnectionError("down"), "cannot_connect"),
    ],
)
async def test_oauth_organization_errors(
    hass: HomeAssistant,
    mock_client: MockClient,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    orgs: list[dict[str, Any]],
    side_effect: Exception | None,
    reason: str,
) -> None:
    """No organization or no connection after sign-in aborts."""
    mock_client.list_organizations.return_value = orgs
    mock_client.list_organizations.side_effect = side_effect
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID):
        result = await _start(hass, "oauth")
    result = await _oauth_callback(hass, hass_client_no_auth, aioclient_mock, result)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason


@pytest.mark.parametrize("error", [OAuthUnavailableError("no"), RuntimeError("no")])
async def test_oauth_unavailable(hass: HomeAssistant, error: Exception) -> None:
    """No client registration (or no request context) aborts the sign-in."""
    with patch(f"{FLOW}.async_get_client_id", side_effect=error):
        result = await _start(hass, "oauth")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "oauth_unavailable"


# ---------------------------------------------------------- reauth/reconfigure


def _oauth_entry(**overrides: Any) -> MockConfigEntry:
    data = {
        CONF_AUTH_TYPE: AUTH_OAUTH,
        CONF_SERVER: SERVER,
        CONF_CLIENT_ID: CLIENT_ID,
        CONF_ORGANIZATION_ID: ORG_ID,
        CONF_ORGANIZATION_NAME: ORG_NAME,
        "auth_implementation": DOMAIN,
        "token": {**TOKEN, "expires_at": 0},
    }
    data.update(overrides)
    return MockConfigEntry(domain=DOMAIN, title=ORG_NAME, unique_id=ORG_ID, data=data)


async def test_reauth_api_key(hass: HomeAssistant, mock_client: MockClient) -> None:
    """A new key (even read-only) replaces the old one."""
    entry = MockConfigEntry(
        domain=DOMAIN, title=ORG_NAME, unique_id=ORG_ID, data=entry_data()
    )
    entry.add_to_hass(hass)
    mock_client.get_me.return_value = make_identity(scope="read")
    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "api_key"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wf_live_newkey"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "wf_live_newkey"
    # The home survives the reauth.
    assert entry.data[CONF_HOME] == entry_data()[CONF_HOME]
    # The entry reloads on the new sign-in: done before the test ends (never
    # during teardown, where its save would come after the final write).
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_reauth_api_key_wrong_organization(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """A key of another organization is refused."""
    entry = MockConfigEntry(
        domain=DOMAIN, title=ORG_NAME, unique_id=ORG_ID, data=entry_data()
    )
    entry.add_to_hass(hass)
    mock_client.get_me.return_value = make_identity(org_id="org_else")
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wf_live_other"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_organization"
    assert entry.data[CONF_API_KEY] == API_KEY


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
@pytest.mark.parametrize(
    ("orgs", "reason"),
    [
        (ORGS, "reauth_successful"),
        ([ORGS[0]], "wrong_organization"),
    ],
)
async def test_reauth_oauth(
    hass: HomeAssistant,
    mock_client: MockClient,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    orgs: list[dict[str, Any]],
    reason: str,
) -> None:
    """OAuth reauth confirms, signs in again and checks the organization."""
    entry = _oauth_entry()
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["organization"] == ORG_NAME

    mock_client.list_organizations.return_value = orgs
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await _oauth_callback(hass, hass_client_no_auth, aioclient_mock, result)
    if len(orgs) > 1:
        assert result["step_id"] == "organization"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"organization": ORG_ID}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason
    if reason == "reauth_successful":
        assert entry.data["token"]["access_token"] == "oauth-access-token"
        assert entry.data["token"]["expires_at"] > 0
        # The entry reloads on the new sign-in: done before the test ends
        # (never during teardown, where its save would come after the final
        # write).
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED


async def test_reconfigure_api_key(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Reconfigure replaces the key without the read-only detour."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=ORG_NAME,
        unique_id=ORG_ID,
        data=entry_data(**{CONF_SERVER: "https://self.example"}),
    )
    entry.add_to_hass(hass)
    mock_client.get_me.return_value = make_identity(scope="read")
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "api_key"
    assert result["description_placeholders"]["keys_url"].startswith(
        "https://self.example/"
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wf_live_rotated"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_API_KEY] == "wf_live_rotated"
    assert entry.data[CONF_SERVER] == "https://self.example"
    # The entry reloads on the new sign-in: done before the test ends (never
    # during teardown, where its save would come after the final write).
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


@pytest.mark.usefixtures("current_request_with_host", "oauth_ready")
async def test_reconfigure_oauth(
    hass: HomeAssistant,
    mock_client: MockClient,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Reconfigure of an OAuth entry signs in again."""
    entry = _oauth_entry()
    entry.add_to_hass(hass)
    mock_client.list_organizations.return_value = [ORGS[1]]
    with patch(f"{FLOW}.async_get_client_id", return_value=CLIENT_ID):
        result = await entry.start_reconfigure_flow(hass)
    result = await _oauth_callback(hass, hass_client_no_auth, aioclient_mock, result)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["token"]["access_token"] == "oauth-access-token"
    # The entry reloads on the new sign-in: done before the test ends (never
    # during teardown, where its save would come after the final write).
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
