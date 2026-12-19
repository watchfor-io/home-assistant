"""Tests for 'Sign in with WatchFor' (OAuth client registration)."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import aiohttp
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.watchfor.auth import (
    DISCOVERY_FAILED_TTL_SECONDS,
    DISCOVERY_TTL_SECONDS,
    SCOPES_BY_ACCESS,
    STORAGE_KEY,
    OAuthUnavailableError,
    WatchForOAuth2Implementation,
    async_forget_client_id,
    async_get_client_id,
    async_offers_home_only,
)

SERVER = "https://watchfor.example"
REGISTER_URL = f"{SERVER}/api/auth/oauth2/register"
DISCOVERY_URL = f"{SERVER}/.well-known/oauth-authorization-server"
MY_REDIRECT = "https://my.home-assistant.io/redirect/oauth"


@pytest.fixture(autouse=True)
def my_redirect(hass: HomeAssistant) -> None:
    """Use the my.home-assistant.io redirect (no request context needed)."""
    hass.config.components.add("my")


async def test_register_once_and_cache(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
) -> None:
    """Home Assistant registers once per server and redirect URI."""
    aioclient_mock.post(REGISTER_URL, json={"client_id": "client-abc"})
    assert await async_get_client_id(hass, SERVER) == "client-abc"
    assert aioclient_mock.call_count == 1
    body = aioclient_mock.mock_calls[0][2]
    assert body["redirect_uris"] == [MY_REDIRECT]
    assert body["token_endpoint_auth_method"] == "none"
    assert body["grant_types"] == ["authorization_code", "refresh_token"]
    assert body["scope"] == "read write offline_access"
    assert aioclient_mock.mock_calls[0][3]["User-Agent"].startswith(
        "WatchFor-HomeAssistant/"
    )

    assert await async_get_client_id(hass, SERVER) == "client-abc"
    assert aioclient_mock.call_count == 1
    await hass.async_block_till_done()
    assert hass_storage[STORAGE_KEY]["data"] == {
        f"{SERVER}|{MY_REDIRECT}": "client-abc"
    }


async def test_forget_client_id(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
) -> None:
    """Forgetting drops only this server's client; the next sign-in registers."""
    aioclient_mock.post(REGISTER_URL, json={"client_id": "client-abc"})
    assert await async_get_client_id(hass, SERVER) == "client-abc"
    other = "https://other.example"
    aioclient_mock.post(f"{other}/api/auth/oauth2/register", json={"client_id": "o"})
    assert await async_get_client_id(hass, other) == "o"
    await async_forget_client_id(hass, SERVER)
    await async_forget_client_id(hass, SERVER)  # nothing left: no write
    await hass.async_block_till_done()
    assert hass_storage[STORAGE_KEY]["data"] == {f"{other}|{MY_REDIRECT}": "o"}
    aioclient_mock.clear_requests()
    aioclient_mock.post(REGISTER_URL, json={"client_id": "client-new"})
    assert await async_get_client_id(hass, SERVER) == "client-new"


@pytest.mark.parametrize(
    "mock_kwargs",
    [
        {"status": 400, "json": {"error": "invalid_client_metadata"}},
        {"exc": aiohttp.ClientError("refused")},
        {"exc": TimeoutError()},
        {"json": {"client_secret": "nope"}},
        {"json": ["not", "a", "dict"]},
        {"json": {"client_id": ""}},
        # 0.6.7: a redirect is never followed; an answer that isn't JSON or
        # is far too large is a refusal, not a crash.
        {"status": 302, "headers": {"Location": "https://evil.example/"}},
        {"text": "<html>Sign in</html>"},
        {"text": '{"client_id": "' + "x" * 70_000 + '"}'},
    ],
)
async def test_register_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict[str, Any],
) -> None:
    """Every registration failure means OAuth is unavailable."""
    aioclient_mock.post(REGISTER_URL, **mock_kwargs)
    with pytest.raises(OAuthUnavailableError):
        await async_get_client_id(hass, SERVER)


async def test_implementation(hass: HomeAssistant) -> None:
    """PKCE public client with WatchFor's scopes and resource indicator."""
    impl = WatchForOAuth2Implementation(hass, SERVER, "client-abc")
    assert impl.name == "WatchFor"
    assert impl.domain == "watchfor"
    assert impl.authorize_url == f"{SERVER}/api/auth/oauth2/authorize"
    assert impl.token_url == f"{SERVER}/api/auth/oauth2/token"
    authorize = impl.extra_authorize_data
    assert authorize["scope"] == "read write offline_access"
    assert authorize["resource"] == f"{SERVER}/api/v1"
    assert authorize["code_challenge_method"] == "S256"
    assert authorize["code_challenge"]
    token = impl.extra_token_resolve_data
    assert token == {
        "resource": f"{SERVER}/api/v1",
        "code_verifier": impl.code_verifier,
    }


# --------------------------------------------- 0.7: "Read + this home only"


