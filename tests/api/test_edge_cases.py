"""Edge cases of the API package not covered by test_client.py."""

from __future__ import annotations

import asyncio

import pytest

from custom_components.watchfor.api import Summary, send_home_ping

from .fake_http import FakeSession


async def test_send_ping_cancelled_is_not_wrapped() -> None:
    """Cancelling a ping (Home Assistant stopping) propagates unchanged."""
    session = FakeSession()
    session.post("https://ingest.example/p/tok", exception=asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        await send_home_ping(
            session,  # type: ignore[arg-type]
            "https://ingest.example/p/tok",
            server="https://example",
        )


def test_summary_tolerates_odd_numbers() -> None:
    """Booleans are not counts; floats are truncated."""
    summary = Summary.from_api({"monitors": {"total": True, "up": 3.9}})
    assert summary.monitors_total == 0
    assert summary.monitors_up == 3
