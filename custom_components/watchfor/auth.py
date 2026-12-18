"""Sign in with WatchFor: OAuth 2.1 (authorization code + PKCE).

WatchFor's authorization server supports open Dynamic Client Registration,
so Home Assistant registers itself as a public client (no secret) once per
server and redirect URI, and remembers the client id in its storage. The
person signs in (or creates a free account) on watchfor.io, approves the
consent screen, and lands back in Home Assistant through
my.home-assistant.io — the standard Home Assistant OAuth redirect.
"""

from __future__ import annotations

from typing import Any, Final, override

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import (
    LocalOAuth2ImplementationWithPkce,
    async_get_redirect_uri,
)
from homeassistant.helpers.storage import Store

from .api import WatchForError
from .api.client import decode_body, parse_json, read_body
from .const import DOMAIN, LOGGER, USER_AGENT

OAUTH_SCOPES: Final = "read write offline_access"
STORAGE_KEY: Final = f"{DOMAIN}.oauth_clients"
STORAGE_VERSION: Final = 1
CLIENT_NAME: Final = "Home Assistant"
# A registration answer is a few hundred bytes; never read more than this.
REGISTER_ANSWER_MAX: Final = 64 * 1024


class OAuthUnavailableError(Exception):
    """The server does not offer what we need (discovery or registration)."""


class WatchForOAuth2Implementation(LocalOAuth2ImplementationWithPkce):
    """PKCE public client with WatchFor's scopes and resource indicator."""

    def __init__(self, hass: HomeAssistant, server: str, client_id: str) -> None:
        """Create the implementation for one server and client id."""
        super().__init__(
            hass,
            DOMAIN,
            client_id,
            authorize_url=f"{server}/api/auth/oauth2/authorize",
            token_url=f"{server}/api/auth/oauth2/token",
        )
        self.server = server

    @property
    @override
    def name(self) -> str:
        return "WatchFor"

    @property
    @override
    def extra_authorize_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "scope": OAUTH_SCOPES,
            "resource": f"{self.server}/api/v1",
        }
        data.update(super().extra_authorize_data)
        return data

    @property
    @override
    def extra_token_resolve_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"resource": f"{self.server}/api/v1"}
        data.update(super().extra_token_resolve_data)
        return data


async def async_get_client_id(hass: HomeAssistant, server: str) -> str:
    """Return a registered client id for this server, registering if needed."""
    redirect_uri = async_get_redirect_uri(hass)
    store: Store[dict[str, str]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    known = await store.async_load() or {}
    cache_key = f"{server}|{redirect_uri}"
    if client_id := known.get(cache_key):
        return client_id
    client_id = await _async_register_client(
        async_get_clientsession(hass), server, redirect_uri
    )
    known[cache_key] = client_id
    await store.async_save(known)
    return client_id


async def async_forget_client_id(hass: HomeAssistant, server: str) -> None:
    """Forget the cached client so the next sign-in registers a fresh one.

    Used when WatchFor no longer knows the client (invalid_client) or a
    sign-in failed for an unclear reason.
    """
    store: Store[dict[str, str]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    known = await store.async_load() or {}
    remaining = {k: v for k, v in known.items() if not k.startswith(f"{server}|")}
    if remaining != known:
        await store.async_save(remaining)


async def _async_register_client(
    session: aiohttp.ClientSession, server: str, redirect_uri: str
) -> str:
    """Register Home Assistant as a public OAuth client (RFC 7591)."""
    body = {
        "client_name": CLIENT_NAME,
        "redirect_uris": [redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
        "scope": OAUTH_SCOPES,
        "client_uri": "https://www.home-assistant.io",
        "software_id": "watchfor-home-assistant",
    }
    try:
        async with session.post(
            f"{server}/api/auth/oauth2/register",
            json=body,
            headers={"User-Agent": USER_AGENT},
            timeout=aiohttp.ClientTimeout(total=20),
            # Only this server: a redirect is a refusal, never followed.
            allow_redirects=False,
        ) as resp:
            if resp.status >= 300:
                LOGGER.debug("Client registration refused: HTTP %s", resp.status)
                raise OAuthUnavailableError(f"HTTP {resp.status}")
            data = parse_json(
                decode_body(resp, await read_body(resp, REGISTER_ANSWER_MAX))
            )
    except (TimeoutError, aiohttp.ClientError) as err:
        raise OAuthUnavailableError(repr(err)) from err
    except WatchForError as err:
        # Not JSON, or far larger than a registration answer.
        raise OAuthUnavailableError(err.message) from err
    client_id = data.get("client_id") if isinstance(data, dict) else None
    if not isinstance(client_id, str) or not client_id:
        raise OAuthUnavailableError("no client_id in registration response")
    return client_id
