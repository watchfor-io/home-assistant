"""Minimal parser for WatchFor's Prometheus export (``GET /metrics``).

Only the per-monitor families the integration shows are read; everything
else is skipped line by line, so memory stays proportional to the number
of monitors, not to the size of the export.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
import math
import re
from typing import Final

from .models import MonitorMetrics

_LINE_RE: Final = re.compile(
    r"^(?P<name>[a-zA-Z_:][a-zA-Z0-9_:]*)\{(?P<labels>[^}]*)\}\s+(?P<value>\S+)"
)
_LABEL_RE: Final = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')

_FAMILIES: Final = frozenset(
    {
        "watchfor_monitor_last_check_timestamp_seconds",
        "watchfor_monitor_last_check_success",
        "watchfor_monitor_last_check_duration_seconds",
        "watchfor_monitor_avg_duration_24h_seconds",
        "watchfor_monitor_uptime_ratio",
        "watchfor_ssl_certificate_expiry_timestamp_seconds",
        "watchfor_domain_expiry_timestamp_seconds",
        "watchfor_heartbeat_last_ping_timestamp_seconds",
    }
)


def _ts(value: float) -> datetime | None:
    if value <= 0 or math.isnan(value) or math.isinf(value):
        return None
    return datetime.fromtimestamp(value, UTC)


def _ms(value: float) -> int | None:
    if value < 0 or math.isnan(value) or math.isinf(value):
        return None
    return round(value * 1000)


def parse_monitor_metrics(text: str) -> dict[str, MonitorMetrics]:
    """Return per-monitor metrics keyed by monitor id."""
    result: dict[str, MonitorMetrics] = {}
    for line in text.splitlines():
        if not line.startswith("watchfor_") or "{" not in line:
            continue
        match = _LINE_RE.match(line)
        if not match or match["name"] not in _FAMILIES:
            continue
        labels = dict(_LABEL_RE.findall(match["labels"]))
        monitor_id = labels.get("monitor_id")
        if not monitor_id:
            continue
        try:
            value = float(match["value"])
        except ValueError:
            continue
        current = result.get(monitor_id, MonitorMetrics())
        name = match["name"]
        if name == "watchfor_monitor_last_check_timestamp_seconds":
            current = replace(current, last_check_at=_ts(value))
        elif name == "watchfor_monitor_last_check_success":
            current = replace(current, last_check_success=value >= 1)
        elif name == "watchfor_monitor_last_check_duration_seconds":
            current = replace(current, last_check_duration_ms=_ms(value))
        elif name == "watchfor_monitor_avg_duration_24h_seconds":
            current = replace(current, avg_duration_24h_ms=_ms(value))
        elif name == "watchfor_monitor_uptime_ratio":
            pct = None if math.isnan(value) else round(value * 100, 3)
            window = labels.get("window")
            if window == "24h":
                current = replace(current, uptime_24h=pct)
            elif window == "7d":
                current = replace(current, uptime_7d=pct)
            elif window == "30d":
                current = replace(current, uptime_30d=pct)
        elif name == "watchfor_ssl_certificate_expiry_timestamp_seconds":
            current = replace(current, ssl_expires_at=_ts(value))
        elif name == "watchfor_domain_expiry_timestamp_seconds":
            current = replace(current, domain_expires_at=_ts(value))
        else:
            current = replace(current, heartbeat_last_ping_at=_ts(value))
        result[monitor_id] = current
    return result
