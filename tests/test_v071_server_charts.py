"""0.7.1: a WatchFor server's 24-hour (or 7-day) charts in its dialog.

Read only when the dialog opens (``watchfor/host/metrics``), never in the
poll; kept for a minute per server and range; counted against the history
budget. Servers are the organization's, like its monitors: "Administrators
only" refuses other users with the same note.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
import json
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor import server_charts
from custom_components.watchfor.api import (
    Host,
    HostMetrics,
    HostSeries,
    WatchForClient,
    WatchForConnectionError,
    WatchForError,
    WatchForNotFoundError,
)
from custom_components.watchfor.history import DATA_BUDGET, FETCHES_PER_MINUTE
from custom_components.watchfor.server_charts import (
    CHART_METRICS,
    DATA_SERVER_CHARTS,
    MAX_MOUNTS,
    MAX_POINTS,
    SERVER_CHARTS_CACHE_SIZE,
    chart_payload,
)
from custom_components.watchfor.visibility import ADMINS_ONLY_NOTE

T0 = 1766145600
HOST = Host.from_api(
    {"id": "host_1", "name": "server-1", "status": "online", "agent_version": "0.9.2"}
)


def series(metric: str, points: list[tuple[float, float]], **labels: str) -> HostSeries:
    return HostSeries(metric=metric, labels=labels, points=tuple(points))


def metrics(*rows: HostSeries, step: int = 300) -> HostMetrics:
    return HostMetrics(
        host_id="host_1",
        range="24h",
        step_seconds=step,
        start=datetime(2026, 12, 18, 12, tzinfo=UTC),
        end=datetime(2026, 12, 19, 12, tzinfo=UTC),
        series=rows,
    )


FULL = metrics(
    series("cpu.usage_pct", [(T0, 12.345), (T0 + 300, 97.0)]),
    # A core's row is never the machine's CPU.
    series("cpu.usage_pct", [(T0, 100.0)], core="0"),
    series("cpu.iowait_pct", [(T0, 1.5)]),
    series("load.1", [(T0, 0.42)]),
    series("mem.used_pct", [(T0, 41.0)]),
    series("swap.used_bytes", [(T0, 1048576.4)]),
    series("disk.used_pct", [(T0, 22.0)], mount="/boot"),
    series("disk.used_pct", [(T0, 70.0), (T0 + 300, 94.5)], mount="/"),
    series("disk.used_pct", [(T0, 99.0)], mount="/"),
    series("disk.used_pct", [(T0, 61.0)], mount="/srv/media", device="sdb1"),
    series("disk.used_pct", [(T0, 10.0)]),
    series("disk.used_pct", [], mount="/empty"),
    series("net.rx_bytes_per_s", [(T0, 1000.0), (T0 + 300, 50.0)], interface="eth0"),
    series("net.rx_bytes_per_s", [(T0, 500.4)], interface="wlan0"),
    series("net.tx_bytes_per_s", [(T0, 7.0)], interface="eth0"),
    series("net.tx_bytes_per_s", [(T0, 9.0)]),
)


@pytest.fixture
def fetch() -> Generator[AsyncMock]:
    """WatchFor's answer (patched on the client, as conftest does)."""
    mock = AsyncMock(return_value=FULL)
    with patch.object(WatchForClient, "get_host_metrics", mock):
        yield mock


def set_visible_to(hass: HomeAssistant, entry: MockConfigEntry, value: str) -> None:
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "monitors_visible_to": value}
    )


