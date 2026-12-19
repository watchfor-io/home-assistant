"""On-demand charts of a WatchFor server (a host agent) for the card (0.7.1).

Read only when someone opens a server's dialog, never polled: one
``GET /hosts/{id}/metrics`` for the range on screen (24 h or 7 d), kept in
memory for a minute per server and range and counted against the history
budget. Only the machine-wide CPU rows are asked for (``per_core=false``;
an older WatchFor sends every core's, and they are left out here). Only the
charts' numbers leave the integration: CPU (and its I/O wait), load, memory
and swap, each mount's disk, and the network summed over the interfaces,
each bucket's average and, from a WatchFor that sends it, its highest
sample. Nothing is stored.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable
import re
import time
from typing import Any, Final

from homeassistant.core import HomeAssistant

from .api import Host, HostMetrics, HostSeries, WatchForError
from .const import DOMAIN
from .coordinator import WatchForConfigEntry
from .history import DATA_BUDGET, FETCHES_PER_MINUTE

# What the card offers (WatchFor has 1h, 6h and 30d too).
RANGES: Final = ("24h", "7d")
# The agent's metric names the charts use, and nothing else.
CHART_METRICS: Final = (
    "cpu.usage_pct",
    "cpu.iowait_pct",
    "load.1",
    "mem.used_pct",
    "swap.used_bytes",
    "disk.used_pct",
    "net.rx_bytes_per_s",
    "net.tx_bytes_per_s",
)
DATA_SERVER_CHARTS: Final = f"{DOMAIN}_server_charts"
SERVER_CHARTS_TTL: Final = 60.0
SERVER_CHARTS_CACHE_SIZE: Final = 32
# A 24-hour range is 288 buckets and 7 days 336; more are averaged down.
MAX_POINTS: Final = 400
# Mounts charted (the fullest first), and the longest mount path shown.
MAX_MOUNTS: Final = 12
MOUNT_TEXT_MAX: Final = 120
AGENT_VERSION_MAX: Final = 40
ERROR_CODE_RE: Final = re.compile(r"[a-z][a-z0-9_]{0,39}")


# A bucket: its time, average and highest sample (None: WatchFor didn't say).
type Bucket = tuple[float, float, float | None]


def _buckets(row: HostSeries) -> list[Bucket]:
    """Each bucket of ``row`` with its highest sample, matched by time."""
    highest = dict(row.max_points) if row.max_points is not None else None
    return [
        (at, avg, highest.get(at) if highest is not None else None)
        for at, avg in row.points
    ]


def _points(rows: Iterable[Bucket], digits: int) -> list[list[float]]:
    """``[[unix seconds, average(, highest)], …]``, at most MAX_POINTS.

    The highest sample rides along when WatchFor sends it (www #604): the
    peaks come from it. More buckets than a chart draws are merged: their
    averages averaged, the highest kept.
    """
    buckets = list(rows)
    if len(buckets) > MAX_POINTS:
        size = -(-len(buckets) // MAX_POINTS)
        merged: list[Bucket] = []
        for start in range(0, len(buckets), size):
            chunk = buckets[start : start + size]
            highs = [high for _, _, high in chunk if high is not None]
            merged.append(
                (
                    chunk[0][0],
                    sum(avg for _, avg, _ in chunk) / len(chunk),
                    max(highs) if highs else None,
                )
            )
        buckets = merged
    return [
        [int(at), round(avg, digits)]
        + ([round(high, digits)] if high is not None else [])
        for at, avg, high in buckets
    ]


def _own(
    series: list[HostSeries], metric: str, digits: int = 2
) -> list[list[float]] | None:
    """The machine's own row of ``metric`` (no labels: not one core's)."""
    row = next((s for s in series if s.metric == metric and not s.labels), None)
    return _points(_buckets(row), digits) if row is not None else None


def _summed(series: list[HostSeries], metric: str) -> list[list[float]] | None:
    """The machine's row of ``metric``, else its interfaces' rows added up.

    Added up, the highest samples are the parts' highest added (at most what
    the interfaces did together; never less than the average).
    """
    rows = [s for s in series if s.metric == metric]
    if not rows:
        return None
    if (own := next((s for s in rows if not s.labels), None)) is not None:
        return _points(_buckets(own), 0)
    averages: dict[float, float] = {}
    highest: dict[float, float | None] = {}
    for row in rows:
        for at, avg, high in _buckets(row):
            averages[at] = averages.get(at, 0.0) + avg
            before = highest.get(at, 0.0)
            highest[at] = None if before is None or high is None else before + high
    return _points(((at, averages[at], highest[at]) for at in sorted(averages)), 0)


def _disks(series: list[HostSeries]) -> list[dict[str, Any]]:
    """Each mount's ``disk.used_pct``, the fullest now first."""
    mounts: dict[str, list[list[float]]] = {}
    for row in series:
        mount = row.labels.get("mount", "")[:MOUNT_TEXT_MAX]
        if row.metric != "disk.used_pct" or not mount or not row.points:
            continue
        mounts.setdefault(mount, _points(_buckets(row), 2))
    fullest = sorted(mounts.items(), key=lambda item: item[1][-1][1], reverse=True)
    return [{"mount": mount, "points": points} for mount, points in fullest][
        :MAX_MOUNTS
    ]


