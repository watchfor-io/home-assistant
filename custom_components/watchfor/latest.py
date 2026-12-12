"""Headline numbers of a monitor's latest check, per monitor type.

Read on demand when someone opens a monitor's detail dialog (one
``GET /monitors/{id}``, cached for a minute and sharing the history budget),
never polled. Only the fields listed here leave the integration: the rest of
the response (configuration, ping URLs, response bodies) is never sent to the
browser.
"""

from __future__ import annotations

from collections import OrderedDict
import time
from typing import Any, Final

from homeassistant.core import HomeAssistant

from .api import WatchForError
from .const import DOMAIN
from .coordinator import WatchForConfigEntry
from .history import DATA_BUDGET, FETCHES_PER_MINUTE

DATA_LATEST_CACHE: Final = f"{DOMAIN}_latest_cache"
LATEST_TTL: Final = 60.0
LATEST_CACHE_SIZE: Final = 64
MAX_METRICS: Final = 4
MAX_TEXT: Final = 80
MAX_LIST: Final = 6
# Status codes where 0 means "nothing was fetched", not a code.
ZERO_IS_NONE: Final = frozenset({"status_code", "robots_txt"})

L = "latest."
LC = "last_check."

# type → (key, path, unit[, "of" path]) in the order the WatchFor monitor page
# shows them. Units: ms, %, ratio (0-1), score (0-1), d, count, bytes, bool,
# text, list, timestamp, unitless. Mirrors the web app's headline cards.
METRICS: Final[dict[str, tuple[tuple[str, ...], ...]]] = {
    "http": (
        ("response_time", LC + "duration_ms", "ms"),
        ("ssl_certificate", L + "cert_days_left", "d"),
        ("status_code", L + "status_code", "text"),
        ("ttfb", L + "ttfb_ms", "ms"),
    ),
    "api": (
        ("response_time", L + "response_time_ms", "ms"),
        ("status_code", L + "status_code", "text"),
        ("assertions_failed", L + "assertions_failed", "count", L + "assertions_total"),
        ("ssl_certificate", L + "cert_days_left", "d"),
    ),
    "tcp": (
        ("connect_time", L + "connect_ms", "ms"),
        ("tls_handshake", L + "tls_handshake_ms", "ms"),
        ("ssl_certificate", L + "cert_days_left", "d"),
    ),
    "udp": (
        ("first_byte", L + "first_byte_ms", "ms"),
        ("packet_loss", L + "packet_loss_pct", "%"),
        ("jitter", L + "jitter_ms", "ms"),
        ("response_received", L + "response_received", "bool"),
    ),
    "icmp": (
        ("ping_rtt", L + "rtt_avg_ms", "ms"),
        ("packet_loss", L + "packet_loss_pct", "%"),
        ("jitter", L + "jitter_ms", "ms"),
    ),
    "dns": (
        ("lookup_time", L + "lookup_ms", "ms"),
        ("rcode", L + "rcode", "text"),
        ("answers", L + "answers_count", "count"),
    ),
    "smtp": (
        ("connect_time", L + "connect_ms", "ms"),
        ("tls", L + "tls_supported", "bool"),
        ("open_relay", L + "open_relay", "bool"),
        ("fcrdns", L + "ptr_valid", "bool"),
    ),
    "sitemap": (
        ("url_count", L + "url_count", "count"),
        ("broken_percent", L + "broken_percent", "%"),
        ("broken_urls", L + "broken_urls", "count"),
    ),
    "mtr": (
        ("destination_latency", L + "rtt_avg_ms", "ms"),
        ("destination_loss", L + "destination_loss_pct", "%"),
        ("destination_reached", L + "destination_reached", "bool"),
        ("hops", L + "hops", "count"),
    ),
    "ntp": (
        ("offset", L + "offset_ms", "ms"),
        ("stratum", L + "stratum", "count"),
        ("delay", L + "delay_ms", "ms"),
        ("jitter", L + "jitter_ms", "ms"),
    ),
    "websocket": (
        ("handshake", L + "handshake_ms", "ms"),
        ("ping_rtt", L + "ping_rtt_ms", "ms"),
        ("message_matched", L + "message_matched", "bool"),
        ("total_time", LC + "duration_ms", "ms"),
    ),
    "blacklist": (
        ("listed", L + "listed_count", "count", L + "checked_count"),
        ("listed_on", L + "listed_on", "list"),
        ("timeouts", L + "timeout_count", "count"),
    ),
    "breach": (
        ("breaches", L + "breach_count", "count"),
        ("recent", L + "recent_count", "count"),
    ),
    "safe_browsing": (
        ("safe_browsing", L + "listed", "bool"),
        ("threat_types", L + "threat_types", "list"),
    ),
    "ports": (
        ("missing_open", L + "missing_open", "list"),
        ("unexpected_open", L + "unexpected_open", "list"),
        ("open_ports", L + "open", "count", L + "checked"),
    ),
    "grpc": (
        ("grpc_status", L + "status_name", "text"),
        ("health", L + "health_status", "text"),
        ("rpc_time", L + "rpc_time_ms", "ms"),
        ("ssl_certificate", L + "cert_days_left", "d"),
    ),
    "seo": (
        ("indexability_mismatch", L + "indexability_mismatch", "count"),
        ("canonical_mismatch", L + "canonical_mismatch", "count"),
        ("changed_pages", L + "changed_pages", "count"),
        ("robots_txt", L + "robots_txt_status", "text"),
    ),
    "email_policy": (
        ("spf", L + "spf_valid", "bool"),
        ("dmarc", L + "dmarc_valid", "bool"),
        ("dmarc_policy", L + "dmarc_policy", "text"),
        ("dkim", L + "dkim_valid", "bool"),
    ),
    "cdn": (
        ("provider", L + "provider", "text"),
        ("cache_status", L + "cache_status", "text"),
        ("cache_hit_ratio", L + "cache_hit_ratio", "ratio"),
        ("ttfb", L + "ttfb_ms", "ms"),
    ),
    "cms": (
        ("cms", L + "name", "text"),
        ("cms_detected", L + "detected", "bool"),
        ("match_source", L + "source", "text"),
    ),
    "brotli": (
        ("brotli", L + "supported", "bool"),
        ("response_time", LC + "duration_ms", "ms"),
    ),
    "favicon": (
        ("favicon", L + "found", "bool"),
        ("size", L + "bytes", "bytes"),
        ("content_type_ok", L + "content_type_ok", "bool"),
    ),
    "mcp": (
        ("response_time", LC + "duration_ms", "ms"),
        ("tools", L + "tools_count", "count"),
        ("server", L + "server_name", "text"),
        ("ssl_certificate", L + "cert_days_left", "d"),
    ),
    # Lab audits: LCP, CLS and TBT (INP needs real visitors), not the run time.
    "browser": (
        ("lcp", L + "lcp_ms", "ms"),
        ("cls", L + "cls", "unitless"),
        ("tbt", L + "tbt_ms", "ms"),
        ("performance", L + "performance_score", "score"),
    ),
    "playwright": (
        ("last_run", L + "status", "text"),
        ("run_time", LC + "duration_ms", "ms"),
        ("tests_passed", L + "tests_passed", "count", L + "tests_total"),
        ("failed_step", L + "failed_step", "text"),
    ),
    "integrity": (
        ("security_findings", L + "security_findings", "count"),
        ("pages_changed", L + "pages_changed", "count"),
        ("pages", L + "pages_checked", "count"),
        ("text_change", L + "text_change_pct_max", "%"),
    ),
    "imap": (
        ("login", L + "login_ok", "bool"),
        ("messages", L + "messages", "count"),
        ("ssl_certificate", L + "cert_days_left", "d"),
        ("tls_version", L + "tls_version", "text"),
    ),
    "pop3": (
        ("login", L + "login_ok", "bool"),
        ("messages", L + "messages", "count"),
        ("ssl_certificate", L + "cert_days_left", "d"),
        ("tls_version", L + "tls_version", "text"),
    ),
    "email_roundtrip": (
        ("delivered", L + "delivered", "bool"),
        ("delivery_time", L + "delivery_ms", "ms"),
        ("in_spam", L + "in_spam", "bool"),
        ("dmarc", L + "dmarc_pass", "bool"),
    ),
    "game": (
        ("players", L + "players", "count", L + "max_players"),
        ("ping", L + "query_ping_ms", "ms"),
        ("server", L + "server_name", "text"),
        ("map", L + "map", "text"),
    ),
    # Never the ping URL or token: only times and the exit code.
    "heartbeat": (
        ("last_ping", L + "last_ping_at", "timestamp"),
        ("next_ping", L + "next_expected_at", "timestamp"),
        ("missed", L + "missed", "bool"),
        ("exit_code", L + "last_exit_code", "text"),
    ),
    "ssl": (
        ("ssl_certificate", L + "days_until_expiry", "d"),
        ("issuer", L + "issuer", "text"),
        ("protocol", L + "protocol", "text"),
        ("tls_grade", L + "tls_grade", "text"),
    ),
    "rdap": (
        ("domain_expiry", L + "days_until_expiry", "d"),
        ("registrar", L + "registrar", "text"),
        ("nameservers", L + "nameservers", "list"),
    ),
    "ftp": (
        ("connect", L + "connected", "bool"),
        ("login", L + "login_ok", "bool"),
        ("ftps", L + "secure", "bool"),
        ("total_time", LC + "duration_ms", "ms"),
    ),
    "sftp": (
        ("connect", L + "connected", "bool"),
        ("login", L + "login_ok", "bool"),
        ("total_time", LC + "duration_ms", "ms"),
    ),
}


