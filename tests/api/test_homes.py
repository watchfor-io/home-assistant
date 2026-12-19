"""Homes (0.6.0): REST calls, the parsed objects and the home ping's answers."""

from __future__ import annotations

from collections.abc import AsyncIterator
import json
from pathlib import Path
import re
from typing import Any
from unittest.mock import AsyncMock, patch

from aiohttp import ClientConnectionError
import pytest

from custom_components.watchfor.api import (
    Home,
    HomeAlerting,
    HomeAlertRoute,
    HomeTestResult,
    WatchForClient,
    WatchForConnectionError,
    WatchForError,
    WatchForRateLimitError,
    WatchForServerError,
    send_home_ping,
)

from .fake_http import CallbackResult, FakeSession

BASE = "https://watchfor.example/api/v1"
PING = "https://ingest.example/p/home-token"
SERVER = "https://example"
WIRE = Path(__file__).parents[1] / "fixtures" / "contract" / "home-report-v3" / "wire"


@pytest.fixture(autouse=True)
def no_sleep() -> AsyncIterator[AsyncMock]:
    with patch(
        "custom_components.watchfor.api.client.asyncio.sleep", new=AsyncMock()
    ) as sleep:
        yield sleep


def make_client(session: Any) -> WatchForClient:
    return WatchForClient(session, "wf_live_test", server="https://watchfor.example")


def rest(name: str) -> list[Any]:
    data: list[Any] = json.loads((WIRE / "rest.json").read_text())[name]
    return data


async def test_create_home_from_the_contract() -> None:
    """The contract's request goes as is; its answers parse (claim ignored)."""
    fake = FakeSession()
    request = rest("create_home_request")[1]
    seen: list[dict[str, Any]] = []

    def answer(url: str, **kwargs: Any) -> CallbackResult:
        seen.append(kwargs)
        return CallbackResult(status=200, payload=rest("create_home_response")[1])

    fake.post(f"{BASE}/homes", callback=answer)
    home = await make_client(fake).create_home(request, idempotency_key="k1")
    assert seen[0]["json"] == request
    assert seen[0]["headers"]["Idempotency-Key"] == "k1"
    # One mode (contract MANIFEST c1574ae5): a claim is accepted and ignored,
    # so the answer is a fresh home waiting for its first report.
    assert home.state == "waiting_first_report"
    assert home.ping_url.startswith("https://")
    # One mode (0.7): a claim_result is no longer read; the answer says how
    # many old per-watch monitors the server removed ("7 old monitors removed").
    assert home.legacy_removed == 7
    assert home.legacy_paused == 0
    for raw in rest("create_home_response"):
        assert Home.from_api(raw).id


async def test_a_post_with_idempotency_key_is_retried() -> None:
    """A 503 on POST /homes: retried (the key makes it safe)."""
    fake = FakeSession()
    fake.post(f"{BASE}/homes", status=503)
    fake.post(f"{BASE}/homes", payload=rest("create_home_response")[0])
    home = await make_client(fake).create_home({}, idempotency_key="k2")
    assert home.id
    fake.post(f"{BASE}/homes", exception=ClientConnectionError())
    fake.post(f"{BASE}/homes", payload=rest("create_home_response")[0])
    assert (await make_client(fake).create_home({}, idempotency_key="k3")).id


