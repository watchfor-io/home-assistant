"""On-demand monitor history for the card (sparklines + uptime bars).

Nothing is stored in Home Assistant's database: the card asks, we fetch one
``GET /monitors/{id}/uptime`` from WatchFor, downsample it to at most 120
points, and keep the answer in memory for 2–10 minutes (bounded cache).
"""

from __future__ import annotations

from collections import OrderedDict
from datetime import UTC, datetime, timedelta
import math
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from . import describe
from .api import Incident, WatchForError, parse_datetime
from .const import DOMAIN, LOGGER, with_query

if TYPE_CHECKING:
    from .coordinator import WatchForConfigEntry

MAX_POINTS: Final = 120
CACHE_TTL: Final = {"24h": 120.0, "7d": 300.0, "30d": 600.0}
CACHE_SIZE: Final = 64
FETCHES_PER_MINUTE: Final = 20
# 0.7.3: what a person opens comes first. The card's page-load bars (sparklines, uptime bars) may spend at most this
# share of the minute's FETCHES_PER_MINUTE; what a person opened (a server's charts, a check's details, a dialog's
# history, a watch's incidents) may use all of it, so it always finds room (a big dashboard spent the whole minute on
# bars and the one server the owner clicked was refused). The total, and so the API's limit, stays the same.
BACKGROUND_SHARE: Final = 14
BARS: Final = {
    "24h": (24, timedelta(hours=1)),
    "7d": (28, timedelta(hours=6)),
    "30d": (30, timedelta(days=1)),
}
DATA_CACHE: Final = f"{DOMAIN}_history_cache"
DATA_BUDGET: Final = f"{DOMAIN}_history_budget"
# The monitor's incident list (for titles), shared by every range.
DATA_TITLES: Final = f"{DOMAIN}_history_titles"
TITLES_TTL: Final = 60.0


class HistoryRateLimited(Exception):
    """Too many history fetches this minute."""


def spend_budget(hass: HomeAssistant, *, on_demand: bool) -> int | None:
    """Take one fetch from the minute's budget: None when taken, else the seconds until there is room."""
    now_mono = time.monotonic()
    budget: list[float] = hass.data.setdefault(DATA_BUDGET, [])
    budget[:] = sorted(t for t in budget if now_mono - t < 60)
    limit = FETCHES_PER_MINUTE if on_demand else BACKGROUND_SHARE
    if len(budget) >= limit:
        return max(1, math.ceil(60 - (now_mono - budget[len(budget) - limit])))
    budget.append(now_mono)
    return None