def _get(body: Any, path: str) -> Any:
    value = body
    for part in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def _clean(value: Any, unit: str) -> Any:
    """Keep plain JSON values only; empty, zero-for-missing and odd types are dropped."""
    if value is None or value == "":
        return None
    if unit == "bool":
        return value if isinstance(value, bool) else None
    if unit == "list":
        if not isinstance(value, list):
            return None
        items = [str(x)[:MAX_TEXT] for x in value if isinstance(x, (str, int, float))]
        if not items:
            return None
        return items[:MAX_LIST] + (
            [f"+{len(items) - MAX_LIST}"] if len(items) > MAX_LIST else []
        )
    if unit in ("text", "timestamp"):
        return str(value)[:MAX_TEXT] if isinstance(value, (str, int, float)) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def headline_metrics(monitor_type: str, body: dict[str, Any]) -> list[dict[str, Any]]:
    """The type's headline numbers that the latest check has (nulls left out)."""
    out: list[dict[str, Any]] = []
    for spec in METRICS.get(monitor_type, ()):
        key, path, unit = spec[0], spec[1], spec[2]
        value = _clean(_get(body, path), unit)
        if value is None or (key in ZERO_IS_NONE and str(value) == "0"):
            continue
        metric: dict[str, Any] = {"key": key, "value": value, "unit": unit}
        if len(spec) > 3 and isinstance(total := _get(body, spec[3]), (int, float)):
            if total == 0:
                # "0 of 0 assertions failed": none are set up, nothing to show.
                continue
            metric["of"] = total
        out.append(metric)
        if len(out) == MAX_METRICS:
            break
    return out