async def test_the_other_home_calls() -> None:
    """GET, DELETE, PUT /checks, test alert, alert route."""
    fake = FakeSession()
    home_id = "3c2b1a09-8f7e-4d6c-b5a4-938271605f4e"
    fake.get(f"{BASE}/homes/{home_id}", payload=rest("home")[0])
    fake.delete(f"{BASE}/homes/{home_id}", status=204)
    fake.put(f"{BASE}/homes/{home_id}/checks", payload={"checks": []})
    fake.post(
        f"{BASE}/homes/{home_id}/test-alert",
        payload={
            "results": [
                {
                    "channel_type": "email",
                    "channel_name": "Email",
                    "ok": True,
                    "error": None,
                    "fault": None,
                },
                "junk",
            ]
        },
    )
    fake.get(
        f"{BASE}/homes/{home_id}/alert-route",
        payload={
            "recipients": [{"kind": "email", "label": "o***@gmail.com"}, 7],
            "nobody_told": False,
        },
    )
    fake.post(
        f"{BASE}/homes/{home_id}/alert-route",
        payload={"kind": "email", "status": "ready", "to": "o***@gmail.com"},
    )
    fake.post(f"{BASE}/homes/{home_id}/alert-route", body="[]")
    fake.post(f"{BASE}/homes/{home_id}/pause", payload={"id": home_id})
    fake.post(
        f"{BASE}/homes/{home_id}/resume",
        payload={"id": home_id, "state": "waiting_first_report"},
    )
    client = make_client(fake)
    assert (await client.get_home(home_id)).monitor_id
    await client.delete_home(home_id)
    await client.put_home_checks(home_id, [{"key": "leak"}])
    assert fake.calls[2][2]["json"] == {"checks": [{"key": "leak"}]}
    results = await client.home_test_alert(home_id)
    assert results == (HomeTestResult("email", "Email", True, None),)
    assert fake.calls[3][2]["json"] == {"row": "safety"}
    route = await client.get_home_alert_route(home_id)
    assert route.recipients[0].label == "o***@gmail.com"
    assert not route.nobody_told
    assert (await client.start_home_alert_route(home_id, "email"))["to"]
    assert await client.start_home_alert_route(home_id, "email") == {}
    await client.pause_home(home_id)
    assert fake.calls[-1][2]["json"] == {"reason": "integration_removed"}
    fake.patch(f"{BASE}/homes/{home_id}", payload={"id": home_id})
    await client.rename_home(home_id, "Home")
    assert fake.calls[-1][2]["json"] == {"name": "Home"}
    resumed = await client.resume_home(home_id)
    assert resumed.state == "waiting_first_report"
    assert fake.calls[-1][2]["json"] == {}


def test_tolerant_parsing() -> None:
    """Missing fields become defaults; junk is skipped."""
    home = Home.from_api({"claim_result": {"status": "deferred", "linked": "x"}})
    assert home.state == "waiting_first_report"
    assert (home.legacy_removed, home.legacy_paused) == (0, 0)
    assert HomeAlertRoute.from_api(None) == HomeAlertRoute((), False)
    assert HomeTestResult.many({"results": "x"}) == ()


async def test_home_ping_answers_from_the_contract() -> None:
    """Status and headers as wire/ingest-responses.json lists them."""
    for case in json.loads((WIRE / "ingest-responses.json").read_text()):
        fake = FakeSession()
        fake.post(PING, status=case["status"], headers=case["headers"])
        body = None if case["request"]["kind"] == "alive" else '{"summary":"x"}'
        if case["status"] == 429:
            with pytest.raises(WatchForRateLimitError) as info:
                await send_home_ping(fake, PING, body, server=SERVER)
            assert info.value.retry_after == float(case["headers"]["Retry-After"])
            continue
        if case["status"] >= 400:
            with pytest.raises(WatchForError) as error:
                await send_home_ping(fake, PING, body, server=SERVER)
            assert error.value.status == case["status"]
            continue
        answer = await send_home_ping(fake, PING, body, server=SERVER, priority=True)
        headers = case["headers"]
        assert answer.status == case["status"]
        assert answer.alive_seconds == int(headers["X-WatchFor-Alive-Seconds"])
        assert answer.home_state == headers["X-WatchFor-Home-State"]
        assert answer.coalesced is (case["status"] == 202)
        sent = fake.calls[-1][2]["headers"]
        assert ("X-WatchFor-Priority" in sent) is (body is not None)