async def test_home_only_client_is_its_own(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
) -> None:
    """A client for "this home only" is registered (and kept) on its own.

    It may ask for ``homes:own`` too; the ordinary client never does, so a
    server without the scope never sees it. Forgetting drops both.
    """
    aioclient_mock.post(REGISTER_URL, json={"client_id": "client-abc"})
    assert await async_get_client_id(hass, SERVER) == "client-abc"
    aioclient_mock.clear_requests()
    aioclient_mock.post(REGISTER_URL, json={"client_id": "client-own"})
    assert await async_get_client_id(hass, SERVER, home_only=True) == "client-own"
    assert aioclient_mock.mock_calls[0][2]["scope"] == (
        "read write homes:own offline_access"
    )
    assert await async_get_client_id(hass, SERVER, home_only=True) == "client-own"
    assert aioclient_mock.call_count == 1
    await hass.async_block_till_done()
    assert hass_storage[STORAGE_KEY]["data"] == {
        f"{SERVER}|{MY_REDIRECT}": "client-abc",
        f"{SERVER}|{MY_REDIRECT}|home_only": "client-own",
    }
    await async_forget_client_id(hass, SERVER)
    await hass.async_block_till_done()
    assert hass_storage[STORAGE_KEY]["data"] == {}


@pytest.mark.parametrize(
    ("access", "scope"),
    [
        ("write", "read write offline_access"),
        ("home_only", "read homes:own offline_access"),
        ("read", "read offline_access"),
    ],
)
async def test_implementation_scopes(
    hass: HomeAssistant, access: str, scope: str
) -> None:
    """Each access asks for its own scopes at sign-in."""
    assert SCOPES_BY_ACCESS[access] == scope
    impl = WatchForOAuth2Implementation(hass, SERVER, "client-abc", scope)
    assert impl.extra_authorize_data["scope"] == scope


@pytest.mark.parametrize(
    ("mock_kwargs", "offers"),
    [
        ({"json": {"scopes_supported": ["read", "write", "homes:own"]}}, True),
        ({"json": {"scopes_supported": ["read", "write", "offline_access"]}}, False),
        ({"json": {"scopes_supported": "homes:own"}}, False),
        ({"json": ["homes:own"]}, False),
        ({"status": 404, "json": {"error": "not_found"}}, False),
        # A redirect is no answer (never followed).
        ({"status": 302, "headers": {"Location": "https://evil.example/"}}, False),
    ],
)
async def test_offers_home_only(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict[str, Any],
    offers: bool,
) -> None:
    """The choice shows only where the discovery lists ``homes:own``; kept 1 h."""
    aioclient_mock.get(DISCOVERY_URL, **mock_kwargs)
    assert await async_offers_home_only(hass, SERVER) is offers
    assert await async_offers_home_only(hass, SERVER) is offers
    assert aioclient_mock.call_count == 1
    assert aioclient_mock.mock_calls[0][3]["User-Agent"].startswith(
        "WatchFor-HomeAssistant/"
    )


async def test_offers_home_only_asks_again_after_an_hour(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The answer is kept for an hour, then read again."""
    aioclient_mock.get(DISCOVERY_URL, json={"scopes_supported": ["read"]})
    with patch("custom_components.watchfor.auth.time.monotonic", return_value=1000.0):
        assert await async_offers_home_only(hass, SERVER) is False
    aioclient_mock.clear_requests()
    aioclient_mock.get(DISCOVERY_URL, json={"scopes_supported": ["homes:own"]})
    later = 1000.0 + DISCOVERY_TTL_SECONDS + 1
    with patch("custom_components.watchfor.auth.time.monotonic", return_value=later):
        assert await async_offers_home_only(hass, SERVER) is True
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize(
    "mock_kwargs",
    [
        {"exc": aiohttp.ClientError("refused")},
        {"exc": TimeoutError()},
        {"text": "<html>not json</html>"},
        {"status": 503, "text": "down"},
    ],
)
async def test_offers_home_only_errors_are_kept_10_minutes(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict[str, Any],
) -> None:
    """No answer means no choice now, asked again only after 10 minutes.

    Never a request per options page or setup retry while the server is down.
    """
    aioclient_mock.get(DISCOVERY_URL, **mock_kwargs)
    monotonic = "custom_components.watchfor.auth.time.monotonic"
    with patch(monotonic, return_value=1000.0):
        assert await async_offers_home_only(hass, SERVER) is False
    with patch(monotonic, return_value=1000.0 + DISCOVERY_FAILED_TTL_SECONDS - 1):
        assert await async_offers_home_only(hass, SERVER) is False
    assert aioclient_mock.call_count == 1
    aioclient_mock.clear_requests()
    aioclient_mock.get(DISCOVERY_URL, json={"scopes_supported": ["homes:own"]})
    with patch(monotonic, return_value=1000.0 + DISCOVERY_FAILED_TTL_SECONDS + 1):
        assert await async_offers_home_only(hass, SERVER) is True
    assert aioclient_mock.call_count == 1