def test_the_charts_payload() -> None:
    """The machine's own rows, every mount (the fullest first), the network added up."""
    got = chart_payload(FULL, HOST, "24h", "https://watchfor.io/dashboard/x")
    assert got == {
        "host_id": "host_1",
        "range": "24h",
        "step_s": 300,
        "from": "2026-12-18T12:00:00+00:00",
        "to": "2026-12-19T12:00:00+00:00",
        "agent_version": "0.9.2",
        "url": "https://watchfor.io/dashboard/x",
        "series": {
            "cpu": [[T0, 12.35], [T0 + 300, 97.0]],
            "iowait": [[T0, 1.5]],
            "load": [[T0, 0.42]],
            "mem": [[T0, 41.0]],
            "swap": [[T0, 1048576.0]],
            # Per interface, added up by time (no row of the machine's own).
            "net_rx": [[T0, 1500.0], [T0 + 300, 50.0]],
            # The machine's own row wins over its interfaces'.
            "net_tx": [[T0, 9.0]],
            # The fullest now first; one row per mount; none without a mount.
            "disks": [
                {"mount": "/", "points": [[T0, 70.0], [T0 + 300, 94.5]]},
                {"mount": "/srv/media", "points": [[T0, 61.0]]},
                {"mount": "/boot", "points": [[T0, 22.0]]},
            ],
        },
    }


def mseries(
    metric: str, points: list[tuple[float, float, float]], **labels: str
) -> HostSeries:
    """A series from a WatchFor that sends each bucket's highest sample."""
    return HostSeries(
        metric=metric,
        labels=labels,
        points=tuple((t, a) for t, a, _ in points),
        max_points=tuple((t, h) for t, _, h in points),
    )


def test_the_highest_samples_ride_along() -> None:
    """[t, average, highest] from a newer WatchFor; added up across interfaces."""
    got = chart_payload(
        metrics(
            mseries("cpu.usage_pct", [(T0, 12.345, 97.123), (T0 + 300, 9.0, 11.0)]),
            mseries("disk.used_pct", [(T0, 70.0, 70.5)], mount="/"),
            mseries("net.rx_bytes_per_s", [(T0, 1000.0, 9000.0)], interface="eth0"),
            mseries("net.rx_bytes_per_s", [(T0, 500.0, 700.0)], interface="wlan0"),
            # A part without its highest: the sum's highest is unknown.
            mseries("net.tx_bytes_per_s", [(T0, 7.0, 8.0)], interface="eth0"),
            series("net.tx_bytes_per_s", [(T0, 9.0)], interface="wlan0"),
            # Highest samples matched by time, never by position.
            HostSeries(
                "mem.used_pct",
                {},
                ((T0, 41.0), (T0 + 300, 42.0)),
                ((T0 + 300, 50.0),),
            ),
        ),
        HOST,
        "24h",
        "u",
    )["series"]
    assert got["cpu"] == [[T0, 12.35, 97.12], [T0 + 300, 9.0, 11.0]]
    assert got["disks"] == [{"mount": "/", "points": [[T0, 70.0, 70.5]]}]
    assert got["net_rx"] == [[T0, 1500.0, 9700.0]]
    assert got["net_tx"] == [[T0, 16.0]]
    assert got["mem"] == [[T0, 41.0], [T0 + 300, 42.0, 50.0]]


def test_merged_buckets_keep_their_highest() -> None:
    """Averaged down to MAX_POINTS: the averages averaged, the highest kept."""
    rows = [(T0 + i * 60.0, 10.0, 90.0 if i == 4 else 11.0) for i in range(1000)]
    mem = chart_payload(metrics(mseries("mem.used_pct", rows)), HOST, "7d", "")[
        "series"
    ]["mem"]
    assert len(mem) <= MAX_POINTS
    assert mem[0] == [T0, 10.0, 11.0]
    assert mem[1] == [T0 + 180, 10.0, 90.0]


def test_an_older_agent_and_nothing_yet() -> None:
    """A metric the agent doesn't send is None (the card says so)."""
    old = Host.from_api({"id": "h", "agent_version": "v" * 80})
    got = chart_payload(
        HostMetrics("h", "7d", 0, None, None, ()), old, "7d", "https://x/h"
    )
    assert got["step_s"] is None
    assert got["from"] is None
    assert got["agent_version"] == "v" * 40
    assert got["series"] == {
        "cpu": None,
        "iowait": None,
        "load": None,
        "mem": None,
        "swap": None,
        "net_rx": None,
        "net_tx": None,
        "disks": [],
    }
    assert chart_payload(metrics(), Host.from_api({}), "7d", "u")["agent_version"] is (
        None
    )