async def test_home_ping_odd_headers_and_errors() -> None:
    """Out-of-range or garbled headers are ignored; the URL never leaks."""
    fake = FakeSession()
    fake.post(
        PING,
        status=200,
        headers={
            "X-WatchFor-Alive-Seconds": "5",
            "Retry-After": "soon",
        },
    )
    answer = await send_home_ping(fake, PING, server=SERVER)
    assert answer.alive_seconds is None
    assert answer.retry_after is None
    assert answer.home_state is None
    fake.post(
        PING,
        status=200,
        headers={"Retry-After": "-3", "X-WatchFor-Alive-Seconds": "abc"},
    )
    assert (await send_home_ping(fake, PING, server=SERVER)).retry_after is None
    fake.post(PING, exception=ClientConnectionError(f"cannot connect to {PING}"))
    with pytest.raises(WatchForConnectionError) as info:
        await send_home_ping(fake, PING, server=SERVER)
    assert "home-token" not in str(info.value)


async def test_create_home_says_whether_it_made_the_home() -> None:
    """201: made by this POST; 200: this install's home existed."""
    for status, made in ((201, True), (200, False)):
        fake = FakeSession()
        fake.post(f"{BASE}/homes", status=status, payload=rest("home")[0])
        home = await make_client(fake).create_home({}, idempotency_key="k")
        assert home.created is made


def test_home_features_are_read() -> None:
    """0.6.7: the server's features (strings only); none from an older one."""
    from custom_components.watchfor.api.models import Home  # noqa: PLC0415

    assert Home.from_api({"features": ["alert_route", 3, None]}).features == (
        "alert_route",
    )
    assert Home.from_api({"features": "alert_route"}).features is None
    assert Home.from_api({}).features is None


def test_old_monitor_counts_parse_tolerantly() -> None:
    """0.7: legacy_removed / legacy_paused: whole positive numbers only."""
    home = Home.from_api({"legacy_removed": 3, "legacy_paused": 2})
    assert (home.legacy_removed, home.legacy_paused) == (3, 2)
    for junk in (None, -4, True, False, "5", [1], {"n": 1}, float("nan")):
        odd = Home.from_api({"legacy_removed": junk, "legacy_paused": junk})
        assert (odd.legacy_removed, odd.legacy_paused) == (0, 0), junk
    assert Home.from_api({}).legacy_removed == 0
    # A float is a count WatchFor sent oddly: its whole part.
    assert Home.from_api({"legacy_paused": 2.0}).legacy_paused == 2


async def test_create_home_reads_the_old_monitor_counts() -> None:
    """POST /homes answers how many old per-watch monitors it removed or paused."""
    fake = FakeSession()
    fake.post(
        f"{BASE}/homes",
        status=201,
        payload={**rest("create_home_response")[0], "legacy_removed": 4},
    )
    fake.post(
        f"{BASE}/homes",
        payload={
            **rest("create_home_response")[2],
            "legacy_removed": 0,
            "legacy_paused": 5,
        },
    )
    client = make_client(fake)
    made = await client.create_home({}, idempotency_key="a")
    assert (made.created, made.legacy_removed, made.legacy_paused) == (True, 4, 0)
    waiting = await client.create_home({}, idempotency_key="b")
    assert (waiting.state, waiting.legacy_removed, waiting.legacy_paused) == (
        "waiting_for_slot",
        0,
        5,
    )


async def test_list_homes_from_the_contract() -> None:
    """0.7: the organization's homes, each with its monitor and its problems."""
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/homes\?.*"), payload=rest("home_list")[0])
    homes = await make_client(fake).list_homes()
    assert [h.monitor_id for h in homes] == ["0b9e7c4a-1f2d-4e3c-9b8a-7d6c5e4f3a21"]
    assert (homes[0].status, homes[0].problems_count) == ("up", 0)
    assert not homes[0].has_problems


