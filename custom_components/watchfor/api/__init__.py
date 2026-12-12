"""WatchFor API client (pure asyncio; no Home Assistant imports)."""

from .client import DEFAULT_SERVER, WatchForClient, normalize_server
from .exceptions import (
    WatchForAuthenticationError,
    WatchForConflictError,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    WatchForServerError,
    WatchForValidationError,
)
from .heartbeat import send_ping, truncate_body
from .models import (
    AlertRule,
    CurrentIncident,
    ExpiringItem,
    ExpiryInfo,
    Host,
    Incident,
    KeyIdentity,
    MaintenanceWindow,
    Monitor,
    MonitorMetrics,
    Organization,
    Plan,
    Summary,
    parse_datetime,
)
from .prometheus import parse_monitor_metrics

__all__ = [
    "DEFAULT_SERVER",
    "AlertRule",
    "CurrentIncident",
    "ExpiringItem",
    "ExpiryInfo",
    "Host",
    "Incident",
    "KeyIdentity",
    "MaintenanceWindow",
    "Monitor",
    "MonitorMetrics",
    "Organization",
    "Plan",
    "Summary",
    "WatchForAuthenticationError",
    "WatchForClient",
    "WatchForConflictError",
    "WatchForConnectionError",
    "WatchForError",
    "WatchForForbiddenError",
    "WatchForNotFoundError",
    "WatchForRateLimitError",
    "WatchForServerError",
    "WatchForValidationError",
    "normalize_server",
    "parse_datetime",
    "parse_monitor_metrics",
    "send_ping",
    "truncate_body",
]