def test_many_points_and_mounts_are_kept_small() -> None:
    """More buckets than a chart draws are averaged; at most 12 mounts."""
    rows = [(T0 + i * 60.0, float(i % 10)) for i in range(1000)]
    mounts = [series("disk.used_pct", [(T0, i)], mount=f"/m{i}") for i in range(20)]
    got = chart_payload(metrics(series("mem.used_pct", rows), *mounts), HOST, "7d", "")
    mem = got["series"]["mem"]
    assert len(mem) <= MAX_POINTS
    assert mem[0] == [T0, 1.0]
    assert mem[1][0] == T0 + 180
    disks = got["series"]["disks"]
    assert len(disks) == MAX_MOUNTS
    assert [d["mount"] for d in disks[:2]] == ["/m19", "/m18"]


async def test_read_on_open_cached_for_a_minute(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    fetch: AsyncMock,
) -> None:
    """One read per server and range a minute; the poll never reads them."""
    fetch.assert_not_called()
    client = await hass_ws_client(hass)
    clock = [1000.0]
    with patch.object(server_charts.time, "monotonic", lambda: clock[0]):
        await client.send_json_auto_id(
            {"type": "watchfor/host/metrics", "host_id": "host_1"}
        )
        answer = await client.receive_json()
        assert answer["success"], answer
        result = answer["result"]
        assert result["range"] == "24h"
        assert result["url"] == (
            "https://watchfor.io/dashboard/organization/hosts/host_1"
        )
        assert result["agent_version"] == "0.8.0"
        assert result["series"]["disks"][0]["mount"] == "/"
        fetch.assert_awaited_once()
        assert fetch.await_args is not None
        assert fetch.await_args.args == ("host_1", "24h", CHART_METRICS)
        # Machine-wide CPU only (www #604; an older server: see the client).
        assert fetch.await_args.kwargs == {"per_core": False}

        # The same server and range within a minute: from memory.
        clock[0] += 59
        await client.send_json_auto_id(
            {"type": "watchfor/host/metrics", "host_id": "host_1", "range": "24h"}
        )
        assert (await client.receive_json())["result"] == result
        assert fetch.await_count == 1
        # Another range is its own read.
        await client.send_json_auto_id(
            {"type": "watchfor/host/metrics", "host_id": "host_1", "range": "7d"}
        )
        assert (await client.receive_json())["result"]["range"] == "7d"
        assert fetch.await_count == 2
        # A minute later: read again.
        clock[0] += 2
        await client.send_json_auto_id(
            {"type": "watchfor/host/metrics", "host_id": "host_1"}
        )
        assert (await client.receive_json())["success"]
        assert fetch.await_count == 3
    # The poll (a coordinator refresh) reads none.
    await init_integration.runtime_data.coordinator.async_refresh()
    assert fetch.await_count == 3


async def test_the_cache_stays_small(
    hass: HomeAssistant, init_integration: MockConfigEntry, fetch: AsyncMock
) -> None:
    """At most 32 answers are kept (the oldest go)."""
    hosts = [
        Host.from_api({"id": f"h{i}"}) for i in range(SERVER_CHARTS_CACHE_SIZE + 3)
    ]
    for host in hosts:
        hass.data.pop(DATA_BUDGET, None)
        await server_charts.async_get_server_charts(hass, init_integration, host, "24h")
    cache = hass.data[DATA_SERVER_CHARTS]
    assert len(cache) == SERVER_CHARTS_CACHE_SIZE
    assert (init_integration.entry_id, "h0", "24h") not in cache


