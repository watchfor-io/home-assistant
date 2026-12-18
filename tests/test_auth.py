"""Tests for 'Sign in with WatchFor' (OAuth client registration)."""

from __future__ import annotations

from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.watchfor.auth import (
    STORAGE_KEY,
    OAuthUnavailableError,
    WatchForOAuth2Implementation,
    async_forget_client_id,
    async_get_client_id,
)

SERVER = "https://watchfor.example"
REGISTER_URL = f"{SERVER}/api/auth/oauth2/register"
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
