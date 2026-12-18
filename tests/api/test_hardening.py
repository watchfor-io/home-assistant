"""0.6.7 hardening of the client: capped reads, JSON, redirects, ping hosts."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.watchfor.api import (
    WatchForClient,
    WatchForError,
    WatchForServerError,
    clamp_alive,
    ping_url_allowed,
    same_origin,
    send_home_ping,
    send_ping,
)
from custom_components.watchfor.api.client import (
    MAX_ERROR_BODY_BYTES,
    MAX_RESPONSE_BYTES,
    READ_CHUNK,
)

from .fake_http import FakeSession

SERVER = "https://watchfor.example"
BASE = f"{SERVER}/api/v1"
PING = "https://ingest.watchfor.example/p/token"


@pytest.fixture(autouse=True)
def no_sleep() -> AsyncIterator[AsyncMock]:
    with patch(
        "custom_components.watchfor.api.client.asyncio.sleep", new=AsyncMock()
    ) as sleep:
        yield sleep


def client(fake: FakeSession) -> WatchForClient:
    return WatchForClient(fake, "wf_live_test", server=SERVER)  # type: ignore[arg-type]


async def test_an_answer_over_the_cap_is_an_error_and_never_read_whole() -> None:
    """Over 5 MB (as decompressed): WatchForError, reading stops at the cap."""
    fake = FakeSession()
    huge = b"[" + b"0," * (MAX_RESPONSE_BYTES // 2) + b"0]"
    fake.get(f"{BASE}/summary", raw=huge, status=200)
    with pytest.raises(WatchForError, match="larger than 5 MB"):
        await client(fake).get_summary()
    read = fake.responses[-1].content.read_bytes
    assert MAX_RESPONSE_BYTES < read <= MAX_RESPONSE_BYTES + READ_CHUNK
    # Not retried: a second answer would be as large.
    assert len(fake.calls) == 1
    # Exactly at the cap is fine.
    fake.get(f"{BASE}/locations", raw=b'{"data":[]}'.ljust(MAX_RESPONSE_BYTES))
    assert await client(fake).list_locations() == {"data": []}


async def test_the_metrics_export_has_a_larger_cap() -> None:
    """The Prometheus text of a big organization still reads (16 MB cap)."""
    fake = FakeSession()
    line = 'watchfor_monitor_uptime_ratio{monitor_id="m1",window="24h"} 1\n'
    text = "# padding\n" * (MAX_RESPONSE_BYTES // 10 + 1) + line
    fake.get(f"{BASE}/metrics", body=text)
    metrics = await client(fake).get_monitor_metrics()
    assert metrics["m1"].uptime_24h == 100.0


async def test_an_answer_that_is_not_json_is_a_watchfor_error() -> None:
    """A 200 with HTML or broken JSON never escapes as a ValueError."""
    fake = FakeSession()
    for body in ("<html>Maintenance</html>", '{"data": [', "[" * 100_000):
        fake.get(f"{BASE}/plan", body=body)
        with pytest.raises(WatchForError, match="not valid JSON") as info:
            await client(fake).get_plan()
        assert type(info.value) is WatchForError
        assert info.value.status == 200


async def test_text_in_its_charset_or_utf8() -> None:
    """The charset of the answer is used; an unknown one reads as UTF-8."""
    fake = FakeSession()
    fake.get(
        f"{BASE}/me",
        raw='{"organization": {"name": "Šeima"}}'.encode("iso-8859-13"),
        headers={"Content-Type": "application/json; charset=iso-8859-13"},
    )
    assert (await client(fake).get_me()).organization.name == "Šeima"
    fake.get(
        f"{BASE}/me",
        raw='{"organization": {"name": "Šeima"}}'.encode(),
        headers={"Content-Type": "application/json; charset=x-no-such"},
    )
    assert (await client(fake).get_me()).organization.name == "Šeima"


async def test_an_error_body_is_read_only_in_part() -> None:
    """A huge error page: the first 64 KB are read, the message is short."""
    fake = FakeSession()
    fake.get(f"{BASE}/summary", status=500, raw=b"x" * (MAX_ERROR_BODY_BYTES * 10))
    with pytest.raises(WatchForServerError) as info:
        await client(fake).get_summary()
    assert len(info.value.message) == 300
    assert fake.responses[-1].content.read_bytes <= MAX_ERROR_BODY_BYTES + READ_CHUNK


async def test_redirects_are_never_followed() -> None:
    """The key goes only to this server: a 3xx is an error, not a hop."""
    fake = FakeSession()
    fake.get(f"{BASE}/me", status=302, headers={"Location": "https://evil.example/"})
    with pytest.raises(WatchForError, match="redirect") as info:
        await client(fake).get_me()
    assert info.value.status == 302
    assert fake.calls[-1][2]["allow_redirects"] is False
    assert len(fake.calls) == 1


async def test_pings_never_follow_redirects() -> None:
    """A ping answered 301/307 was not recorded; nothing is followed."""
    fake = FakeSession()
    fake.post(PING, status=307, headers={"Location": "https://evil.example/"})
    with pytest.raises(WatchForError, match="redirect"):
        await send_ping(fake, PING, server=SERVER)  # type: ignore[arg-type]
    fake.post(PING, status=301, headers={"Location": "https://evil.example/"})
    with pytest.raises(WatchForError, match="redirect") as info:
        await send_home_ping(fake, PING, server=SERVER)  # type: ignore[arg-type]
    assert info.value.status == 301
    assert all(call[2]["allow_redirects"] is False for call in fake.calls)


async def test_a_ping_url_elsewhere_is_refused_before_sending() -> None:
    """Never a ping (with the report in it) to a host WatchFor doesn't own."""
    fake = FakeSession()
    for url in ("https://evil.example/p/token", "http://ingest.watchfor.example/p/t"):
        with pytest.raises(WatchForError) as info:
            await send_ping(fake, url, "fail", "body", server=SERVER)  # type: ignore[arg-type]
        assert info.value.code == "ping_url_refused"
        assert "token" not in str(info.value)
        with pytest.raises(WatchForError) as info:
            await send_home_ping(fake, url, '{"x":1}', server=SERVER)  # type: ignore[arg-type]
        assert info.value.code == "ping_url_refused"
    assert fake.calls == []