async def test_errors_and_the_budget(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    fetch: AsyncMock,
) -> None:
    """A failed read is an error code (never cached); a full budget waits."""
    client = await hass_ws_client(hass)
    for error, code in (
        (WatchForNotFoundError("gone", status=404, code="not_found"), "not_found"),
        (WatchForConnectionError("down"), "unavailable"),
        (WatchForError("odd", code="Not A Code!"), "unavailable"),
    ):
        fetch.side_effect = error
        await client.send_json_auto_id(
            {"type": "watchfor/host/metrics", "host_id": "host_1"}
        )
        answer = await client.receive_json()
        assert answer["success"]
        assert answer["result"] == {"host_id": "host_1", "range": "24h", "error": code}
    assert fetch.await_count == 3

    fetch.side_effect = None
    hass.data[DATA_BUDGET] = [server_charts.time.monotonic()] * FETCHES_PER_MINUTE
    await client.send_json_auto_id(
        {"type": "watchfor/host/metrics", "host_id": "host_2", "range": "7d"}
    )
    result = (await client.receive_json())["result"]
    assert result["error"] == "rate_limited"
    assert 0 < result["retry_after"] <= 60
    assert fetch.await_count == 3


async def test_only_a_listed_server_and_a_known_range(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    fetch: AsyncMock,
) -> None:
    """An id from elsewhere is unknown; 1h/30d aren't offered."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "watchfor/host/metrics", "host_id": "someone-elses"}
    )
    answer = await client.receive_json()
    assert answer["error"]["code"] == "not_found"
    for bad in ("30d", "1h", 7):
        await client.send_json_auto_id(
            {"type": "watchfor/host/metrics", "host_id": "host_1", "range": bad}
        )
        assert (await client.receive_json())["error"]["code"] == "invalid_format"
    await client.send_json_auto_id(
        {"type": "watchfor/host/metrics", "host_id": "host_1", "entry_id": "other"}
    )
    assert (await client.receive_json())["error"]["code"] == "not_found"
    # Before the first poll there is nothing to know a server by.
    coordinator = init_integration.runtime_data.coordinator
    with patch.object(coordinator, "data", None):
        await client.send_json_auto_id(
            {"type": "watchfor/host/metrics", "host_id": "host_1"}
        )
        assert (await client.receive_json())["error"]["code"] == "not_found"
    fetch.assert_not_called()


@pytest.mark.parametrize("visible_to", ["everyone", "admins"])
@pytest.mark.parametrize("who", ["admin", "user"])
async def test_who_sees_servers(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_access_token: str,
    hass_read_only_access_token: str,
    fetch: AsyncMock,
    who: str,
    visible_to: str,
) -> None:
    """Everyone, or administrators only with the same note as monitors."""
    set_visible_to(hass, init_integration, visible_to)
    token = hass_access_token if who == "admin" else hass_read_only_access_token
    client = await hass_ws_client(hass, token)
    await client.send_json_auto_id(
        {"type": "watchfor/host/metrics", "host_id": "host_1"}
    )
    answer = await client.receive_json()
    if visible_to == "admins" and who != "admin":
        assert answer["error"] == {"code": "unauthorized", "message": ADMINS_ONLY_NOTE}
        fetch.assert_not_called()
    else:
        assert answer["success"], answer
        assert answer["result"]["host_id"] == "host_1"


async def test_not_loaded(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    fetch: AsyncMock,
) -> None:
    """No loaded organization: unknown, as the monitor commands say."""
    set_visible_to(hass, init_integration, "admins")
    await hass.config_entries.async_unload(init_integration.entry_id)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id(
        {"type": "watchfor/host/metrics", "host_id": "host_1"}
    )
    assert (await client.receive_json())["error"]["code"] == "not_found"


def test_the_payload_is_json() -> None:
    """Plain numbers and text only (it goes to the browser as is)."""
    payload: dict[str, Any] = chart_payload(FULL, HOST, "24h", "u")
    assert json.loads(json.dumps(payload)) == payload