def downsample(
    points: list[dict[str, Any]], limit: int = MAX_POINTS
) -> list[dict[str, Any]]:
    """Merge neighbouring buckets so at most ``limit`` points remain."""
    if len(points) <= limit:
        return points
    size = -(-len(points) // limit)
    merged: list[dict[str, Any]] = []
    for start in range(0, len(points), size):
        chunk = points[start : start + size]
        checks = sum(int(p.get("checks") or 0) for p in chunk)
        failed = sum(int(p.get("failed") or 0) for p in chunk)
        weighted = [
            (int(p["avg_ms"]), int(p.get("checks") or 1))
            for p in chunk
            if p.get("avg_ms") is not None
        ]
        total_weight = sum(w for _, w in weighted)
        avg = (
            round(sum(v * w for v, w in weighted) / total_weight)
            if total_weight
            else None
        )
        maxes = [int(p["max_ms"]) for p in chunk if p.get("max_ms") is not None]
        merged.append(
            {
                "t": chunk[0]["t"],
                "avg_ms": avg,
                "max_ms": max(maxes) if maxes else None,
                "checks": checks,
                "failed": failed,
            }
        )
    return merged


def build_bars(
    incidents: list[dict[str, Any]], range_key: str, now: datetime
) -> list[dict[str, Any]]:
    """Status-page style bars from the incidents that overlapped the period."""
    count, width = BARS[range_key]
    start = now - count * width
    spans: list[tuple[datetime, datetime, str]] = []
    for incident in incidents:
        began = parse_datetime(incident.get("started_at"))
        if began is None:
            continue
        ended = parse_datetime(incident.get("resolved_at")) or now
        spans.append((began, ended, str(incident.get("severity") or "critical")))
    bars: list[dict[str, Any]] = []
    for index in range(count):
        bar_start = start + index * width
        bar_end = bar_start + width
        down = timedelta()
        degraded = False
        for began, ended, severity in spans:
            overlap = min(ended, bar_end) - max(began, bar_start)
            if overlap.total_seconds() <= 0:
                continue
            if severity == "critical":
                down += overlap
            else:
                degraded = True
        pct = round(100 - 100 * down / width, 3)
        status = (
            "down" if down.total_seconds() > 0 else ("degraded" if degraded else "up")
        )
        bars.append(
            {
                "start": bar_start.isoformat(),
                "end": bar_end.isoformat(),
                "status": status,
                "uptime_pct": pct,
                "downtime_s": int(down.total_seconds()),
            }
        )
    return bars


MAX_RECENT_INCIDENTS = 10
# Incidents read for their titles: one page, newest first.
LISTED_INCIDENTS: Final = 20


def recent_incidents(
    entry: WatchForConfigEntry,
    incidents: list[dict[str, Any]],
    listed: dict[int, Incident] | None = None,
) -> list[dict[str, Any]]:
    """The newest incidents of the period: what happened, why, how bad, a link.

    The uptime payload has times only; the words come from the open
    incidents the integration already has, or from the monitor's incident
    list fetched with the history.
    """
    runtime = entry.runtime_data
    data = runtime.coordinator.data
    known: dict[int, Incident] = {**(listed or {}), **(data.incidents if data else {})}
    lang = describe.language(runtime.coordinator.hass)
    rows = sorted(
        incidents, key=lambda i: str(i.get("started_at") or ""), reverse=True
    )[:MAX_RECENT_INCIDENTS]
    result: list[dict[str, Any]] = []
    for incident in rows:
        incident_id = incident.get("id")
        full = known.get(incident_id) if isinstance(incident_id, int) else None
        result.append(
            {
                "id": incident_id,
                # The dialog is the monitor's: the rule, without its name.
                "title": describe.incident_title(
                    lang,
                    full,
                    monitor=False,
                    rule=runtime.heartbeats.home.rule_label(full),
                )
                if full
                else None,
                "reason": (full.reason or full.detected) if full else None,
                # 0.6.5: a home's incidents belong to its checks by rule name.
                "rule_name": full.rule_name if full else None,
                "started_at": incident.get("started_at"),
                "resolved_at": incident.get("resolved_at"),
                "severity": incident.get("severity")
                or (full.severity if full else None),
                "downtime_ms": incident.get("downtime_ms"),
                "url": runtime.client.dashboard_url(f"/incidents/{incident_id}")
                if isinstance(incident_id, int)
                else None,
            }
        )
    return result


# A home watch's incidents (0.6.6): the home monitor's of the last 30 days whose
# rule carries one of the watch's check names, newest first.
WATCH_INCIDENTS_DAYS: Final = 30
WATCH_INCIDENTS_SHOWN: Final = 5
WATCH_INCIDENTS_READ: Final = 100
DATA_WATCH_INCIDENTS: Final = f"{DOMAIN}_watch_incidents"


def watch_rule_names(check_names: list[str]) -> set[str]:
    """The rules WatchFor gives a home's checks: "<name>" and "<name>: sensors gone"."""
    return {n for name in check_names for n in (name, f"{name}: sensors gone")}


async def async_watch_incidents(
    hass: HomeAssistant, entry: WatchForConfigEntry, watch: str
) -> dict[str, Any]:
    """A home watch's own incidents, warnings too (0.6.6).

    Read from the home monitor's incident list (one read a minute, shared by
    every watch of the entry) and kept to the watch's checks: by the check's
    key its rule judges (0.7.2 QA: a rule's name is in the language of the
    day it was made, so after a rename or a language switch the dialog said
    "No incidents" beside an open one); by the rule's name only for a rule
    that doesn't say its key.
    """
    runtime = entry.runtime_data
    home = runtime.heartbeats.home
    names = home.check_names().get(watch) if home.active else None
    keys = set(home.check_keys().get(watch) or ()) if home.active else set()
    # The home's page on this entry's server, never a link from elsewhere.
    all_url = with_query(home.url, tab="incidents")
    if not home.active or not home.monitor_id:
        return {"watch": watch, "supported": False, "incidents": [], "total": 0}
    if not names and not keys:
        return {
            "watch": watch,
            "supported": True,
            "incidents": [],
            "total": 0,
            "all_url": all_url,
        }
    cache: dict[str, tuple[float, list[Incident]]] = hass.data.setdefault(
        DATA_WATCH_INCIDENTS, {}
    )
    now_mono = time.monotonic()
    hit = cache.get(entry.entry_id)
    if hit is not None and hit[0] > now_mono:
        listed = hit[1]
    else:
        # The watch's dialog asked: a person's click, the whole budget.
        if (wait := spend_budget(hass, on_demand=True)) is not None:
            return {
                "watch": watch,
                "supported": True,
                "error": "rate_limited",
                "retry_after": wait,
                "incidents": [],
                "total": 0,
                "all_url": all_url,
            }
        try:
            listed = await runtime.client.list_incidents(
                monitor_id=home.monitor_id,
                since=dt_util.utcnow() - timedelta(days=WATCH_INCIDENTS_DAYS),
                max_items=WATCH_INCIDENTS_READ,
            )
        except WatchForError as err:
            return {
                "watch": watch,
                "supported": True,
                "error": err.code or "unavailable",
                "incidents": [],
                "total": 0,
                "all_url": all_url,
            }
        cache[entry.entry_id] = (now_mono + TITLES_TTL, listed)
    wanted = watch_rule_names(names or [])
    lang = describe.language(hass)
    mine = sorted(
        (
            i
            for i in listed
            if (i.check_key in keys if i.check_key else i.rule_name in wanted)
        ),
        key=lambda i: i.started_at or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )
    return {
        "watch": watch,
        "supported": True,
        "total": len(mine),
        "all_url": all_url,
        "incidents": [
            {
                "id": i.id,
                "title": describe.incident_title(
                    lang, i, monitor=False, rule=home.rule_label(i)
                ),
                "rule_name": i.rule_name,
                # 0.7.3: which of the watch's checks it is about, so the card
                # leads with what happened in its own words, never the rule's
                # name in the language of the day it was made.
                "check_key": i.check_key,
                "home_words": home.home_words(i),
                "lang": lang,
                "missed_time": home.missed_time(i),
                "reason": i.reason or i.detected or None,
                "severity": i.severity,
                "status": i.status,
                "started_at": i.started_at.isoformat() if i.started_at else None,
                "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
                "url": runtime.client.dashboard_url(f"/incidents/{i.id}"),
            }
            for i in mine[:WATCH_INCIDENTS_SHOWN]
        ],
    }


async def _listed_incidents(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    monitor_id: str,
    *,
    on_demand: bool,
) -> dict[int, Incident]:
    """One page of the monitor's incidents, for titles and reasons.

    Cached for a minute and shared by the 24 h, 7 d and 30 d ranges; it
    counts against the same per-minute budget (the history's share). Without
    budget or on an error the rows keep their times, without words.
    """
    cache: dict[tuple[str, str], tuple[float, dict[int, Incident]]] = (
        hass.data.setdefault(DATA_TITLES, {})
    )
    key = (entry.entry_id, monitor_id)
    now_mono = time.monotonic()
    for stale in [k for k, (until, _) in cache.items() if until <= now_mono]:
        del cache[stale]
    if (hit := cache.get(key)) is not None:
        return hit[1]
    if spend_budget(hass, on_demand=on_demand) is not None:
        return {}
    try:
        listed = {
            i.id: i
            for i in await entry.runtime_data.client.list_incidents(
                monitor_id=monitor_id, max_items=LISTED_INCIDENTS
            )
        }
    except WatchForError as err:
        LOGGER.debug("No incident titles for %s: %s", monitor_id, err)
        return {}
    cache[key] = (now_mono + TITLES_TTL, listed)
    return listed


async def async_get_history(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    monitor_id: str,
    range_key: str,
    *,
    on_demand: bool = False,
) -> dict[str, Any]:
    """Return the history payload (cached for 60 s).

    ``on_demand``: a dialog a person opened asked (the whole budget), not a
    card's page-load bars (BACKGROUND_SHARE).
    """
    cache: OrderedDict[tuple[str, str, str], tuple[float, dict[str, Any]]] = (
        hass.data.setdefault(DATA_CACHE, OrderedDict())
    )
    key = (entry.entry_id, monitor_id, range_key)
    now_mono = time.monotonic()
    if (hit := cache.get(key)) is not None and hit[0] > now_mono:
        cache.move_to_end(key)
        return hit[1]

    if (wait := spend_budget(hass, on_demand=on_demand)) is not None:
        return {
            "monitor_id": monitor_id,
            "range": range_key,
            "error": "rate_limited",
            "retry_after": wait,
        }

    client = entry.runtime_data.client
    params: dict[str, str | int] = {"period": range_key}
    if range_key != "30d":
        params["series"] = "true"
    try:
        raw = await client.get_monitor_uptime(monitor_id, params)
    except WatchForError as err:
        return {
            "monitor_id": monitor_id,
            "range": range_key,
            "error": err.code or "unavailable",
        }
    now = dt_util.utcnow()
    series = raw.get("response_time_series") or []
    points = [
        {
            "t": item.get("at"),
            "avg_ms": item.get("avg_ms"),
            "max_ms": item.get("max_ms"),
            "checks": item.get("checks") or 0,
            "failed": item.get("failed") or 0,
        }
        for item in series
        if isinstance(item, dict) and item.get("at")
    ]
    incidents = [i for i in raw.get("incidents") or [] if isinstance(i, dict)]
    listed: dict[int, Incident] = {}
    data = entry.runtime_data.coordinator.data
    open_ids = set(data.incidents) if data else set()
    if any(isinstance(i.get("id"), int) and i["id"] not in open_ids for i in incidents):
        listed = await _listed_incidents(hass, entry, monitor_id, on_demand=on_demand)
    result = {
        "monitor_id": monitor_id,
        "range": range_key,
        "generated_at": now.isoformat(),
        "uptime_pct": raw.get("uptime_percent"),
        "avg_response_ms": raw.get("avg_response_time_ms"),
        "incident_count": raw.get("incident_count") or len(incidents),
        "bucket_seconds": raw.get("series_bucket_seconds"),
        "points": downsample(points),
        "bars": build_bars(incidents, range_key, now),
        "recent_incidents": recent_incidents(entry, incidents, listed),
    }
    cache[key] = (now_mono + CACHE_TTL[range_key], result)
    while len(cache) > CACHE_SIZE:
        cache.popitem(last=False)
    return result
