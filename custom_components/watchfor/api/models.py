"""Typed models for the parts of the WatchFor REST API the client uses.

Every parser is tolerant: unknown fields are ignored and missing optional
fields become ``None`` so that additive API changes never break the client.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
import math
import re
from typing import Any, Final, Literal, cast

type JsonDict = dict[str, Any]

MonitorStatus = Literal["up", "degraded", "down", "paused", "unknown"]
HostStatus = Literal["online", "stale", "offline", "never"]
IncidentStatus = Literal["firing", "acknowledged", "resolved"]


def parse_datetime(value: object) -> datetime | None:
    """Parse an ISO 8601 timestamp from the API (``Z`` suffix allowed)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _str(value: object, default: str = "") -> str:
    return value if isinstance(value, str) else default


def _opt_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _int(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        # NaN and infinity have no integer (int() would raise).
        return int(value) if math.isfinite(value) else default
    return default


def _opt_float(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    return None


def _str_list(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item for item in value if isinstance(item, str))


def _dict(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


# A home's ``features`` and old-monitor counts, as kept in the entry.
FEATURES_MAX: Final = 32
FEATURE_RE: Final = re.compile(r"[a-z0-9_]{1,40}")
COUNT_MAX: Final = 10_000


def _features(value: list[Any]) -> tuple[str, ...]:
    names = (v for v in _str_list(value) if FEATURE_RE.fullmatch(v))
    return tuple(dict.fromkeys(names))[:FEATURES_MAX]


def _count(value: object) -> int:
    return min(max(_int(value, 0), 0), COUNT_MAX)


@dataclass(frozen=True, slots=True)
class Organization:
    """The organization an API key belongs to."""

    id: str
    name: str
    slug: str


# The least-privilege scope (0.7): read, and change only this install's home.
SCOPE_HOMES_OWN: Final = "homes:own"


@dataclass(frozen=True, slots=True)
class KeyIdentity:
    """Result of ``GET /me``."""

    organization: Organization
    scope: Literal["read", "write", "homes:own"]

    @property
    def can_write(self) -> bool:
        """Return True when the key may create, change and delete."""
        return self.scope == "write"

    @property
    def home_only(self) -> bool:
        """Read, and change only this install's home (``homes:own``)."""
        return self.scope == SCOPE_HOMES_OWN

    @classmethod
    def from_api(cls, raw: object) -> KeyIdentity:
        """Build from the API payload."""
        data = _dict(raw)
        org = _dict(data.get("organization"))
        raw_scope = data.get("scope")
        scope: Literal["read", "write", "homes:own"] = (
            "write"
            if raw_scope == "write"
            else "homes:own"
            if raw_scope == SCOPE_HOMES_OWN
            else "read"
        )
        return cls(
            organization=Organization(
                id=_str(org.get("id")),
                name=_str(org.get("name")),
                slug=_str(org.get("slug")),
            ),
            scope=scope,
        )


@dataclass(frozen=True, slots=True)
class Plan:
    """Result of ``GET /plan`` (only the fields the integration needs)."""

    name: str
    max_monitors: int | None
    monitors_used: int
    max_maintenance_windows: int | None
    maintenance_windows_used: int
    max_hosts: int | None
    hosts_used: int
    api_requests_per_minute: int
    allow_prometheus_metrics: bool

    @property
    def monitors_left(self) -> int | None:
        """Monitor slots left, None when unlimited."""
        if self.max_monitors is None or self.max_monitors < 0:
            return None
        return max(self.max_monitors - self.monitors_used, 0)

    @classmethod
    def from_api(cls, raw: object) -> Plan:
        """Build from the API payload."""
        data = _dict(raw)
        limits = _dict(data.get("limits"))
        usage = _dict(data.get("usage"))

        def limit(key: str) -> int | None:
            value = limits.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            return None

        return cls(
            name=_str(data.get("name"), "Unknown"),
            max_monitors=limit("max_monitors"),
            monitors_used=_int(usage.get("monitors")),
            max_maintenance_windows=limit("max_maintenance_windows"),
            maintenance_windows_used=_int(usage.get("maintenance_windows")),
            max_hosts=limit("max_hosts"),
            hosts_used=_int(usage.get("hosts")),
            api_requests_per_minute=_int(limits.get("api_requests_per_minute"), 60),
            allow_prometheus_metrics=bool(limits.get("allow_prometheus_metrics")),
        )


@dataclass(frozen=True, slots=True)
class ExpiringItem:
    """One entry of the summary's ``expiring.soonest`` list."""

    monitor_id: str
    name: str
    kind: str
    days_left: int | None
    expires_at: datetime | None
    target: str = ""


@dataclass(frozen=True, slots=True)
class Summary:
    """Result of ``GET /summary``: the cheap organization snapshot."""

    monitors_total: int
    monitors_up: int
    monitors_degraded: int
    monitors_down: int
    monitors_paused: int
    monitors_unknown: int
    health_score: int | None
    incidents_firing: int
    incidents_firing_critical: int
    incidents_firing_warning: int
    incidents_acknowledged: int
    incidents_started_24h: int
    open_maintenance_windows: int
    hosts_total: int
    hosts_online: int
    hosts_stale: int
    hosts_offline: int
    expiring: tuple[ExpiringItem, ...] = ()

    @property
    def open_incidents(self) -> int:
        """Firing plus acknowledged incidents."""
        return self.incidents_firing + self.incidents_acknowledged

    @property
    def fingerprint(self) -> tuple[int, ...]:
        """Values whose change means the detailed lists are worth re-reading."""
        return (
            self.monitors_total,
            self.monitors_up,
            self.monitors_degraded,
            self.monitors_down,
            self.monitors_paused,
            self.monitors_unknown,
            self.incidents_firing,
            self.incidents_acknowledged,
            self.incidents_started_24h,
            self.open_maintenance_windows,
            self.hosts_total,
            self.hosts_online,
            self.hosts_stale,
            self.hosts_offline,
        )

    @classmethod
    def from_api(cls, raw: object) -> Summary:
        """Build from the API payload."""
        data = _dict(raw)
        monitors = _dict(data.get("monitors"))
        incidents = _dict(data.get("incidents"))
        hosts = _dict(data.get("hosts"))
        fleet = _dict(data.get("fleet"))
        expiring = _dict(data.get("expiring"))
        soonest = expiring.get("soonest")
        items: list[ExpiringItem] = []
        if isinstance(soonest, list):
            for raw in soonest:
                item = _dict(raw)
                days = item.get("days_left")
                items.append(
                    ExpiringItem(
                        monitor_id=_str(item.get("monitor_id")),
                        name=_str(item.get("name")),
                        kind=_str(item.get("kind")),
                        days_left=days if isinstance(days, int) else None,
                        expires_at=parse_datetime(item.get("expires_at")),
                        target=_str(item.get("target")),
                    )
                )
        score = fleet.get("health_score", monitors.get("health_score"))
        return cls(
            monitors_total=_int(monitors.get("total")),
            monitors_up=_int(monitors.get("up")),
            monitors_degraded=_int(monitors.get("degraded")),
            monitors_down=_int(monitors.get("down")),
            monitors_paused=_int(monitors.get("paused")),
            monitors_unknown=_int(monitors.get("unknown")),
            health_score=score if isinstance(score, int) else None,
            incidents_firing=_int(incidents.get("firing")),
            incidents_firing_critical=_int(incidents.get("firing_critical")),
            incidents_firing_warning=_int(incidents.get("firing_warning")),
            incidents_acknowledged=_int(incidents.get("acknowledged")),
            incidents_started_24h=_int(incidents.get("started_24h")),
            open_maintenance_windows=_int(data.get("open_maintenance_windows")),
            hosts_total=_int(hosts.get("total")),
            hosts_online=_int(hosts.get("online")),
            hosts_stale=_int(hosts.get("stale")),
            hosts_offline=_int(hosts.get("offline")),
            expiring=tuple(items),
        )


@dataclass(frozen=True, slots=True)
class CurrentIncident:
    """The open incident a monitor row carries."""

    id: int
    severity: str
    status: str
    started_at: datetime | None
    message: str | None


@dataclass(frozen=True, slots=True)
class Monitor:
    """One row of ``GET /monitors``."""

    id: str
    name: str
    type: str
    target: str
    status: MonitorStatus
    status_reason: str | None
    active: bool
    maintenance: bool
    tags: tuple[str, ...]
    interval_seconds: int | None
    ping_url: str | None
    current_incident: CurrentIncident | None
    config: Mapping[str, Any] = field(default_factory=dict)
    # False on a server that doesn't send ``current_incident`` at all (the
    # status entity then follows the last check, as before 0.4.4).
    incident_known: bool = True

    @property
    def unconfirmed_failure(self) -> bool:
        """The last check failed, but WatchFor opened no incident (not confirmed).

        Never on a server that doesn't send the monitor's open incident.
        """
        return (
            self.incident_known
            and self.current_incident is None
            and self.status in ("down", "degraded")
        )

    @property
    def paused(self) -> bool:
        """Return True when checks are paused."""
        return self.status == "paused" or not self.active

    @classmethod
    def from_api(cls, raw: object) -> Monitor:
        """Build from the API payload."""
        data = _dict(raw)
        raw_status = data.get("status")
        status = cast(
            MonitorStatus,
            raw_status
            if raw_status in ("up", "degraded", "down", "paused", "unknown")
            else "unknown",
        )
        inc_raw = data.get("current_incident")
        incident: CurrentIncident | None = None
        if isinstance(inc_raw, Mapping) and isinstance(inc_raw.get("id"), int):
            incident = CurrentIncident(
                id=inc_raw["id"],
                severity=_str(inc_raw.get("severity"), "critical"),
                status=_str(inc_raw.get("status"), "firing"),
                started_at=parse_datetime(inc_raw.get("started_at")),
                message=_opt_str(inc_raw.get("message")),
            )
        interval = data.get("interval_seconds")
        active = data.get("active")
        return cls(
            id=_str(data.get("id")),
            name=_str(data.get("name")),
            type=_str(data.get("type")),
            target=_str(data.get("target")),
            status=status,
            status_reason=_opt_str(data.get("status_reason")),
            active=active if isinstance(active, bool) else status != "paused",
            maintenance=bool(data.get("maintenance")),
            tags=_str_list(data.get("tags")),
            interval_seconds=interval if isinstance(interval, int) else None,
            ping_url=_opt_str(data.get("ping_url")),
            current_incident=incident,
            config=_dict(data.get("config")),
            incident_known="current_incident" in data,
        )


@dataclass(frozen=True, slots=True)
class Host:
    """One row of ``GET /hosts``."""

    id: str
    name: str
    status: HostStatus
    last_seen_at: datetime | None
    cpu_pct: float | None
    memory_pct: float | None
    disk_pct: float | None
    os: str | None
    agent_version: str | None
    monitor_id: str | None
    tags: tuple[str, ...]

    @classmethod
    def from_api(cls, raw: object) -> Host:
        """Build from the API payload."""
        data = _dict(raw)
        raw_status = data.get("status")
        status = cast(
            HostStatus,
            raw_status
            if raw_status in ("online", "stale", "offline", "never")
            else "never",
        )
        metrics = _dict(data.get("metrics"))
        return cls(
            id=_str(data.get("id")),
            name=_str(data.get("name")),
            status=status,
            last_seen_at=parse_datetime(data.get("last_seen_at")),
            cpu_pct=_opt_float(metrics.get("cpu_pct")),
            memory_pct=_opt_float(metrics.get("memory_pct")),
            disk_pct=_opt_float(metrics.get("disk_pct")),
            os=_opt_str(data.get("os")),
            agent_version=_opt_str(data.get("agent_version")),
            monitor_id=_opt_str(data.get("monitor_id")),
            tags=_str_list(data.get("tags")),
        )


# ``GET /hosts/{id}/metrics`` (0.7.1): what one answer may carry once read.
# WatchFor buckets a 24-hour range to 288 points and 7 days to 336; per-core
# CPU and per-interface rows of a large machine are the bulk of the rest.
HOST_SERIES_MAX: Final = 256
HOST_POINTS_MAX: Final = 2000
HOST_LABELS_MAX: Final = 8
HOST_LABEL_TEXT_MAX: Final = 120
HOST_METRIC_RE: Final = re.compile(r"[a-z][a-z0-9_.]{0,79}")


def _number(value: object) -> float | None:
    """A finite number (never a bool, NaN or infinity)."""
    number = _opt_float(value)
    return number if number is not None and math.isfinite(number) else None


@dataclass(frozen=True, slots=True)
class HostSeries:
    """One metric (one label set: a mount, an interface) over time."""

    metric: str
    labels: Mapping[str, str]
    # (unix seconds, the bucket's average), oldest first.
    points: tuple[tuple[float, float], ...]
    # (unix seconds, the bucket's highest sample), the same buckets; None from
    # a server that doesn't send them (before www #604).
    max_points: tuple[tuple[float, float], ...] | None = None

    @classmethod
    def from_api(cls, raw: object) -> HostSeries | None:
        """Build from one ``series`` row; None for a row that isn't one."""
        data = _dict(raw)
        metric = data.get("metric")
        if not isinstance(metric, str) or not HOST_METRIC_RE.fullmatch(metric):
            return None
        labels = {
            key[:HOST_LABEL_TEXT_MAX]: value[:HOST_LABEL_TEXT_MAX]
            for key, value in list(_dict(data.get("labels")).items())[:HOST_LABELS_MAX]
            if isinstance(key, str) and isinstance(value, str)
        }
        raw_max = data.get("max_points")
        return cls(
            metric=metric,
            labels=labels,
            points=_host_points(data.get("points")),
            max_points=_host_points(raw_max) if isinstance(raw_max, list) else None,
        )


def _host_points(raw: object) -> tuple[tuple[float, float], ...]:
    """``[[unix seconds, value], …]`` → finite pairs, oldest first (capped)."""
    points: list[tuple[float, float]] = []
    for point in raw if isinstance(raw, list) else ():
        if not isinstance(point, list) or len(point) != 2:
            continue
        at, value = _number(point[0]), _number(point[1])
        if at is not None and value is not None and at > 0:
            points.append((at, value))
        if len(points) >= HOST_POINTS_MAX:
            break
    points.sort(key=lambda p: p[0])
    return tuple(points)


@dataclass(frozen=True, slots=True)
class HostMetrics:
    """Result of ``GET /hosts/{id}/metrics``: bucketed series of one host."""

    host_id: str
    range: str
    step_seconds: int
    start: datetime | None
    end: datetime | None
    series: tuple[HostSeries, ...]

    @classmethod
    def from_api(cls, raw: object) -> HostMetrics:
        """Build from the API payload (at most HOST_SERIES_MAX series)."""
        data = _dict(raw)
        rows = data.get("series")
        series: list[HostSeries] = []
        for row in rows if isinstance(rows, list) else ():
            if (one := HostSeries.from_api(row)) is not None:
                series.append(one)
            if len(series) >= HOST_SERIES_MAX:
                break
        return cls(
            host_id=_str(data.get("host_id")),
            range=_str(data.get("range")),
            step_seconds=max(_int(data.get("step_seconds")), 0),
            start=parse_datetime(data.get("from")),
            end=parse_datetime(data.get("to")),
            series=tuple(series),
        )


@dataclass(frozen=True, slots=True)
class Incident:
    """One incident (``GET /incidents`` row or a single incident)."""

    id: int
    status: IncidentStatus
    severity: str
    message: str
    monitor_id: str | None
    monitor_name: str | None
    rule_name: str | None
    started_at: datetime | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    detected: str | None = None
    reason: str | None = None
    # Where the checks that opened it failed (fire-time snapshot).
    locations: tuple[str, ...] = ()
    # 0.7 QA: a home's check its rule judges, by key (never by its name,
    # which is in the language of the day it was made), and how: "problem",
    # "gone", or the home itself ("liveness", "stale"; key "alive").
    check_key: str | None = None
    check_kind: str | None = None

    @property
    def title(self) -> str:
        """A short human title for notifications."""
        what = self.rule_name or self.message or "Incident"
        if self.monitor_name:
            return f"{self.monitor_name}: {what}"
        return what

    @classmethod
    def from_api(cls, raw: object) -> Incident:
        """Build from the API payload."""
        data = _dict(raw)
        raw_status = data.get("status")
        status = cast(
            IncidentStatus,
            raw_status
            if raw_status in ("firing", "acknowledged", "resolved")
            else "firing",
        )
        monitor = _dict(data.get("monitor"))
        rule = _dict(data.get("rule"))
        root = _dict(data.get("root_cause"))
        trigger = _dict(data.get("trigger"))
        check = home_check_of_metric(rule.get("metric"))
        return cls(
            id=_int(data.get("id")),
            status=status,
            severity=_str(data.get("severity"), "critical"),
            message=_str(data.get("message")),
            monitor_id=_opt_str(monitor.get("id")),
            monitor_name=_opt_str(monitor.get("name")),
            rule_name=_opt_str(rule.get("name")),
            started_at=parse_datetime(data.get("started_at")),
            acknowledged_at=parse_datetime(data.get("acknowledged_at")),
            resolved_at=parse_datetime(data.get("resolved_at")),
            detected=_opt_str(root.get("detected")),
            reason=_incident_reason(data.get("reported_reason")),
            locations=_failing_locations(trigger),
            check_key=check[0],
            check_kind=check[1],
        )


# WatchFor's home rules (lib/homes/contract/rules.ts): a check's rule judges
# metrics['home.check.<key>.problem|gone']; the home's own, a missed
# heartbeat or reports that stopped.
_HOME_CHECK_METRIC = re.compile(
    r"""^(?:metrics\[(['"])home\.check\.([a-z0-9][a-z0-9_]{0,47})\.(problem|gone)\1\]"""
    r"""|home\.check\.([a-z0-9][a-z0-9_]{0,47})\.(problem|gone))$"""
)
_HOME_OWN_METRICS: Final = {
    "metrics['heartbeat.missed']": "liveness",
    "metrics['home.reports.stale']": "stale",
}


def home_check_of_metric(metric: object) -> tuple[str | None, str | None]:
    """(check key, kind) of a home rule's metric; (None, None) for any other."""
    text = metric.strip() if isinstance(metric, str) else ""
    if (own := _HOME_OWN_METRICS.get(text.replace('"', "'"))) is not None:
        return "alive", own
    if (m := _HOME_CHECK_METRIC.match(text)) is None:
        return None, None
    return (m.group(2) or m.group(4)), (m.group(3) or m.group(5))


def _failing_locations(trigger: Mapping[str, Any]) -> tuple[str, ...]:
    """The locations the opening check and its confirmations failed from."""
    names = [trigger.get("location_name")]
    confirmations = trigger.get("confirmations")
    if isinstance(confirmations, list):
        names.extend(_dict(c).get("location_name") for c in confirmations)
    return tuple(
        dict.fromkeys(
            name.strip()[:100]
            for name in names
            if isinstance(name, str) and name.strip()
        )
    )


def _incident_reason(reported: object) -> str | None:
    """Why the incident opened, in words: WatchFor's ``reported_reason`` only.

    WatchFor sends it as one cleaned line (at most 500 characters). The raw
    response body is never used for anything shown, spoken or given to an
    assistant (0.6.7): without the reason, callers say it in their own words.
    """
    if not isinstance(reported, str):
        return None
    text = " ".join(reported.split())
    return text[:500] or None


@dataclass(frozen=True, slots=True)
class MaintenanceWindow:
    """One maintenance window."""

    id: str
    name: str
    state: str
    starts_at: datetime | None
    duration_minutes: int
    monitor_ids: tuple[str, ...]
    monitor_tags: tuple[str, ...]
    description: str | None
    recurrence: str

    @classmethod
    def from_api(cls, raw: object) -> MaintenanceWindow:
        """Build from the API payload."""
        data = _dict(raw)
        return cls(
            id=_str(data.get("id")),
            name=_str(data.get("name")),
            state=_str(data.get("state"), "upcoming"),
            starts_at=parse_datetime(data.get("starts_at")),
            duration_minutes=_int(data.get("duration_minutes")),
            monitor_ids=_str_list(data.get("monitor_ids")),
            monitor_tags=_str_list(data.get("monitor_tags")),
            description=_opt_str(data.get("description")),
            recurrence=_str(data.get("recurrence"), "once"),
        )


@dataclass(frozen=True, slots=True)
class MonitorMetrics:
    """Per-monitor numbers from the Prometheus export (Pro plan and above)."""

    last_check_at: datetime | None = None
    last_check_success: bool | None = None
    last_check_duration_ms: int | None = None
    avg_duration_24h_ms: int | None = None
    uptime_24h: float | None = None
    uptime_7d: float | None = None
    uptime_30d: float | None = None
    ssl_expires_at: datetime | None = None
    domain_expires_at: datetime | None = None
    heartbeat_last_ping_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ExpiryInfo:
    """Certificate and domain expiry from a monitor's ``latest`` block.

    ``GET /monitors/{id}`` carries it for every plan: website and API
    monitors report the certificate their latest check saw
    (``cert_days_left``), SSL monitors the certificate itself, domain
    (RDAP) monitors the registration.
    """

    cert_days_left: int | None = None
    cert_expires_at: datetime | None = None
    domain_days_left: int | None = None
    domain_expires_at: datetime | None = None
    checked_at: datetime | None = None

    @classmethod
    def from_api(cls, raw: object) -> ExpiryInfo:
        """Build from a ``GET /monitors/{id}`` payload."""
        latest = _dict(_dict(raw).get("latest"))
        kind = latest.get("kind")

        def days(key: str) -> int | None:
            value = latest.get(key)
            return value if isinstance(value, int) else None

        checked_at = parse_datetime(latest.get("checked_at"))
        if kind == "ssl":
            return cls(
                cert_days_left=days("days_until_expiry"),
                cert_expires_at=parse_datetime(latest.get("not_after")),
                checked_at=checked_at,
            )
        if kind == "rdap":
            return cls(
                domain_days_left=days("days_until_expiry"),
                domain_expires_at=parse_datetime(latest.get("expires_at")),
                checked_at=checked_at,
            )
        return cls(cert_days_left=days("cert_days_left"), checked_at=checked_at)


@dataclass(frozen=True, slots=True)
class UptimeStats:
    """Result of ``GET /monitors/{id}/uptime`` (subset)."""

    uptime_pct: float | None
    avg_response_ms: float | None
    raw: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Home:
    """A home (one Home Assistant install) in WatchFor (``/homes``)."""

    id: str
    monitor_id: str
    state: str
    alive_seconds: int
    silence_seconds: int
    dashboard_url: str
    name: str = ""
    # Only in the answer to POST /homes.
    ping_url: str = ""
    created_at: datetime | None = None
    # POST /homes answered 201: that request made it (200: it existed).
    created: bool = False
    # What this server accepts beyond v3.1 ("host_resources", "check_pending",
    # "alert_route", …); None when the answer has no list (an older server).
    features: tuple[str, ...] | None = None
    # POST /homes only (one mode, 0.7): this install's old per-watch monitors
    # WatchFor removed with the new home, or paused while it waits for a
    # slot (removed once it has one). 0 when absent or unreadable.
    legacy_removed: int = 0
    legacy_paused: int = 0
    # 0.7: "up", "down" (unreachable) or "unknown", and how many of its checks
    # have a problem (``GET /homes``: other homes in the organization).
    status: str = "unknown"
    problems_count: int = 0

    @property
    def has_problems(self) -> bool:
        """Unreachable, or a check with a problem."""
        return self.status == "down" or self.problems_count > 0

    @classmethod
    def from_api(cls, data: object) -> Home:
        """Parse a Home object (tolerant: missing fields become defaults).

        What is kept in the entry is bounded: up to 32 feature names of the
        expected form (others are skipped) and counts up to 10,000.
        """
        row = _dict(data)
        features = row.get("features")
        return cls(
            legacy_removed=_count(row.get("legacy_removed")),
            legacy_paused=_count(row.get("legacy_paused")),
            features=_features(features) if isinstance(features, list) else None,
            id=_str(row.get("id")),
            monitor_id=_str(row.get("monitor_id")),
            state=_str(row.get("state"), "waiting_first_report"),
            alive_seconds=_int(row.get("alive_seconds"), 0),
            silence_seconds=_int(row.get("silence_seconds"), 0),
            dashboard_url=_str(row.get("dashboard_url")),
            name=_str(row.get("name")),
            ping_url=_str(row.get("ping_url")),
            created_at=parse_datetime(row.get("created_at")),
            status=_str(row.get("status"), "unknown"),
            problems_count=_int(row.get("problems_count"), 0),
        )


@dataclass(frozen=True, slots=True)
class HomeRecipient:
    """Who hears of a Safety problem (labels are masked by WatchFor)."""

    kind: str
    label: str


@dataclass(frozen=True, slots=True)
class HomeAlertRoute:
    """``GET /homes/{id}/alert-route``."""

    recipients: tuple[HomeRecipient, ...]
    nobody_told: bool

    @classmethod
    def from_api(cls, data: object) -> HomeAlertRoute:
        """Parse the answer."""
        row = _dict(data)
        recipients = row.get("recipients")
        return cls(
            recipients=tuple(
                HomeRecipient(_str(r.get("kind"), "other"), _str(r.get("label")))
                for r in (recipients if isinstance(recipients, list) else [])
                if isinstance(r, Mapping)
            ),
            nobody_told=bool(row.get("nobody_told")),
        )


# A row's or check's urgency in WatchFor (www lib/homes/contract/rules.ts
# HOME_URGENCIES); "off" is ``enabled: false``, never an urgency.
HOME_URGENCIES: Final = frozenset({"critical", "warning", "digest"})


@dataclass(frozen=True, slots=True)
class HomeAlerting:
    """``GET /homes/{id}/alerting``: the urgency WatchFor alerts with (0.7.1).

    Per row (``unreachable`` and each check group) and per check key, what
    applies (the check's own override, else its row's). An unknown urgency
    is left out: the group's default applies to it. ``*_enabled``: whether
    WatchFor alerts on it at all (only rows and checks that say so).
    """

    rows: Mapping[str, str] = field(default_factory=dict)
    checks: Mapping[str, str] = field(default_factory=dict)
    rows_enabled: Mapping[str, bool] = field(default_factory=dict)
    checks_enabled: Mapping[str, bool] = field(default_factory=dict)

    @classmethod
    def from_api(cls, data: object) -> HomeAlerting:
        """Parse the answer."""
        body = _dict(data)
        rows = body.get("rows")
        checks = body.get("checks")
        row_list = [_dict(row) for row in (rows if isinstance(rows, list) else [])]
        check_list = [
            _dict(check) for check in (checks if isinstance(checks, list) else [])
        ]
        return cls(
            rows={
                key: urgency
                for row in (rows if isinstance(rows, list) else [])
                if (key := _str(_dict(row).get("row_key")))
                and (urgency := _str(_dict(row).get("urgency"))) in HOME_URGENCIES
            },
            checks={
                key: urgency
                for check in (checks if isinstance(checks, list) else [])
                if (key := _str(_dict(check).get("key")))
                and (
                    urgency := _str(_dict(_dict(check).get("effective")).get("urgency"))
                )
                in HOME_URGENCIES
            },
            rows_enabled={
                key: enabled
                for row in row_list
                if (key := _str(row.get("row_key")))
                and isinstance(enabled := row.get("enabled"), bool)
            },
            checks_enabled={
                key: enabled
                for check in check_list
                if (key := _str(check.get("key")))
                and isinstance(
                    enabled := _dict(check.get("effective")).get("enabled"), bool
                )
            },
        )


@dataclass(frozen=True, slots=True)
class HomeTestResult:
    """One channel's outcome of a test alert."""

    channel_type: str
    channel_name: str
    ok: bool
    error: str | None

    @classmethod
    def many(cls, data: object) -> tuple[HomeTestResult, ...]:
        """Parse ``{"results": [...]}``."""
        rows = _dict(data).get("results")
        return tuple(
            cls(
                channel_type=_str(r.get("channel_type")),
                channel_name=_str(r.get("channel_name")),
                ok=bool(r.get("ok")),
                error=_opt_str(r.get("error")),
            )
            for r in (rows if isinstance(rows, list) else [])
            if isinstance(r, Mapping)
        )
