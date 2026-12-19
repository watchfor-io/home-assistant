"""0.7.1: a WatchFor server's series (``GET /hosts/{id}/metrics``).

The request names the server (escaped), the range and the metrics; the
answer is read with the same cap, JSON reader and error types as every other
call, and its series are kept to what a chart can use.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
import re
from typing import Any
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import pytest

from custom_components.watchfor.api import (
    HostMetrics,
    HostSeries,
    WatchForClient,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForValidationError,
)
from custom_components.watchfor.api.client import MAX_HOST_METRICS_BYTES, READ_CHUNK
from custom_components.watchfor.api.models import (
    HOST_LABEL_TEXT_MAX,
    HOST_LABELS_MAX,
    HOST_POINTS_MAX,
    HOST_SERIES_MAX,
)

from .fake_http import FakeSession

SERVER = "https://watchfor.example"
BASE = f"{SERVER}/api/v1"
HOST = "0b9d4c55-2f6c-4f43-9d0f-2d9d3c1d7a10"
METRICS = ("cpu.usage_pct", "mem.used_pct", "disk.used_pct")


@pytest.fixture(autouse=True)
def no_sleep() -> AsyncIterator[AsyncMock]:
    with patch(
        "custom_components.watchfor.api.client.asyncio.sleep", new=AsyncMock()
    ) as sleep:
        yield sleep


def client(fake: FakeSession) -> WatchForClient:
    return WatchForClient(fake, "wf_live_test", server=SERVER)  # type: ignore[arg-type]


def answer(**overrides: Any) -> dict[str, Any]:
    """WatchFor's answer for 24 hours (shape of origin/main's route)."""
    return {
        "object": "host_metrics",
        "host_id": HOST,
        "range": "24h",
        "step_seconds": 300,
        "from": "2026-12-18T12:00:00.000Z",
        "to": "2026-12-19T12:00:00.000Z",
        "series": [
            {
                "metric": "cpu.usage_pct",
                "labels": {},
                "points": [[1766145900, 12.5], [1766145600, 9.0]],
            },
            {
                "metric": "disk.used_pct",
                "labels": {"mount": "/", "device": "sda1", "fs": "ext4"},
                "points": [[1766145600, 71.25]],
            },
        ],
        **overrides,
    }


async def test_the_request_and_the_answer() -> None:
    """The server's path (escaped), the range, the names; the series sorted."""
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), payload=answer())
    got = await client(fake).get_host_metrics(HOST, "24h", [*METRICS, METRICS[0]])
    method, url, _ = fake.calls[0]
    parts = urlsplit(url)
    assert method == "GET"
    assert parts.path == f"/api/v1/hosts/{HOST}/metrics"
    # Each name once, in order.
    assert parse_qs(parts.query) == {
        "metrics": ["cpu.usage_pct,mem.used_pct,disk.used_pct"],
        "range": ["24h"],
    }
    assert got == HostMetrics(
        host_id=HOST,
        range="24h",
        step_seconds=300,
        start=datetime(2026, 12, 18, 12, tzinfo=UTC),
        end=datetime(2026, 12, 19, 12, tzinfo=UTC),
        series=(
            HostSeries(
                metric="cpu.usage_pct",
                labels={},
                points=((1766145600.0, 9.0), (1766145900.0, 12.5)),
            ),
            HostSeries(
                metric="disk.used_pct",
                labels={"mount": "/", "device": "sda1", "fs": "ext4"},
                points=((1766145600.0, 71.25),),
            ),
        ),
    )


async def test_an_id_is_escaped_never_a_path() -> None:
    """An id with a slash stays one path segment."""
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), payload=answer())
    await client(fake).get_host_metrics("../me", "7d", ["load.1"])
    assert urlsplit(fake.calls[0][1]).path == "/api/v1/hosts/..%2Fme/metrics"
    assert WatchForClient.host_path("a/b") == "/hosts/a%2Fb"
    assert WatchForClient.host_path("h", "metrics") == "/hosts/h/metrics"


@pytest.mark.parametrize(
    ("range_key", "metrics"),
    [
        ("2d", METRICS),
        ("24h", []),
        ("24h", [f"m.n{i}" for i in range(29)]),
        ("24h", ["cpu.usage_pct", "Bad Name"]),
        ("24h", ["cpu.usage_pct,mem.used_pct"]),
    ],
)
async def test_a_bad_request_is_never_sent(range_key: str, metrics: list[str]) -> None:
    """An unknown range, no names, too many or one that isn't a name."""
    fake = FakeSession()
    with pytest.raises(WatchForValidationError):
        await client(fake).get_host_metrics(HOST, range_key, metrics)
    assert fake.calls == []