def chart_payload(
    raw: HostMetrics, host: Host, range_key: str, url: str
) -> dict[str, Any]:
    """The card's charts of one server from WatchFor's answer.

    A metric the agent doesn't send (an older version) is None; the card
    says so instead of drawing nothing.
    """
    series = list(raw.series)
    return {
        "host_id": host.id,
        "range": range_key,
        "step_s": raw.step_seconds or None,
        "from": raw.start.isoformat() if raw.start else None,
        "to": raw.end.isoformat() if raw.end else None,
        "agent_version": (host.agent_version or "")[:AGENT_VERSION_MAX] or None,
        # The server's page, built here (never a link from the answer).
        "url": url,
        "series": {
            "cpu": _own(series, "cpu.usage_pct"),
            "iowait": _own(series, "cpu.iowait_pct"),
            "load": _own(series, "load.1"),
            "mem": _own(series, "mem.used_pct"),
            "swap": _own(series, "swap.used_bytes", 0),
            "net_rx": _summed(series, "net.rx_bytes_per_s"),
            "net_tx": _summed(series, "net.tx_bytes_per_s"),
            "disks": _disks(series),
        },
    }


def _error_code(err: WatchForError) -> str:
    code = err.code or ""
    return code if ERROR_CODE_RE.fullmatch(code) else "unavailable"


async def async_get_server_charts(
    hass: HomeAssistant, entry: WatchForConfigEntry, host: Host, range_key: str
) -> dict[str, Any]:
    """Return one server's charts for ``range_key`` (cached for a minute)."""
    cache: OrderedDict[tuple[str, str, str], tuple[float, dict[str, Any]]] = (
        hass.data.setdefault(DATA_SERVER_CHARTS, OrderedDict())
    )
    key = (entry.entry_id, host.id, range_key)
    now_mono = time.monotonic()
    if (hit := cache.get(key)) is not None and hit[0] > now_mono:
        cache.move_to_end(key)
        return hit[1]

    budget: list[float] = hass.data.setdefault(DATA_BUDGET, [])
    budget[:] = [t for t in budget if now_mono - t < 60]
    if len(budget) >= FETCHES_PER_MINUTE:
        return {
            "host_id": host.id,
            "range": range_key,
            "error": "rate_limited",
            "retry_after": round(60 - (now_mono - budget[0])),
        }
    budget.append(now_mono)
    client = entry.runtime_data.client
    try:
        raw = await client.get_host_metrics(
            host.id, range_key, CHART_METRICS, per_core=False
        )
    except WatchForError as err:
        return {"host_id": host.id, "range": range_key, "error": _error_code(err)}
    result = chart_payload(
        raw, host, range_key, client.dashboard_url(client.host_path(host.id))
    )
    cache[key] = (now_mono + SERVER_CHARTS_TTL, result)
    while len(cache) > SERVER_CHARTS_CACHE_SIZE:
        cache.popitem(last=False)
    return result
