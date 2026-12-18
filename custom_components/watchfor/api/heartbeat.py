"""Heartbeat pings to WatchFor's ingest endpoint (``/p/<token>``).

Pings need no API key: the token inside the ping URL is the only secret. A
ping goes only to the WatchFor server the install talks to or its ingest
host (``ingest.watchfor.io`` for ``watchfor.io``), never follows a
redirect, and reads no answer body.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import re
from typing import Final, Literal

import aiohttp

from .client import normalize_server, url_origin
from .exceptions import WatchForConnectionError, WatchForError, WatchForRateLimitError

_LOGGER = logging.getLogger(__name__)

MAX_BODY_BYTES: Final = 10 * 1024
PingSignal = Literal["success", "fail", "start"]
# The ingest host next to a server: ``ingest.watchfor.io`` (a sub-domain of
# ``watchfor.io``) or ``ingest-<name>.<domain>`` beside ``<server>.<domain>``,
# the latter only within WatchFor's own domains (production and staging).
INGEST_LABEL_RE: Final = re.compile(r"ingest(?:-[a-z0-9-]{1,40})?", re.ASCII)
WATCHFOR_DOMAINS: Final = frozenset({"watchfor.io", "innospike.com"})


def ping_url_allowed(ping_url: str, server: str) -> bool:
    """The ping URL is on the WatchFor server or its ingest host.

    The server itself (any scheme it uses, so a local test server works); a
    host under the server's own (``ingest.watchfor.io``); or an ``ingest…``
    host beside it in one of WatchFor's own domains (never any other
    registrable domain, where a neighbour may belong to someone else).
    Https only for the last two.
    """
    ping = url_origin(ping_url)
    own = url_origin(normalize_server(server))
    if ping is None or own is None:
        return False
    if ping == own:
        return True
    scheme, host, port = ping
    if scheme != "https" or port != 443:
        return False
    own_host = own[1]
    if host.endswith(f".{own_host}"):
        return True
    label, _, domain = host.partition(".")
    _, _, own_domain = own_host.partition(".")
    return (
        domain in WATCHFOR_DOMAINS
        and domain == own_domain
        and bool(INGEST_LABEL_RE.fullmatch(label))
    )


def _refuse_foreign(ping_url: str, server: str) -> None:
    if not ping_url_allowed(ping_url, server):
        # Never the URL itself: it holds the token.
        raise WatchForError(
            "Refusing a ping outside the WatchFor server", code="ping_url_refused"
        )


def _refuse_redirect(status: int) -> None:
    if 300 <= status < 400:
        raise WatchForError(
            f"Ping answered with a redirect (HTTP {status})", status=status
        )


def truncate_body(text: str, limit: int = MAX_BODY_BYTES) -> str:
    """Cut ``text`` to the ingest body limit without splitting a character."""
    data = text.encode()
    if len(data) <= limit:
        return text
    cut = data[: limit - 3].decode(errors="ignore")
    return f"{cut}..."


async def send_ping(
    session: aiohttp.ClientSession,
    ping_url: str,
    signal: PingSignal = "success",
    body: str | None = None,
    *,
    server: str,
    user_agent: str = "watchfor-python",
    request_timeout: float = 15.0,
    content_type: str = "text/plain; charset=utf-8",
) -> None:
    """Send one ping; raise a WatchFor error when it was not recorded.

    ``server``: the WatchFor server of the install; a ping URL elsewhere is
    refused before anything is sent. ``content_type="application/json"``
    for structured reports (the sender keeps those under the size limit
    itself).
    """
    _refuse_foreign(ping_url, server)
    url = ping_url.rstrip("/")
    if signal == "fail":
        url = f"{url}/fail"
    elif signal == "start":
        url = f"{url}/start"
    data = truncate_body(body).encode() if body else None
    headers = {"User-Agent": user_agent}
    if data is not None:
        headers["Content-Type"] = content_type
    try:
        async with session.post(
            url,
            data=data,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=request_timeout),
            allow_redirects=False,
        ) as resp:
            _refuse_redirect(resp.status)
            if resp.status == 429:
                raise WatchForRateLimitError("Heartbeat ping rate limited")
            if resp.status == 404:
                raise WatchForError(
                    "Heartbeat monitor no longer exists", status=404, code="not_found"
                )
            if resp.status >= 400:
                raise WatchForError(
                    f"Ping failed with HTTP {resp.status}", status=resp.status
                )
    except (TimeoutError, aiohttp.ClientError, asyncio.CancelledError) as err:
        if isinstance(err, asyncio.CancelledError):
            raise
        # Never the exception text: aiohttp errors can contain the ping URL.
        raise WatchForConnectionError(
            f"Could not deliver heartbeat ping ({type(err).__name__})"
        ) from err


# Ingest headers on a home token (contract: home-report-v3 wire/ingest-responses).
HEADER_ALIVE: Final = "X-WatchFor-Alive-Seconds"
HEADER_STATE: Final = "X-WatchFor-Home-State"
HEADER_COALESCED: Final = "X-WatchFor-Coalesced"
HEADER_PRIORITY: Final = "X-WatchFor-Priority"
# A period WatchFor echoes is believed within these bounds only.
ALIVE_MIN: Final = 60
ALIVE_MAX: Final = 3600


@dataclass(frozen=True, slots=True)
class HomePingAnswer:
    """What the ingest said to a home ping (200 published, 202 coalesced)."""

    status: int
    alive_seconds: int | None = None
    home_state: str | None = None
    coalesced: bool = False
    retry_after: float | None = None


def _seconds(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if 0 <= seconds <= 86_400 else None


def _alive(value: str | None) -> int | None:
    if value is None or not value.isdigit():
        return None
    seconds = int(value)
    return seconds if ALIVE_MIN <= seconds <= ALIVE_MAX else None


def clamp_alive(value: float | str | None, default: int) -> int:
    """A home's alive period (``POST /homes`` or stored), kept within 60–3600 s.

    Missing, zero, not a number, NaN or infinite: ``default``.
    """
    try:
        seconds = int(value or 0)
    except ValueError, OverflowError:
        # NaN raises ValueError, infinity OverflowError.
        return default
    if seconds <= 0:
        return default
    return max(ALIVE_MIN, min(seconds, ALIVE_MAX))


async def send_home_ping(
    session: aiohttp.ClientSession,
    ping_url: str,
    body: str | None = None,
    *,
    server: str,
    priority: bool = False,
    user_agent: str = "watchfor-python",
    request_timeout: float = 15.0,
) -> HomePingAnswer:
    """One ping to a home token: an alive ping (no body) or a v3 report.

    Always the token itself, never ``/fail``: the report says what is wrong.
    Raises WatchForRateLimitError (429, with Retry-After), WatchForError with
    the status (404 unknown token, 410 retired, others) or
    WatchForConnectionError. The body is sent as it is (the builder keeps it
    under the size limit). ``server`` as for :func:`send_ping`.
    """
    _refuse_foreign(ping_url, server)
    headers = {"User-Agent": user_agent}
    data = body.encode() if body else None
    if data is not None:
        headers["Content-Type"] = "application/json"
        if priority:
            headers[HEADER_PRIORITY] = "safety"
    try:
        async with session.post(
            ping_url.rstrip("/"),
            data=data,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=request_timeout),
            allow_redirects=False,
        ) as resp:
            _refuse_redirect(resp.status)
            retry_after = _seconds(resp.headers.get("Retry-After"))
            if resp.status == 429:
                raise WatchForRateLimitError(
                    "Home ping rate limited", retry_after=retry_after
                )
            if resp.status >= 400:
                raise WatchForError(
                    f"Home ping failed with HTTP {resp.status}", status=resp.status
                )
            return HomePingAnswer(
                status=resp.status,
                alive_seconds=_alive(resp.headers.get(HEADER_ALIVE)),
                home_state=resp.headers.get(HEADER_STATE) or None,
                coalesced=resp.status == 202
                or resp.headers.get(HEADER_COALESCED) == "1",
                retry_after=retry_after,
            )
    except (TimeoutError, aiohttp.ClientError, asyncio.CancelledError) as err:
        if isinstance(err, asyncio.CancelledError):
            raise
        # Never the exception text: aiohttp errors can contain the ping URL.
        raise WatchForConnectionError(
            f"Could not deliver home ping ({type(err).__name__})"
        ) from err
