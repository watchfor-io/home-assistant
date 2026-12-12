"""Heartbeat pings to WatchFor's ingest endpoint (``/p/<token>``).

Pings need no API key: the token inside the ping URL is the only secret.
"""

from __future__ import annotations

import asyncio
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