async def test_28_names_are_fine() -> None:
    """WatchFor's own limit."""
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), payload=answer())
    await client(fake).get_host_metrics(HOST, "1h", [f"m.n{i}" for i in range(28)])
    assert len(fake.calls) == 1


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (
            404,
            {"error": {"code": "not_found", "message": "Host not found"}},
            WatchForNotFoundError,
        ),
        (403, {"error": {"code": "forbidden"}}, WatchForForbiddenError),
        (
            400,
            {"error": {"code": "invalid_request", "message": "range"}},
            WatchForValidationError,
        ),
    ],
)
async def test_errors_are_the_clients_own(
    status: int, body: dict[str, Any], error: type[WatchForError]
) -> None:
    """The same error types as every other call, with WatchFor's code."""
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), status=status, payload=body)
    with pytest.raises(error) as caught:
        await client(fake).get_host_metrics(HOST, "24h", METRICS)
    assert caught.value.code == body["error"]["code"]


async def test_not_json_or_unreachable() -> None:
    """An HTML page is an error, never a crash; a dead server is retried."""
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), body="<html>oops</html>")
    with pytest.raises(WatchForError, match="not valid JSON"):
        await client(fake).get_host_metrics(HOST, "24h", METRICS)
    fake.get(
        re.compile(rf"{re.escape(BASE)}/hosts/.*"),
        exception=TimeoutError(),
        repeat=True,
    )
    with pytest.raises(WatchForConnectionError):
        await client(fake).get_host_metrics(HOST, "24h", METRICS)


async def test_an_answer_over_the_cap_is_never_read_whole() -> None:
    """Over 4 MB (as decompressed): an error, reading stops at the cap."""
    fake = FakeSession()
    huge = b"[" + b"0," * (MAX_HOST_METRICS_BYTES // 2) + b"0]"
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), raw=huge)
    with pytest.raises(WatchForError, match="larger than 4 MB"):
        await client(fake).get_host_metrics(HOST, "24h", METRICS)
    read = fake.responses[-1].content.read_bytes
    assert MAX_HOST_METRICS_BYTES < read <= MAX_HOST_METRICS_BYTES + READ_CHUNK


async def test_series_are_kept_to_what_a_chart_can_use() -> None:
    """Caps on series, points and labels; rows that aren't one are left out."""
    many = [
        {"metric": "cpu.usage_pct", "labels": {"core": str(i)}, "points": [[1, i]]}
        for i in range(HOST_SERIES_MAX + 5)
    ]
    junk: list[Any] = [
        "nope",
        {"metric": "Not A Name", "points": [[1, 1]]},
        {"metric": 7, "points": [[1, 1]]},
        {
            "metric": "mem.used_pct",
            "labels": ["x"],
            "points": [
                [1, 2, 3],
                "x",
                [True, 1],
                [2, None],
                [0, 5],
                [-1, 5],
                [3, 40.5],
            ],
        },
        {"metric": "load.1", "points": "nope"},
    ]
    fake = FakeSession()
    fake.get(
        re.compile(rf"{re.escape(BASE)}/hosts/.*"),
        payload=answer(series=[*junk, *many], step_seconds="x", **{"from": None}),
    )
    got = await client(fake).get_host_metrics(HOST, "24h", METRICS)
    assert got.step_seconds == 0
    assert got.start is None
    assert len(got.series) == HOST_SERIES_MAX
    mem = got.series[0]
    assert mem == HostSeries(metric="mem.used_pct", labels={}, points=((3.0, 40.5),))
    assert got.series[1] == HostSeries(metric="load.1", labels={}, points=())

    long = "x" * (HOST_LABEL_TEXT_MAX + 50)
    row = HostSeries.from_api(
        {
            "metric": "disk.used_pct",
            "labels": {
                **{f"k{i}": "v" for i in range(HOST_LABELS_MAX + 3)},
                long: long,
                "n": 5,
            },
            "points": [[t, float("nan") if t == 2 else t] for t in range(1, 3000)],
        }
    )
    assert row is not None
    assert len(row.labels) == HOST_LABELS_MAX
    assert len(row.points) == HOST_POINTS_MAX
    # NaN never comes through (the JSON reader refuses it; a direct caller too).
    assert all(v == v for _, v in row.points)
    cut = HostSeries.from_api({"metric": "disk.used_pct", "labels": {long: long}})
    assert cut is not None
    assert cut.labels == {long[:HOST_LABEL_TEXT_MAX]: long[:HOST_LABEL_TEXT_MAX]}
    assert HostMetrics.from_api(None).series == ()