async def test_the_app_qr_code() -> None:
    """Read with the key (it needs it), a PNG only, at most 64 KB."""
    fake = FakeSession()
    home_id = "3c2b1a09-8f7e-4d6c-b5a4-938271605f4e"
    url = f"{BASE}/homes/{home_id}/alert-route/app-qr.png"
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 500
    fake.get(url, raw=png)
    fake.get(url, status=404, body="{}")
    fake.get(url, raw=b"<html>login</html>")
    fake.get(url, raw=b"\x89PNG\r\n\x1a\n" + b"x" * (64 * 1024))
    fake.get(url, exception=ClientConnectionError())
    client = make_client(fake)
    assert await client.get_home_app_qr(home_id) == png
    assert fake.calls[0][2]["headers"]["Authorization"] == "Bearer wf_live_test"
    assert fake.calls[0][2]["allow_redirects"] is False
    with pytest.raises(WatchForError, match="HTTP 404"):
        await client.get_home_app_qr(home_id)
    with pytest.raises(WatchForError, match="not a PNG"):
        await client.get_home_app_qr(home_id)
    with pytest.raises(WatchForError, match="larger"):
        await client.get_home_app_qr(home_id)
    with pytest.raises(WatchForConnectionError):
        await client.get_home_app_qr(home_id)
    # A sign-in names the organization, as every request does.
    fake.get(url, raw=png)
    token = AsyncMock(return_value="access-123")
    oauth = WatchForClient(
        fake, token, server="https://watchfor.example", organization_id="org-9"
    )
    assert await oauth.get_home_app_qr(home_id) == png
    assert fake.calls[-1][2]["headers"]["X-WatchFor-Organization"] == "org-9"


async def test_home_alerting_from_the_contract() -> None:
    """0.7.1: GET /alerting, the urgency per row and per check (effective).

    A check's own override wins over its row (batteries_low: the row's
    digest, the check's warning). Anything not a known urgency is left out.
    """
    fake = FakeSession()
    home_id = "3c2b1a09-8f7e-4d6c-b5a4-938271605f4e"
    fake.get(f"{BASE}/homes/{home_id}/alerting", payload=rest("home_alerting")[0])
    alerting = await make_client(fake).get_home_alerting(home_id)
    assert alerting.rows == {
        "unreachable": "critical",
        "safety": "critical",
        "devices_offline": "warning",
        "batteries_low": "digest",
        "batteries_critical": "warning",
        "system": "warning",
        "watches": "warning",
    }
    assert alerting.checks == {"leak": "critical", "batteries_low": "warning"}
    assert fake.calls[0][0] == "GET"

    odd = {
        "rows": [
            {"row_key": "system", "urgency": "urgent"},
            {"urgency": "critical"},
            "junk",
            {"row_key": "watches", "urgency": "digest"},
        ],
        "checks": [
            {"key": "leak", "effective": None},
            {"key": "", "effective": {"urgency": "critical"}},
            7,
            {"key": "backups", "effective": {"urgency": "critical"}},
        ],
    }
    assert HomeAlerting.from_api(odd) == HomeAlerting(
        rows={"watches": "digest"}, checks={"backups": "critical"}
    )
    assert HomeAlerting.from_api({"rows": {}, "checks": "x"}) == HomeAlerting()
    assert HomeAlerting.from_api(None) == HomeAlerting()


async def test_home_alerting_in_one_attempt(no_sleep: AsyncMock) -> None:
    """0.7.1 review: ``retry=False`` asks once (a 503 or no connection: at once).

    The coordinator reads it beside the poll and again minutes later: never
    through the retries (with Retry-After up to 30 s each). Other calls, and
    this one by default, retry as before.
    """
    fake = FakeSession()
    home_id = "3c2b1a09-8f7e-4d6c-b5a4-938271605f4e"
    url = f"{BASE}/homes/{home_id}/alerting"
    fake.get(url, status=503, headers={"Retry-After": "30"})
    client = make_client(fake)
    with pytest.raises(WatchForServerError):
        await client.get_home_alerting(home_id, retry=False)
    no_sleep.assert_not_awaited()
    fake.get(url, exception=ClientConnectionError("down"))
    with pytest.raises(WatchForConnectionError):
        await client.get_home_alerting(home_id, retry=False)
    no_sleep.assert_not_awaited()
    # By default: retried.
    fake.get(url, status=503)
    fake.get(url, payload={})
    assert await client.get_home_alerting(home_id) == HomeAlerting()
    assert no_sleep.await_count == 1
