"""Polling coordinator: WatchFor → Home Assistant.

Request budget (the API allows 60 requests a minute per key, shared with
the user's other tools): one cheap ``GET /summary`` per poll; the monitor,
host and incident lists are fetched only when the summary changed or every
five minutes; the Prometheus numbers (Pro plan and above) every five
minutes. Steady state is about two requests a minute.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, override
from urllib.parse import urlsplit, urlunsplit

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import describe
from .api import (
    Host,
    Incident,
    MaintenanceWindow,
    Monitor,
    MonitorMetrics,
    Plan,
    Summary,
    WatchForAuthenticationError,
    WatchForClient,
    WatchForError,
    WatchForForbiddenError,
    WatchForRateLimitError,
)
from .const import (
    CONF_HEARTBEATS,
    CONF_MONITOR_SCOPE,
    CONF_MONITOR_TAGS,
    CONF_POLL_INTERVAL,
    CONF_SHOW_HOSTS,
    CONF_SHOW_MONITORS,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
    EVENT_INCIDENT,
    EVENT_TYPE_ACKNOWLEDGED,
    EVENT_TYPE_OPENED,
    EVENT_TYPE_RESOLVED,
    FULL_REFRESH_INTERVAL,
    LOGGER,
    MAINTENANCE_REFRESH_INTERVAL,
    MAX_HOST_DEVICES,
    MAX_MONITOR_DEVICES,
    METRICS_REFRESH_INTERVAL,
    SCOPE_ALL,
    SCOPE_NONE,
    SCOPE_TAGS,
    TAG_HOME_ASSISTANT,
)

if TYPE_CHECKING:
    from .runtime import WatchForRuntime

type WatchForConfigEntry = ConfigEntry[WatchForRuntime]

MAX_BACKOFF: timedelta = timedelta(minutes=15)


@dataclass(frozen=True, slots=True)
class IncidentEvent:
    """A change of an incident between two polls."""

    event_type: str
    incident: Incident


@dataclass(slots=True)
class WatchForData:
    """The latest snapshot (only one is kept in memory)."""

    summary: Summary
    monitors: dict[str, Monitor] = field(default_factory=dict)
    problem_monitors: dict[str, Monitor] = field(default_factory=dict)
    hosts: dict[str, Host] = field(default_factory=dict)
    incidents: dict[int, Incident] = field(default_factory=dict)
    metrics: dict[str, MonitorMetrics] = field(default_factory=dict)
    maintenance: tuple[MaintenanceWindow, ...] = ()
    monitors_in_scope_total: int = 0
    monitors_truncated: bool = False
    updated_at: datetime = field(default_factory=dt_util.utcnow, compare=False)
    events: tuple[IncidentEvent, ...] = field(default=(), compare=False)


class WatchForCoordinator(DataUpdateCoordinator[WatchForData]):
    """Fetch WatchFor state with a small, adaptive request budget."""

    config_entry: WatchForConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: WatchForConfigEntry,
        client: WatchForClient,
        *,
        want_metrics: bool = True,
        want_maintenance: bool = True,
    ) -> None:
        """Initialize the coordinator."""
        interval = int(entry.options.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL))
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(seconds=interval),
            always_update=False,
        )
        self.client = client
        self._base_interval = timedelta(seconds=interval)
        self._want_metrics = want_metrics
        self._want_maintenance = want_maintenance
        self.plan: Plan | None = None
        self._last_full: datetime | None = None
        self._last_metrics: datetime | None = None
        self._last_maintenance: datetime | None = None
        self._fingerprint: tuple[int, ...] | None = None
        self._failures = 0
        self.known_monitor_ids: set[str] = set()
        self.known_host_ids: set[str] = set()
        self.devices_held = False

    @callback
    def async_hold_new_devices(self, seconds: float) -> None:
        """Add monitor and host devices only after ``seconds``."""
        self.devices_held = True

        @callback
        def release(_now: datetime) -> None:
            self.devices_held = False
            self.async_update_listeners()

        self.config_entry.async_on_unload(async_call_later(self.hass, seconds, release))

    @property
    def own_monitor_ids(self) -> set[str]:
        """Heartbeat monitors this Home Assistant created (its watches).

        They already appear as watch sensors on the organization device, so
        they don't get a monitor device of their own.
        """
        refs = self.config_entry.data.get(CONF_HEARTBEATS) or {}
        return {
            str(ref["monitor_id"])
            for ref in refs.values()
            if isinstance(ref, Mapping) and ref.get("monitor_id")
        }

    @callback
    def seed_known_devices(self) -> None:
        """Remember devices from earlier runs so stale ones get removed."""
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(
            registry, self.config_entry.entry_id
        ):
            for domain, identifier in device.identifiers:
                if domain != DOMAIN:
                    continue
                if identifier.startswith("monitor_"):
                    self.known_monitor_ids.add(identifier.removeprefix("monitor_"))
                elif identifier.startswith("host_"):
                    self.known_host_ids.add(identifier.removeprefix("host_"))

    # ------------------------------------------------------------- options

    @property
    def show_monitors(self) -> bool:
        """Whether monitors become devices in Home Assistant."""
        return bool(self.config_entry.options.get(CONF_SHOW_MONITORS, True)) and (
            self.monitor_scope != SCOPE_NONE
        )

    @property
    def show_hosts(self) -> bool:
        """Whether hosts become devices in Home Assistant."""
        return bool(self.config_entry.options.get(CONF_SHOW_HOSTS, True)) and bool(
            self.config_entry.options.get(CONF_SHOW_MONITORS, True)
        )

    @property
    def monitor_scope(self) -> str:
        """Which monitors become devices: all, tagged or none."""
        return str(self.config_entry.options.get(CONF_MONITOR_SCOPE, SCOPE_ALL))

    @property
    def monitor_tags(self) -> list[str]:
        """Tags that select monitors when the scope is ``tags``."""
        tags = self.config_entry.options.get(CONF_MONITOR_TAGS) or [TAG_HOME_ASSISTANT]
        return [str(tag) for tag in tags]

    async def async_request_full_refresh(self, *, maintenance: bool = False) -> None:
        """Refresh everything soon (after an action changed something)."""
        self._last_full = None
        if maintenance:
            self._last_maintenance = None
        await self.async_request_refresh()

    # -------------------------------------------------------------- update

    @override
    async def _async_update_data(self) -> WatchForData:
        try:
            data = await self._fetch()
        except WatchForAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="auth_failed"
            ) from err
        except WatchForRateLimitError as err:
            self._backoff()
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="rate_limited",
                retry_after=err.retry_after,
            ) from err
        except WatchForError as err:
            self._backoff()
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": err.message[:200]},
            ) from err
        if self._failures:
            self._failures = 0
            self.update_interval = self._base_interval
        return data

    def _backoff(self) -> None:
        self._failures += 1
        factor = 2 ** min(self._failures, 4)
        self.update_interval = min(self._base_interval * factor, MAX_BACKOFF)

    async def _fetch(self) -> WatchForData:
        now = dt_util.utcnow()
        previous = self.data
        summary = await self.client.get_summary()
        if self.plan is None:
            try:
                self.plan = await self.client.get_plan()
            except WatchForForbiddenError:
                self.plan = None

        fingerprint = summary.fingerprint
        need_full = (
            previous is None
            or fingerprint != self._fingerprint
            or self._last_full is None
            or now - self._last_full >= FULL_REFRESH_INTERVAL
        )
        self._fingerprint = fingerprint

        if not need_full and previous is not None:
            data = WatchForData(
                summary=summary,
                monitors=previous.monitors,
                problem_monitors=previous.problem_monitors,
                hosts=previous.hosts,
                incidents=previous.incidents,
                metrics=previous.metrics,
                maintenance=previous.maintenance,
                monitors_in_scope_total=previous.monitors_in_scope_total,
                monitors_truncated=previous.monitors_truncated,
            )
            await self._maybe_refresh_extras(data, now, force=False)
            return data

        self._last_full = now
        monitors, problems, in_scope_total, truncated = await self._fetch_monitors(
            summary
        )
        hosts: dict[str, Host] = {}
        if self.show_hosts and summary.hosts_total > 0:
            host_list = await self.client.list_hosts(max_items=MAX_HOST_DEVICES)
            hosts = {host.id: host for host in host_list}

        incidents: dict[int, Incident] = {}
        if summary.open_incidents > 0:
            for status in ("firing", "acknowledged"):
                for incident in await self.client.list_incidents(
                    status=status, max_items=1000
                ):
                    incidents[incident.id] = incident

        data = WatchForData(
            summary=summary,
            monitors=monitors,
            problem_monitors=problems,
            hosts=hosts,
            incidents=incidents,
            metrics=previous.metrics if previous else {},
            maintenance=previous.maintenance if previous else (),
            monitors_in_scope_total=in_scope_total,
            monitors_truncated=truncated,
        )
        await self._maybe_refresh_extras(data, now, force=previous is None)
        if previous is not None:
            data.events = tuple(_diff_incidents(previous.incidents, incidents))
            self._fire_events(data.events)
        self._update_scope_issue(in_scope_total, truncated)
        own = self.own_monitor_ids
        self._remove_stale_devices(
            {key: value for key, value in monitors.items() if key not in own}, hosts
        )
        return data

    async def _fetch_monitors(
        self, summary: Summary
    ) -> tuple[dict[str, Monitor], dict[str, Monitor], int, bool]:
        """Return (monitors in scope, problems outside scope, total, truncated)."""
        in_scope: list[Monitor] = []
        if self.show_monitors and summary.monitors_total > 0:
            if self.monitor_scope == SCOPE_TAGS:
                seen: dict[str, Monitor] = {}
                for tag in self.monitor_tags:
                    for monitor in await self.client.list_monitors(
                        tag=tag, max_items=MAX_MONITOR_DEVICES + 1
                    ):
                        seen.setdefault(monitor.id, monitor)
                in_scope = list(seen.values())
            else:
                in_scope = await self.client.list_monitors(
                    max_items=MAX_MONITOR_DEVICES + 1
                )
        total = (
            summary.monitors_total
            if self.monitor_scope == SCOPE_ALL and self.show_monitors
            else len(in_scope)
        )
        in_scope = [public_monitor(monitor) for monitor in in_scope]
        truncated = len(in_scope) > MAX_MONITOR_DEVICES
        in_scope.sort(key=lambda monitor: (monitor.name.casefold(), monitor.id))
        in_scope = in_scope[:MAX_MONITOR_DEVICES]
        monitors = {monitor.id: monitor for monitor in in_scope}

        problems: dict[str, Monitor] = {}
        not_ok = summary.monitors_down + summary.monitors_degraded
        if not_ok and (truncated or self.monitor_scope != SCOPE_ALL):
            for status in ("down", "degraded"):
                for monitor in await self.client.list_monitors(
                    status=status, max_items=50
                ):
                    if monitor.id not in monitors:
                        problems[monitor.id] = public_monitor(monitor)
        return monitors, problems, total, truncated

    async def _maybe_refresh_extras(
        self, data: WatchForData, now: datetime, *, force: bool
    ) -> None:
        plan = self.plan
        if (
            self._want_metrics
            and data.monitors
            and plan is not None
            and plan.allow_prometheus_metrics
            and (
                force
                or self._last_metrics is None
                or now - self._last_metrics >= METRICS_REFRESH_INTERVAL
            )
        ):
            self._last_metrics = now
            try:
                tags = self.monitor_tags if self.monitor_scope == SCOPE_TAGS else None
                metrics = await self.client.get_monitor_metrics(tags=tags)
                data.metrics = {
                    key: value for key, value in metrics.items() if key in data.monitors
                }
            except WatchForForbiddenError:
                self._want_metrics = False
        if self._want_maintenance and (
            force
            or self._last_maintenance is None
            or now - self._last_maintenance >= MAINTENANCE_REFRESH_INTERVAL
            or (
                self.data is not None
                and data.summary.open_maintenance_windows
                != self.data.summary.open_maintenance_windows
            )
        ):
            self._last_maintenance = now
            try:
                windows = await self.client.list_maintenance_windows(max_items=50)
            except WatchForForbiddenError:
                self._want_maintenance = False
            else:
                data.maintenance = tuple(windows)

    @callback
    def _fire_events(self, events: tuple[IncidentEvent, ...]) -> None:
        for event in events:
            incident = event.incident
            self.hass.bus.async_fire(
                EVENT_INCIDENT,
                incident_event_data(self.hass, self.config_entry, self.client, event),
            )
            LOGGER.debug("Incident %s: %s", incident.id, event.event_type)

    @callback
    def _update_scope_issue(self, total: int, truncated: bool) -> None:
        issue_id = f"too_many_monitors_{self.config_entry.entry_id}"
        if truncated:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="too_many_monitors",
                translation_placeholders={
                    "limit": str(MAX_MONITOR_DEVICES),
                    "total": str(total),
                    "organization": self.config_entry.title,
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    @callback
    def _remove_stale_devices(
        self, monitors: Mapping[str, Monitor], hosts: Mapping[str, Host]
    ) -> None:
        """Remove devices of monitors/hosts that are gone or out of scope."""
        stale_monitors = self.known_monitor_ids - monitors.keys()
        stale_hosts = self.known_host_ids - hosts.keys()
        if not stale_monitors and not stale_hosts:
            return
        registry = dr.async_get(self.hass)
        for identifier in [f"monitor_{m}" for m in stale_monitors] + [
            f"host_{h}" for h in stale_hosts
        ]:
            if device := registry.async_get_device_by_identifier(
                (DOMAIN, identifier), self.config_entry.entry_id
            ):
                registry.async_remove_device(device.id)
        self.known_monitor_ids -= stale_monitors
        self.known_host_ids -= stale_hosts


def public_monitor(monitor: Monitor) -> Monitor:
    """Drop secrets before a monitor reaches entities, the card or Assist.

    A heartbeat monitor's target is its ping path (/p/<token>) and ping_url the
    full ping URL: anyone holding them can ping it. Other targets lose any
    user:password@, query string and fragment (they can carry tokens). Any
    logged-in Home Assistant user can read the card payload.
    """
    if (
        monitor.type == "heartbeat"
        or monitor.target.startswith("/p/")
        or monitor.ping_url
    ):
        return replace(monitor, target="", ping_url=None)
    clean = scrub_target(monitor.target)
    return monitor if clean == monitor.target else replace(monitor, target=clean)


def scrub_target(target: str) -> str:
    """Remove credentials, query string and fragment from a URL-like target."""
    if "://" not in target:
        return target.split("?", 1)[0].split("#", 1)[0].rpartition("@")[2]
    parts = urlsplit(target)
    host = parts.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    netloc = f"{host}:{parts.port}" if parts.port else host
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def _diff_incidents(
    old: Mapping[int, Incident], new: Mapping[int, Incident]
) -> list[IncidentEvent]:
    events: list[IncidentEvent] = []
    for incident_id, incident in new.items():
        before = old.get(incident_id)
        if before is None:
            events.append(IncidentEvent(EVENT_TYPE_OPENED, incident))
            if incident.status == "acknowledged":
                events.append(IncidentEvent(EVENT_TYPE_ACKNOWLEDGED, incident))
        elif before.status == "firing" and incident.status == "acknowledged":
            events.append(IncidentEvent(EVENT_TYPE_ACKNOWLEDGED, incident))
    for incident_id, incident in old.items():
        if incident_id not in new:
            resolved = Incident(
                id=incident.id,
                status="resolved",
                severity=incident.severity,
                message=incident.message,
                monitor_id=incident.monitor_id,
                monitor_name=incident.monitor_name,
                rule_name=incident.rule_name,
                started_at=incident.started_at,
                acknowledged_at=incident.acknowledged_at,
                resolved_at=dt_util.utcnow(),
                detected=incident.detected,
                reason=incident.reason,
            )
            events.append(IncidentEvent(EVENT_TYPE_RESOLVED, resolved))
    return events


def incident_event_data(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    client: WatchForClient,
    event: IncidentEvent,
) -> dict[str, Any]:
    """Return the bus event payload for an incident change."""
    incident = event.incident
    return {
        "config_entry_id": entry.entry_id,
        "organization_id": client.organization_id or entry.unique_id,
        "type": event.event_type,
        "status": incident.status,
        "incident_id": incident.id,
        "monitor_id": incident.monitor_id,
        "monitor_name": incident.monitor_name,
        "title": describe.incident_title(describe.language(hass), incident),
        "message": incident.message,
        "detected": incident.reason or incident.detected,
        "reason": incident.reason,
        "severity": incident.severity,
        "started_at": incident.started_at.isoformat() if incident.started_at else None,
        "url": client.dashboard_url(f"/incidents/{incident.id}"),
    }