# ------------------------------------------- www #604: highest samples, per_core

OLD_SERVER_400 = {
    "error": {
        "code": "invalid_request",
        "message": "Unknown query parameter: per_core. "
        "GET /hosts/{id}/metrics accepts metrics, range.",
    }
}


def query(fake: FakeSession, n: int) -> dict[str, list[str]]:
    return parse_qs(urlsplit(fake.calls[n][1]).query)


async def test_both_shapes_of_a_series() -> None:
    """A newer WatchFor sends each bucket's highest sample; an older doesn't."""
    newer = answer(
        series=[
            {
                "metric": "cpu.usage_pct",
                "labels": {},
                "points": [[1766145900, 12.5], [1766145600, 9.0]],
                "max_points": [[1766145900, 97.0], [1766145600, 14.0], ["x", 1]],
            },
            {"metric": "load.1", "points": [[1, 1.0]], "max_points": "nope"},
        ]
    )
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), payload=newer)
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), payload=answer())
    got = await client(fake).get_host_metrics(HOST, "24h", METRICS)
    assert got.series[0].max_points == ((1766145600.0, 14.0), (1766145900.0, 97.0))
    assert got.series[1].max_points is None
    old = await client(fake).get_host_metrics(HOST, "24h", METRICS)
    assert all(s.max_points is None for s in old.series)
    capped = HostSeries.from_api(
        {
            "metric": "cpu.usage_pct",
            "points": [],
            "max_points": [[t, 1] for t in range(1, 3000)],
        }
    )
    assert capped is not None
    assert capped.max_points is not None
    assert len(capped.max_points) == HOST_POINTS_MAX


async def test_per_core_false_is_sent_only_when_asked() -> None:
    """Machine-wide CPU only: ``per_core=false``; by default every series."""
    fake = FakeSession()
    fake.get(re.compile(rf"{re.escape(BASE)}/hosts/.*"), payload=answer(), repeat=True)
    api = client(fake)
    await api.get_host_metrics(HOST, "24h", METRICS, per_core=False)
    assert query(fake, 0)["per_core"] == ["false"]
    await api.get_host_metrics(HOST, "24h", METRICS)
    assert "per_core" not in query(fake, 1)
    assert api.host_metrics_per_core_param is True


async def test_an_older_server_is_asked_again_once_and_remembered() -> None:
    """A 400 naming per_core: once more without it, and never again."""
    fake = FakeSession()
    pattern = re.compile(rf"{re.escape(BASE)}/hosts/.*")
    fake.get(pattern, status=400, payload=OLD_SERVER_400)
    fake.get(pattern, payload=answer())
    api = client(fake)
    got = await api.get_host_metrics(HOST, "24h", METRICS, per_core=False)
    assert got.series
    assert [("per_core" in query(fake, n)) for n in range(2)] == [True, False]
    assert api.host_metrics_per_core_param is False
    # The next read goes without it at once (one request).
    fake.get(pattern, payload=answer())
    await api.get_host_metrics(HOST, "7d", METRICS, per_core=False)
    assert len(fake.calls) == 3
    assert "per_core" not in query(fake, 2)
    # Another connection (another server) still asks.
    assert client(fake).host_metrics_per_core_param is True


async def test_never_a_loop() -> None:
    """The retry refused too: that error, after two requests."""
    fake = FakeSession()
    pattern = re.compile(rf"{re.escape(BASE)}/hosts/.*")
    fake.get(pattern, status=400, payload=OLD_SERVER_400)
    fake.get(pattern, status=400, payload=OLD_SERVER_400)
    api = client(fake)
    with pytest.raises(WatchForValidationError):
        await api.get_host_metrics(HOST, "24h", METRICS, per_core=False)
    assert len(fake.calls) == 2


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (400, "metrics is required"),
        (422, "Unknown query parameter: per_core"),
    ],
)
async def test_other_refusals_stay_errors(status: int, message: str) -> None:
    """Only a 400 that names per_core is the older server's."""
    fake = FakeSession()
    fake.get(
        re.compile(rf"{re.escape(BASE)}/hosts/.*"),
        status=status,
        payload={"error": {"code": "invalid_request", "message": message}},
    )
    api = client(fake)
    with pytest.raises(WatchForValidationError):
        await api.get_host_metrics(HOST, "24h", METRICS, per_core=False)
    assert len(fake.calls) == 1
    assert api.host_metrics_per_core_param is True