async def async_get_latest(
    hass: HomeAssistant, entry: WatchForConfigEntry, monitor_id: str
) -> dict[str, Any]:
    """Return the monitor's headline metrics (cached for a minute)."""
    cache: OrderedDict[tuple[str, str], tuple[float, dict[str, Any]]] = (
        hass.data.setdefault(DATA_LATEST_CACHE, OrderedDict())
    )
    key = (entry.entry_id, monitor_id)
    now_mono = time.monotonic()
    if (hit := cache.get(key)) is not None and hit[0] > now_mono:
        cache.move_to_end(key)
        return hit[1]

    budget: list[float] = hass.data.setdefault(DATA_BUDGET, [])
    budget[:] = [t for t in budget if now_mono - t < 60]
    if len(budget) >= FETCHES_PER_MINUTE:
        return {
            "monitor_id": monitor_id,
            "error": "rate_limited",
            "retry_after": round(60 - (now_mono - budget[0])),
        }
    budget.append(now_mono)
    try:
        body = await entry.runtime_data.client.get_monitor_detail(monitor_id)
    except WatchForError as err:
        return {"monitor_id": monitor_id, "error": err.code or "unavailable"}
    monitor_type = str(body.get("type") or "")
    result = {
        "monitor_id": monitor_id,
        "type": monitor_type,
        "checked_at": _clean(
            _get(body, "latest.checked_at") or _get(body, "last_check.at"), "timestamp"
        ),
        "metrics": headline_metrics(monitor_type, body),
    }
    cache[key] = (now_mono + LATEST_TTL, result)
    while len(cache) > LATEST_CACHE_SIZE:
        cache.popitem(last=False)
    return result
