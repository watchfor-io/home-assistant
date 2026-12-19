"""Sign in with WatchFor: OAuth 2.1 (authorization code + PKCE).

WatchFor's authorization server supports open Dynamic Client Registration,
so Home Assistant registers itself as a public client (no secret) once per
server and redirect URI, and remembers the client id in its storage. The
person signs in (or creates a free account) on watchfor.io, approves the
consent screen, and lands back in Home Assistant through
my.home-assistant.io — the standard Home Assistant OAuth redirect.
"""

from __future__ import annotations

import time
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
from .api.models import SCOPE_HOMES_OWN
from .const import (
    ACCESS_HOME_ONLY,
    ACCESS_READ,
    ACCESS_WRITE,
    DOMAIN,
    LOGGER,
    USER_AGENT,
)

OAUTH_SCOPES: Final = "read write offline_access"
# What each access asks for at sign-in (0.7: the choice at connect).
SCOPES_BY_ACCESS: Final = {
    ACCESS_WRITE: OAUTH_SCOPES,
    ACCESS_HOME_ONLY: f"read {SCOPE_HOMES_OWN} offline_access",
    ACCESS_READ: "read offline_access",
}
# A client registered for "Read + this home only" may ask for that scope too.
HOME_ONLY_CLIENT_SCOPES: Final = f"read write {SCOPE_HOMES_OWN} offline_access"
DISCOVERY_PATH: Final = "/.well-known/oauth-authorization-server"
# A discovery answer is a few kilobytes; asked again after this long.
DISCOVERY_MAX: Final = 256 * 1024
DISCOVERY_TTL_SECONDS: Final = 3600.0
# A failed read (no answer, an error page) is not asked again for this long:
# never a request per options page or setup retry while the server is down.
DISCOVERY_FAILED_TTL_SECONDS: Final = 600.0
DATA_OFFERS: Final = f"{DOMAIN}_offers_home_only"
STORAGE_KEY: Final = f"{DOMAIN}.oauth_clients"
STORAGE_VERSION: Final = 1
CLIENT_NAME: Final = "Home Assistant"
# A registration answer is a few hundred bytes; never read more than this.
REGISTER_ANSWER_MAX: Final = 64 * 1024


class OAuthUnavailableError(Exception):
    """The server does not offer what we need (discovery or registration)."""


class WatchForOAuth2Implementation(LocalOAuth2ImplementationWithPkce):
    """PKCE public client with WatchFor's scopes and resource indicator."""

    def __init__(
        self,
        hass: HomeAssistant,
        server: str,
        client_id: str,
        scopes: str = OAUTH_SCOPES,
    ) -> None:
        """Create the implementation for one server and client id."""
        self.scopes = scopes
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
            "scope": self.scopes,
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


async def async_get_client_id(
    hass: HomeAssistant, server: str, *, home_only: bool = False
) -> str:
    """Return a registered client id for this server, registering if needed.

    ``home_only``: a client registered with "Read + this home only" too (a
    client of its own, so a server without it never sees the scope).
    """
    redirect_uri = async_get_redirect_uri(hass)
    store: Store[dict[str, str]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    known = await store.async_load() or {}
    cache_key = f"{server}|{redirect_uri}" + ("|home_only" if home_only else "")
    if client_id := known.get(cache_key):
        return client_id
    client_id = await _async_register_client(
        async_get_clientsession(hass),
        server,
        redirect_uri,
        HOME_ONLY_CLIENT_SCOPES if home_only else OAUTH_SCOPES,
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
    session: aiohttp.ClientSession,
    server: str,
    redirect_uri: str,
    scopes: str = OAUTH_SCOPES,
) -> str:
    """Register Home Assistant as a public OAuth client (RFC 7591)."""
    body = {
        "client_name": CLIENT_NAME,
        "redirect_uris": [redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
        "scope": scopes,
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


async def async_offers_home_only(hass: HomeAssistant, server: str) -> bool:
    """The server offers "Read + this home only" (``homes:own``).

    It says so in its OAuth discovery's ``scopes_supported`` (WatchFor
    lists the scope once Homes is public). Anything else, an error
    included, means no: the connection stays read + write as before. The
    answer is kept for an hour, a failed read for 10 minutes.
    """
    cache: dict[str, tuple[float, bool]] = hass.data.setdefault(DATA_OFFERS, {})
    now = time.monotonic()
    if (hit := cache.get(server)) is not None and now < hit[0]:
        return hit[1]
    offers = False
    ttl = DISCOVERY_FAILED_TTL_SECONDS
    try:
        async with async_get_clientsession(hass).get(
            f"{server}{DISCOVERY_PATH}",
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=aiohttp.ClientTimeout(total=10),
            # Only this server: a redirect is no answer.
            allow_redirects=False,
        ) as resp:
            if resp.status == 200:
                data = parse_json(
                    decode_body(resp, await read_body(resp, DISCOVERY_MAX))
                )
                scopes = (
                    data.get("scopes_supported") if isinstance(data, dict) else None
                )
                offers = isinstance(scopes, list) and SCOPE_HOMES_OWN in scopes
                ttl = DISCOVERY_TTL_SECONDS
    except (TimeoutError, aiohttp.ClientError, WatchForError) as err:
        # Not known now: asked again in 10 minutes.
        LOGGER.debug("OAuth discovery not read: %s", err)
    cache[server] = (now + ttl, offers)
    return offers
