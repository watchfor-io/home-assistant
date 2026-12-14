"""Heartbeat pings to WatchFor's ingest endpoint (``/p/<token>``).

Pings need no API key: the token inside the ping URL is the only secret.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from typing import Final, Literal

import aiohttp

from .exceptions import WatchForConnectionError, WatchForError, WatchForRateLimitError

_LOGGER = logging.getLogger(__name__)

MAX_BODY_BYTES: Final = 10 * 1024
PingSignal = Literal["success", "fail", "start"]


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
    user_agent: str = "watchfor-python",
    request_timeout: float = 15.0,
    content_type: str = "text/plain; charset=utf-8",
) -> None:
    """Send one ping; raise a WatchFor error when it was not recorded.

    ``content_type="application/json"`` for structured reports (the sender
    keeps those under the size limit itself).
    """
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
        ) as resp:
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


async def send_home_ping(
    session: aiohttp.ClientSession,
    ping_url: str,
    body: str | None = None,
    *,
    priority: bool = False,
    user_agent: str = "watchfor-python",
    request_timeout: float = 15.0,
) -> HomePingAnswer:
    """One ping to a home token: an alive ping (no body) or a v3 report.

    Always the token itself, never ``/fail``: the report says what is wrong.
    Raises WatchForRateLimitError (429, with Retry-After), WatchForError with
    the status (404 unknown token, 410 retired, others) or
    WatchForConnectionError. The body is sent as it is (the builder keeps it
    under the size limit).
    """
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
        ) as resp:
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