@pytest.mark.parametrize(
    ("url", "server", "allowed"),
    [
        # The server itself, its ingest sub-domain (watchfor.io's real one).
        ("https://watchfor.io/p/t", "https://watchfor.io", True),
        ("https://ingest.watchfor.io/p/t", "https://watchfor.io", True),
        ("https://ingest.watchfor.io:443/p/t", "watchfor.io/", True),
        # An ingest host beside the server: only in WatchFor's own domains
        # (staging's, production's), never in any other registrable domain.
        (
            "https://ingest-stage.innospike.com/p/t",
            "https://watchfor-stage.innospike.com",
            True,
        ),
        ("https://ingest.watchfor.io/p/t", "https://www.watchfor.io", True),
        ("https://ingest-stage.example.com/p/t", "https://wf-stage.example.com", False),
        ("https://ingest.example.com/p/t", "https://wf.example.com", False),
        ("https://ingest.co.uk/p/t", "https://watchfor.co.uk", False),
        ("https://ingest-x.innospike.com/p/t", "https://watchfor.io", False),
        (
            "https://www.innospike.com/p/t",
            "https://watchfor-stage.innospike.com",
            False,
        ),
        # A local test server over http, same origin only.
        ("http://127.0.0.1:8123/p/t", "http://127.0.0.1:8123", True),
        ("http://127.0.0.1:9999/p/t", "http://127.0.0.1:8123", False),
        ("http://ingest.watchfor.io/p/t", "https://watchfor.io", False),
        ("https://ingest.watchfor.io:8443/p/t", "https://watchfor.io", False),
        ("https://evil.example/p/t", "https://watchfor.io", False),
        ("https://watchfor.io.evil.example/p/t", "https://watchfor.io", False),
        ("https://evilwatchfor.io/p/t", "https://watchfor.io", False),
        # Beside a two-label server is any other site: never.
        ("https://ingest.io/p/t", "https://watchfor.io", False),
        ("https://www.example.com/p/t", "https://wf.example.com", False),
        ("https://ingest.other.com/p/t", "https://wf.example.com", False),
        ("https://user:pw@ingest.watchfor.io/p/t", "https://watchfor.io", False),
        ("ftp://watchfor.io/p/t", "https://watchfor.io", False),
        ("https://[::1/p/t", "https://watchfor.io", False),
        ("", "https://watchfor.io", False),
        ("https://watchfor.io/p/t", "https://[::1", False),
    ],
)
def test_ping_hosts(url: str, server: str, allowed: bool) -> None:
    assert ping_url_allowed(url, server) is allowed


def test_same_origin() -> None:
    assert same_origin("https://watchfor.io/dashboard/x", "https://watchfor.io/")
    assert same_origin("HTTPS://WatchFor.IO:443/x", "watchfor.io")
    assert not same_origin("https://watchfor.io.evil/x", "https://watchfor.io")
    assert not same_origin("javascript:alert(1)", "https://watchfor.io")
    assert not same_origin("//watchfor.io/x", "https://watchfor.io")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (float("nan"), 120),
        (float("inf"), 120),
        (float("-inf"), 120),
        ("1e999", 120),
        (5, 60),
        (60, 60),
        (300, 300),
        (86_400, 3600),
        (0, 120),
        (None, 120),
        (-30, 120),
        ("900", 900),
        ("soon", 120),
        (90.7, 90),
    ],
)
def test_clamp_alive(value: Any, expected: int) -> None:
    assert clamp_alive(value, 120) == expected


async def test_json_is_strict() -> None:
    """NaN, Infinity and numbers beyond a float are no JSON: an error, no crash."""
    fake = FakeSession()
    for body in (
        '{"monitors": {"total": NaN}}',
        '{"monitors": {"total": Infinity}}',
        '{"monitors": {"total": -Infinity}}',
        '{"monitors": {"total": 1e999}}',
    ):
        fake.get(f"{BASE}/summary", body=body)
        with pytest.raises(WatchForError, match="not valid JSON"):
            await client(fake).get_summary()
    fake.get(f"{BASE}/summary", body='{"monitors": {"total": 2.5e3}}')
    assert (await client(fake).get_summary()).monitors_total == 2500


async def test_an_error_page_nested_beyond_reason() -> None:
    """A 4xx/5xx body nested too deep for JSON: its text, never RecursionError."""
    fake = FakeSession()
    fake.get(f"{BASE}/plan", status=500, body="[" * 100_000)
    with pytest.raises(WatchForServerError) as info:
        await client(fake).get_plan()
    assert info.value.message == "[" * 300


def test_integers_from_odd_floats() -> None:
    """A float with no integer (NaN, infinity) is the default, never a crash."""
    from custom_components.watchfor.api.models import _int  # noqa: PLC0415

    assert _int(float("nan"), 7) == 7
    assert _int(float("inf"), 7) == 7
    assert _int(2.9) == 2
