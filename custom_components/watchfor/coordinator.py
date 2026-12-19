"""Polling coordinator: WatchFor → Home Assistant.

Request budget (the API allows 60 requests a minute per key, shared with
the user's other tools): one cheap ``GET /summary`` per poll; the monitor,
host and incident lists are fetched only when the summary changed or every
five minutes; the Prometheus numbers (Pro plan and above) every five
minutes. Steady state is about two requests a minute.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
import re
from typing import TYPE_CHECKING, Any, Final, override
from urllib.parse import urlsplit, urlunsplit

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import describe
from .api import (
    ExpiryInfo,
    HomeAlerting,
    Host,
    Incident,
    MaintenanceWindow,
    Monitor,
    MonitorMetrics,
    Plan,
    Summary,
    WatchForAuthenticationError,
    WatchForClient,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    WatchForServerError,
)
from .const import (
    CONF_HOME,
    CONF_MONITOR_SCOPE,
    CONF_MONITOR_TAGS,
    CONF_OUTSIDE_MONITORS,
    CONF_POLL_INTERVAL,
    CONF_SHOW_HOSTS,
    CONF_SHOW_MONITORS,
    DEFAULT_POLL_INTERVAL,
    DETAIL_FETCHES_PER_POLL,
    DETAIL_REFRESH_INTERVAL,
    DOMAIN,
    EVENT_INCIDENT,
    EVENT_TYPE_ACKNOWLEDGED,
    EVENT_TYPE_OPENED,
    EVENT_TYPE_RESOLVED,
    FULL_REFRESH_INTERVAL,
    HOME_ALERTING_FORCE_GAP,
    HOME_ALERTING_REFRESH,
    HOME_ALERTING_TIMEOUT,
    LOGGER,
    MAINTENANCE_REFRESH_INTERVAL,
    MAX_HOST_DEVICES,
    MAX_MONITOR_DEVICES,
    METRICS_REFRESH_INTERVAL,
    PLAN_REFRESH,
    SCOPE_ALL,
    SCOPE_NONE,
    SCOPE_TAGS,
    SIGNAL_PLAN_UPDATED,
    SIGNAL_STATUS_UPDATED,
    TAG_HOME_ASSISTANT,
    legacy_monitor_ids,
    markdown_text,
)
from .other_homes import (
    HOMES_REFUSED_RETRY,
    MONITOR_TYPE_HOME,
    OtherHomes,
    is_other_home,
    other_homes_from,
    own_home_monitor,
    refused,
    sensors_gone,
    with_home_monitors,
    without_incidents,
)
from .quiet import carry_key, is_quiet, take_carry
from .report import CAUSE_SENSORS_GONE

if TYPE_CHECKING:
    from .runtime import WatchForRuntime

type WatchForConfigEntry = ConfigEntry[WatchForRuntime]

MAX_BACKOFF: timedelta = timedelta(minutes=15)
ISSUE_METRICS = "metrics_unavailable"
# A short WatchFor outage is no news: Repairs after this many failed reads in
# a row (5 minutes apart).
METRICS_FAILURES_BEFORE_ISSUE = 3
# 0.7.1 review: the home's urgencies as last read, over a quiet reload (an
# options save), so WatchFor not answering right after it keeps the colours.
DATA_ALERTING_CARRY: Final = carry_key("alerting_carry")


# Monitor types whose own page reports an expiry: website/API monitors the
# certificate their latest check saw (https only), SSL monitors the
# certificate, domain (RDAP) monitors the registration.
CERT_TYPES: frozenset[str] = frozenset({"http", "api", "ssl"})
DOMAIN_TYPES: frozenset[str] = frozenset({"rdap"})


def has_certificate(monitor: Monitor) -> bool:
    """Return True when the monitor reports a certificate expiry."""
    if monitor.type == "ssl":
        return True
    return monitor.type in CERT_TYPES and monitor.target.casefold().startswith(
        "https://"
    )


def has_domain_expiry(monitor: Monitor) -> bool:
    """Return True for domain-registration (RDAP) monitors."""
    return monitor.type in DOMAIN_TYPES


# The tag every Home Assistant install puts on the monitors it made ("ha-"
# and 8 hex of its instance id's sha256).
INSTANCE_TAG_RE: Final = re.compile(r"ha-[0-9a-f]{8}")
# A home's open incidents read at every poll (per status, all of them).
HOME_INCIDENTS_READ: Final = 1000
OPEN_STATUSES: Final = ("firing", "acknowledged")


@dataclass(frozen=True, slots=True)
class Expiry:
    """Days left and expiry time of a monitor's certificate and domain."""

    cert_days_left: int | None = None
    cert_expires_at: datetime | None = None
    domain_days_left: int | None = None
    domain_expires_at: datetime | None = None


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
    expiry: dict[str, ExpiryInfo] = field(default_factory=dict)
    # Monitors whose certificate/domain expiry hasn't been read yet (fills in over the first polls).
    expiry_pending: int = 0
    maintenance: tuple[MaintenanceWindow, ...] = ()
    monitors_in_scope_total: int = 0
    monitors_truncated: bool = False
    updated_at: datetime = field(default_factory=dt_util.utcnow, compare=False)
    events: tuple[IncidentEvent, ...] = field(default=(), compare=False)
    # 0.7: the organization's other homes (None: not known), and their open
    # incidents, left out of everything above (``summary`` counts included).
    other_homes: OtherHomes | None = None
    other_incidents: tuple[Incident, ...] = ()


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
        # The latest incident seen resolving, per monitor (since start).
        self.last_resolved: dict[str, Incident] = {}
        # Told about every incident that resolves (the dashboard remembers it).
        self.on_resolved: Callable[[Incident], None] | None = None
        self._base_interval = timedelta(seconds=interval)
        self._want_metrics = want_metrics
        self._want_maintenance = want_maintenance
        self.plan: Plan | None = None
        self._plan_read_at: datetime | None = None
        self._last_full: datetime | None = None
        self._last_metrics: datetime | None = None
        # Metrics reads that failed in a row (a Repairs note after a few).
        self._metrics_failures = 0
        self._last_maintenance: datetime | None = None
        self._fingerprint: tuple[int, ...] | None = None
        # 0.7: GET /homes answered 403/404: not asked again before then.
        self._homes_refused_until: datetime | None = None
        self._failures = 0
        self.known_monitor_ids: set[str] = set()
        self.known_host_ids: set[str] = set()
        # 0.7: the monitors per watch Home Assistant installs made (0.1–0.6)
        # as last read, and their open incidents (never shown).
        self.legacy: tuple[Monitor, ...] = ()
        self.legacy_incidents: tuple[Incident, ...] = ()
        # The homes list was read at the last full read (else other homes'
        # monitors are looked up when an incident's monitor isn't known).
        self._homes_read = False
        self.devices_held = False
        self._expiry_cache: dict[str, tuple[datetime, ExpiryInfo]] = {}
        # 0.7.1: the urgency WatchFor alerts this home's checks with, as last
        # read (None: never read, or not readable; the card then colours by
        # the groups' defaults). An error keeps the last copy, and so does a
        # quiet reload.
        self.home_alerting: HomeAlerting | None = take_carry(
            hass, DATA_ALERTING_CARRY, entry.entry_id
        )
        self._alerting_read_at: datetime | None = None
        self._alerting_refused_until: datetime | None = None
        # The read in flight (beside the poll, one at a time).
        self._alerting_task: asyncio.Task[None] | None = None

    @callback
    def async_hand_over(self) -> None:
        """Unloaded in a quiet reload: the next run starts from this copy."""
        if self.home_alerting is not None and is_quiet(
            self.hass, self.config_entry.entry_id
        ):
            self.hass.data.setdefault(DATA_ALERTING_CARRY, {})[
                self.config_entry.entry_id
            ] = self.home_alerting

    @callback
    def async_hold_new_devices(self, seconds: float) -> None:
        """Add monitor and host devices only after ``seconds``."""
        self.devices_held = True

        @callback
        def release(_now: datetime) -> None:
            self.devices_held = False
            self.async_update_listeners()

        self.config_entry.async_on_unload(async_call_later(self.hass, seconds, release))

    @callback
    def set_poll_interval(self, seconds: int) -> None:
        """A new polling interval, in place (no reload: nothing else changes)."""
        self._base_interval = timedelta(seconds=seconds)
        if not self._failures:
            self.update_interval = self._base_interval

    @property
    def own_monitor_ids(self) -> set[str]:
        """The home's own monitor and this install's old per-watch monitors.

        The home's watches already appear as sensors on the organization
        device, so it doesn't get a monitor device of its own. The monitors
        per watch from 0.5/0.6 (until WatchFor removes them, or for good
        where Homes isn't available) are never a device, an entity, a
        Monitors tile, a count or an event.
        """
        home = own_home_monitor(self.config_entry.data)
        return self.legacy_ids | {home} if home else self.legacy_ids

    @property
    def legacy_ids(self) -> set[str]:
        """Ids of this install's old per-watch monitors: as read, and 0.6's refs.

        The refs (kept for a downgrade) name them even when monitors aren't
        read (hidden, or scoped by tag) and after WatchFor deleted one whose
        incident is still open. Never the home's own monitor.
        """
        return {m.id for m in self.legacy} | self._legacy_refs()

    def _legacy_refs(self) -> set[str]:
        return set(legacy_monitor_ids(self.config_entry.data))

    def is_legacy(self, monitor: Monitor) -> bool:
        """A monitor per watch some Home Assistant made, or 0.6's refs name.

        A heartbeat tagged with an install's ``ha-<8 hex>``: this install's
        old monitors per watch and every other install's belong to a Home
        Assistant. They never become a device, entity, switch, tile, count,
        incident or event here, so nobody pauses another install's monitors
        from this one. Outside checks (an install's HTTPS and certificate
        checks) are plain monitors. A heartbeat the person tagged
        ``home-assistant`` themselves (no ``ha-`` tag) stays theirs. Never
        the home's own monitor (a 0.6 home waiting for a slot keeps its
        tagged "online" heartbeat as the home's) nor this entry's own outside
        checks.
        """
        data = self.config_entry.data
        if monitor.id == own_home_monitor(data) or monitor.id in (
            data.get(CONF_OUTSIDE_MONITORS) or ()
        ):
            return False
        return monitor.id in self._legacy_refs() or (
            monitor.type == "heartbeat"
            and any(INSTANCE_TAG_RE.fullmatch(tag) for tag in monitor.tags)
        )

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
            # This install's old per-watch monitors count nowhere (0.7).
            data.summary = without_monitors(data.summary, self.legacy)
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
        if self._plan_read_at is None or now - self._plan_read_at >= PLAN_REFRESH:
            # Read now and then (plans change); never a reason to fail.
            self._plan_read_at = now
            before = self.plan
            try:
                self.plan = await self.client.get_plan()
            except WatchForForbiddenError:
                self.plan = None
            except WatchForError as err:
                LOGGER.debug("Plan not read, keeping the last one: %s", err)
            if self.plan != before:
                # Monitor data may be unchanged (no listener runs): say so.
                async_dispatcher_send(
                    self.hass, SIGNAL_PLAN_UPDATED.format(self.config_entry.entry_id)
                )

        fingerprint = summary.fingerprint
        need_full = (
            previous is None
            or fingerprint != self._fingerprint
            or self._last_full is None
            or now - self._last_full >= FULL_REFRESH_INTERVAL
        )
        self._fingerprint = fingerprint

        if not need_full and previous is not None:
            # WatchFor's summary leaves a home's incidents out (the
            # fingerprint never changes for them): the home's are read at
            # every poll.
            incidents = await self._with_home_incidents(previous.incidents)
            data = WatchForData(
                summary=self._open_counts(
                    summary, previous.other_incidents, incidents, now
                ),
                monitors=previous.monitors,
                problem_monitors=previous.problem_monitors,
                hosts=previous.hosts,
                incidents=incidents,
                metrics=previous.metrics,
                expiry=previous.expiry,
                expiry_pending=previous.expiry_pending,
                maintenance=previous.maintenance,
                monitors_in_scope_total=previous.monitors_in_scope_total,
                monitors_truncated=previous.monitors_truncated,
                other_homes=previous.other_homes,
                other_incidents=previous.other_incidents,
            )
            await self._maybe_refresh_extras(data, now, force=False)
            await self._maybe_refresh_expiry(data, now)
            if incidents is not previous.incidents:
                data.events = tuple(_diff_incidents(previous.incidents, incidents))
                self._fire_events(data.events)
            self._maybe_read_alerting(now, force=self._home_event(data.events))
            return data

        self._last_full = now
        monitors, problems, in_scope_total, truncated = await self._fetch_monitors(
            summary
        )
        monitors, problems, in_scope_total = self._without_legacy(
            monitors, problems, in_scope_total
        )
        hosts: dict[str, Host] = {}
        if self.show_hosts and summary.hosts_total > 0:
            host_list = await self.client.list_hosts(max_items=MAX_HOST_DEVICES)
            hosts = {host.id: host for host in host_list}

        # Always read: the summary never counts a home's incidents (a home's
        # Water leak would never show, nor be acknowledged from here).
        incidents = {}
        for status in OPEN_STATUSES:
            for incident in await self.client.list_incidents(
                status=status, max_items=1000
            ):
                incidents[incident.id] = incident
        legacy_ids = self.legacy_ids
        self.legacy_incidents = tuple(
            i for i in incidents.values() if i.monitor_id in legacy_ids
        )
        incidents = {
            k: i for k, i in incidents.items() if i.monitor_id not in legacy_ids
        }

        # 0.7: another home's monitors and incidents are not this one's: the
        # homes list, and any "home" monitor the server lists that isn't ours.
        home_monitor = own_home_monitor(self.config_entry.data)
        listed = (*monitors.values(), *problems.values())
        others = with_home_monitors(
            await self._read_other_homes(previous, now), listed, home_monitor
        )
        known = {home_monitor, *(m.id for m in listed)}
        if others is not None:
            known |= others.monitor_ids
        if not self._homes_read and any(
            i.monitor_id not in known for i in incidents.values()
        ):
            # The homes list not read and an incident's monitor not listed (a
            # tag scope, hidden monitors): the organization's home monitors.
            others = with_home_monitors(
                others, await self._home_monitors(), home_monitor
            )

        def theirs(item: Monitor | Incident) -> bool:
            return is_other_home(item, others, home_monitor)

        dropped = tuple(i for i in incidents.values() if theirs(i))
        own_incidents = {k: i for k, i in incidents.items() if not theirs(i)}
        data = WatchForData(
            summary=self._open_counts(summary, dropped, own_incidents, now),
            monitors={k: m for k, m in monitors.items() if not theirs(m)},
            problem_monitors={k: m for k, m in problems.items() if not theirs(m)},
            hosts=hosts,
            incidents=own_incidents,
            metrics=previous.metrics if previous else {},
            maintenance=previous.maintenance if previous else (),
            monitors_in_scope_total=in_scope_total,
            monitors_truncated=truncated,
            other_homes=others,
            other_incidents=dropped,
        )
        await self._maybe_refresh_extras(data, now, force=previous is None)
        await self._maybe_refresh_expiry(data, now)
        if previous is not None:
            # Never news about another home: not when it shows up as one (the
            # homes list read again) nor when it stops being one (not readable).
            was_theirs = {i.id for i in previous.other_incidents}

            def mine(listed: Mapping[int, Incident]) -> dict[int, Incident]:
                return {
                    k: i
                    for k, i in listed.items()
                    if not theirs(i) and k not in was_theirs
                }

            data.events = tuple(
                _diff_incidents(mine(previous.incidents), mine(data.incidents))
            )
            self._fire_events(data.events)
        self._maybe_read_alerting(now, force=self._home_event(data.events))
        self._update_scope_issue(in_scope_total, truncated)
        own = self.own_monitor_ids
        shown = {key: value for key, value in data.monitors.items() if key not in own}
        self._remove_stale_devices(shown, hosts)
        self._sync_device_names(shown, hosts)
        return data

    def _home_event(self, events: Iterable[IncidentEvent]) -> bool:
        """An incident of this home opened, acknowledged or resolved.

        This home's are on its own monitor: the home itself and each of its
        checks (by ``check_key``). Never another home's nor a monitor's: a
        check key alone ("device_health") is every home's.
        """
        home = own_home_monitor(self.config_entry.data)
        return bool(home) and any(e.incident.monitor_id == home for e in events)

    @callback
    def _maybe_read_alerting(self, now: datetime, *, force: bool) -> None:
        """The urgency WatchFor alerts this home's checks with (0.7.1).

        Read at setup, every few minutes and right after an incident event
        of this home (at most once a minute); an urgency changed in WatchFor
        then colours the card without waiting for an incident. Beside the
        poll, never holding it (0.7.1 review: a 503 held the poll through the
        client's retries for minutes, just when an incident opened): one read
        at a time, one attempt, ``HOME_ALERTING_TIMEOUT`` at most.
        """
        home = self.config_entry.data.get(CONF_HOME)
        home_id = str(home.get("id") or "") if isinstance(home, Mapping) else ""
        if not home_id or (
            self._alerting_refused_until is not None
            and now < self._alerting_refused_until
        ):
            return
        if self._alerting_task is not None and not self._alerting_task.done():
            return
        if self._alerting_read_at is not None and now - self._alerting_read_at < (
            HOME_ALERTING_FORCE_GAP if force else HOME_ALERTING_REFRESH
        ):
            return
        self._alerting_read_at = now
        self._alerting_task = self.config_entry.async_create_background_task(
            self.hass,
            self._read_alerting(home_id, now),
            f"{DOMAIN} home alerting",
        )

    async def _read_alerting(self, home_id: str, now: datetime) -> None:
        """Read it once; a new copy goes to the card at once.

        Never a reason to fail anything: an error or no answer in time keeps
        the last copy. 403/404 (a key without the scope, the home gone):
        nothing to colour by, so the groups' defaults, and not asked for an
        hour.
        """
        try:
            async with asyncio.timeout(HOME_ALERTING_TIMEOUT.total_seconds()):
                alerting: HomeAlerting | None = await self.client.get_home_alerting(
                    home_id, retry=False
                )
        except WatchForForbiddenError, WatchForNotFoundError:
            self._alerting_refused_until = now + HOMES_REFUSED_RETRY
            alerting = None
        except (WatchForError, TimeoutError) as err:
            LOGGER.debug(
                "Home alerting not read, keeping the last copy: %s",
                err if isinstance(err, WatchForError) else "no answer in time",
            )
            return
        else:
            self._alerting_refused_until = None
        if alerting != self.home_alerting:
            self.home_alerting = alerting
            # The card's colours follow at once (monitor data may be unchanged).
            async_dispatcher_send(self.hass, SIGNAL_STATUS_UPDATED)

    async def _home_monitors(self) -> list[Monitor]:
        """Every "home" monitor of the organization (none when not readable)."""
        try:
            return await self.client.list_monitors(
                monitor_type=MONITOR_TYPE_HOME, max_items=MAX_MONITOR_DEVICES
            )
        except WatchForAuthenticationError:
            raise
        except WatchForError as err:
            LOGGER.debug("Home monitors not read: %s", err)
            return []

    async def async_read_home_incidents(self) -> dict[int, Incident]:
        """Read the home's open incidents now (one opened since the last poll)."""
        return await self._with_home_incidents({})

    async def _with_home_incidents(
        self, incidents: dict[int, Incident]
    ) -> dict[int, Incident]:
        """The open incidents with the home's read again (two requests).

        The home monitor's firing and acknowledged incidents, each listed in
        full (never the newest of any status, which an old open incident
        falls out of): one that is in neither list is closed. The same dict
        when there is no home or they can't be read now.
        """
        home_monitor = own_home_monitor(self.config_entry.data)
        if not home_monitor:
            return incidents
        listed: list[Incident] = []
        try:
            for status in OPEN_STATUSES:
                listed += await self.client.list_incidents(
                    monitor_id=home_monitor,
                    status=status,
                    max_items=HOME_INCIDENTS_READ,
                )
        except WatchForAuthenticationError:
            raise
        except WatchForError as err:
            LOGGER.debug("Home incidents not read, keeping the last: %s", err)
            return incidents
        fresh = {
            i.id: i
            for i in listed
            if i.monitor_id == home_monitor and i.status in OPEN_STATUSES
        }
        kept = {k: i for k, i in incidents.items() if i.monitor_id != home_monitor}
        merged = {**kept, **fresh}
        return incidents if merged == incidents else merged

    def _open_counts(
        self,
        summary: Summary,
        dropped: Iterable[Incident],
        incidents: Mapping[int, Incident],
        now: datetime,
    ) -> Summary:
        """Open-incident counts: the summary's, or the listed ones when higher.

        The summary leaves out other homes' incidents (taken off here) and
        this install's old monitors' (also off), and never counts a home's
        own: what is listed, this home's included, is never counted below.
        """
        summary = without_incidents(
            without_incidents(summary, dropped, now), self.legacy_incidents, now
        )
        firing = [i for i in incidents.values() if i.status == "firing"]
        acknowledged = sum(1 for i in incidents.values() if i.status == "acknowledged")
        recent = sum(
            1
            for i in incidents.values()
            if i.started_at is not None and now - i.started_at < timedelta(hours=24)
        )
        return replace(
            summary,
            incidents_firing=max(summary.incidents_firing, len(firing)),
            incidents_firing_critical=max(
                summary.incidents_firing_critical,
                sum(1 for i in firing if i.severity == "critical"),
            ),
            incidents_firing_warning=max(
                summary.incidents_firing_warning,
                sum(1 for i in firing if i.severity == "warning"),
            ),
            incidents_acknowledged=max(summary.incidents_acknowledged, acknowledged),
            incidents_started_24h=max(summary.incidents_started_24h, recent),
        )

    def _without_legacy(
        self, monitors: dict[str, Monitor], problems: dict[str, Monitor], total: int
    ) -> tuple[dict[str, Monitor], dict[str, Monitor], int]:
        """Leave out this install's old per-watch monitors (remembered)."""
        self.legacy = tuple(
            m for m in {**problems, **monitors}.values() if self.is_legacy(m)
        )
        if not self.legacy:
            return monitors, problems, total
        listed = sum(1 for m in self.legacy if m.id in monitors)
        return (
            {k: m for k, m in monitors.items() if not self.is_legacy(m)},
            {k: m for k, m in problems.items() if not self.is_legacy(m)},
            max(0, total - listed),
        )

    async def _read_other_homes(
        self, previous: WatchForData | None, now: datetime
    ) -> OtherHomes | None:
        """The organization's other homes; the last known when not readable now.

        A key that may not list homes (403) or a server without the list
        (404) is asked again an hour later. Meanwhile the homes known stay
        other homes (their checks never become this one's), without a count
        of their problems that can't be kept current.
        """
        known = previous.other_homes if previous else None
        self._homes_read = False
        if self._homes_refused_until is not None and now < self._homes_refused_until:
            return refused(known)
        try:
            homes = await self.client.list_homes()
        except WatchForForbiddenError, WatchForNotFoundError:
            self._homes_refused_until = now + HOMES_REFUSED_RETRY
            return refused(known)
        except WatchForAuthenticationError:
            raise
        except WatchForError as err:
            LOGGER.debug("Homes not read, keeping the last known: %s", err)
            return known
        self._homes_refused_until = None
        self._homes_read = True
        return other_homes_from(homes, self.config_entry.data)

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
            except WatchForForbiddenError:
                self._want_metrics = False
            except WatchForError as err:
                # Never the whole poll (0.6.7): the numbers last read stay.
                self._metrics_failed(err)
            else:
                data.metrics = {
                    key: value for key, value in metrics.items() if key in data.monitors
                }
                self._metrics_failures = 0
                ir.async_delete_issue(self.hass, DOMAIN, self._metrics_issue_id)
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

    async def _maybe_refresh_expiry(self, data: WatchForData, now: datetime) -> None:
        """Read certificate/domain expiry from a few monitors' own pages.

        Works on every plan (the Prometheus numbers are Pro and above). Each
        monitor is re-read every few hours and only a few per poll, so a big
        organization fills in over the first hour at about three extra
        requests a minute, then costs almost nothing.
        """
        wanted: dict[str, Monitor] = {}
        for monitor in data.monitors.values():
            metrics = data.metrics.get(monitor.id)
            if has_certificate(monitor):
                if monitor.type == "ssl" and metrics and metrics.ssl_expires_at:
                    continue
            elif has_domain_expiry(monitor):
                if metrics and metrics.domain_expires_at:
                    continue
            else:
                continue
            wanted[monitor.id] = monitor
        cache = self._expiry_cache
        for monitor_id in set(cache) - wanted.keys():
            del cache[monitor_id]
        due = sorted(
            (
                monitor_id
                for monitor_id in wanted
                if monitor_id not in cache
                or now - cache[monitor_id][0] >= DETAIL_REFRESH_INTERVAL
            ),
            key=lambda monitor_id: (monitor_id in cache, monitor_id),
        )
        for monitor_id in due[:DETAIL_FETCHES_PER_POLL]:
            try:
                info = await self.client.get_monitor_expiry(monitor_id)
            except WatchForNotFoundError:
                info = ExpiryInfo()
            except WatchForError as err:
                # Never fails the poll; the next one tries again.
                LOGGER.debug("Expiry of %s not read: %s", monitor_id, err)
                break
            cache[monitor_id] = (now, info)
        data.expiry = {monitor_id: info for monitor_id, (_, info) in cache.items()}
        data.expiry_pending = sum(1 for monitor_id in wanted if monitor_id not in cache)

    @callback
    def _fire_events(self, events: tuple[IncidentEvent, ...]) -> None:
        for event in events:
            incident = event.incident
            if event.event_type == EVENT_TYPE_RESOLVED:
                if incident.monitor_id:
                    # For the status entity's last_incident_* (memory only).
                    self.last_resolved[incident.monitor_id] = incident
                if self.on_resolved is not None:
                    self.on_resolved(incident)
            data = incident_event_data(self.hass, self.config_entry, self.client, event)
            self.hass.bus.async_fire(EVENT_INCIDENT, data)
            LOGGER.debug("Incident %s: %s", incident.id, event.event_type)

    @property
    def _metrics_issue_id(self) -> str:
        return f"{ISSUE_METRICS}_{self.config_entry.entry_id}"

    @callback
    def _metrics_failed(self, err: WatchForError) -> None:
        """The metrics export wasn't read: Repairs says so if it lasts.

        A short outage (no connection, a server error, too many requests)
        only after a few reads in a row; an answer WatchFor sent but Home
        Assistant can't use (too large, not the export) at once.
        """
        self._metrics_failures += 1
        transient = isinstance(
            err, (WatchForConnectionError, WatchForServerError, WatchForRateLimitError)
        )
        LOGGER.debug("Metrics not read (%d in a row): %s", self._metrics_failures, err)
        if transient and self._metrics_failures < METRICS_FAILURES_BEFORE_ISSUE:
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self._metrics_issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_METRICS,
            translation_placeholders={
                "organization": markdown_text(self.config_entry.title),
                "error": markdown_text(err.message, 200),
            },
        )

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
                    "organization": markdown_text(self.config_entry.title),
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

    @callback
    def _sync_device_names(
        self, monitors: Mapping[str, Monitor], hosts: Mapping[str, Host]
    ) -> None:
        """A monitor or host renamed in WatchFor: its device follows (0.7.1 QA).

        At the next poll, no reload. Never a name the person gave it in Home
        Assistant; its entities' names follow the device's, their ids stay.
        """
        registry = dr.async_get(self.hass)
        for identifier, name in (
            *((f"monitor_{m.id}", m.name) for m in monitors.values()),
            *((f"host_{h.id}", h.name) for h in hosts.values()),
        ):
            device = registry.async_get_device_by_identifier(
                (DOMAIN, identifier), self.config_entry.entry_id
            )
            if (
                device is not None
                and name
                and not device.name_by_user
                and device.name != name
            ):
                registry.async_update_device(device.id, name=name)


def monitor_expiry(
    data: WatchForData, monitor_id: str, now: datetime | None = None
) -> Expiry:
    """Best known certificate and domain expiry of a monitor.

    Prometheus numbers (exact time) first, then the monitor's own page,
    then the organization summary's "expiring soon" list.
    """
    now = now or dt_util.utcnow()
    metrics = data.metrics.get(monitor_id)
    info = data.expiry.get(monitor_id)
    soonest = {
        item.kind: item
        for item in data.summary.expiring
        if item.monitor_id == monitor_id
    }

    def resolve(
        exact: datetime | None,
        page_at: datetime | None,
        page_days: int | None,
        kind: str,
    ) -> tuple[int | None, datetime | None]:
        at = exact or page_at
        if at is not None:
            return (at - now).days, at
        if page_days is not None:
            checked = info.checked_at if info else None
            elapsed = (now - checked).days if checked and checked < now else 0
            return page_days - elapsed, None
        if (item := soonest.get(kind)) is not None:
            if item.expires_at is not None:
                return (item.expires_at - now).days, item.expires_at
            return item.days_left, None
        return None, None

    cert_days, cert_at = resolve(
        metrics.ssl_expires_at if metrics else None,
        info.cert_expires_at if info else None,
        info.cert_days_left if info else None,
        "certificate",
    )
    domain_days, domain_at = resolve(
        metrics.domain_expires_at if metrics else None,
        info.domain_expires_at if info else None,
        info.domain_days_left if info else None,
        "domain",
    )
    return Expiry(cert_days, cert_at, domain_days, domain_at)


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


def _home_rule_label(entry: ConfigEntry[Any], incident: Incident) -> str | None:
    """The incident's check as this home names it (None: not one of its checks)."""
    heartbeats = getattr(getattr(entry, "runtime_data", None), "heartbeats", None)
    home = getattr(heartbeats, "home", None)
    label: str | None = home.rule_label(incident) if home is not None else None
    return label


def incident_event_data(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    client: WatchForClient,
    event: IncidentEvent,
) -> dict[str, Any]:
    """Return the bus event payload for an incident change."""
    incident = event.incident
    data: dict[str, Any] = {
        "config_entry_id": entry.entry_id,
        "organization_id": client.organization_id or entry.unique_id,
        "type": event.event_type,
        "status": incident.status,
        "incident_id": incident.id,
        "monitor_id": incident.monitor_id,
        "monitor_name": incident.monitor_name,
        # 0.6.7: never the free-text message (WatchFor sends ``rule: null``
        # when the rule is gone): "<monitor>: Incident" then.
        "title": describe.incident_title(
            describe.language(hass),
            replace(incident, message=""),
            # 0.7 QA: a home check as named here now, in Home Assistant's language.
            rule=_home_rule_label(entry, incident),
        ),
        "message": incident.message,
        "detected": incident.reason or incident.detected,
        "reason": incident.reason,
        "severity": incident.severity,
        "started_at": incident.started_at.isoformat() if incident.started_at else None,
        "url": client.dashboard_url(f"/incidents/{incident.id}"),
    }
    # 0.7: sensors gone from Home Assistant (this home's "<check>: sensors
    # gone" rule): the blueprints never flash or announce a to-do.
    if sensors_gone(incident, own_home_monitor(entry.data)):
        data["cause"] = CAUSE_SENSORS_GONE
    # 0.7: one of this home's checks: which one, by Home Assistant's own name
    # for it (the blueprints say "<home>: <check>", never the whole home).
    runtime = getattr(entry, "runtime_data", None)
    if (
        runtime is not None
        and incident.monitor_id
        and incident.monitor_id == own_home_monitor(entry.data)
        and (
            found := runtime.heartbeats.home.check_for_rule(
                incident.rule_name, incident.check_key
            )
        )
    ):
        data["check_key"], data["check"] = found
    return data


def without_monitors(summary: Summary, monitors: Iterable[Monitor]) -> Summary:
    """The summary's monitor counts without these (0.7: this install's old ones)."""
    gone = list(monitors)
    if not gone:
        return summary

    def less(count: int, status: str | None = None) -> int:
        left = sum(1 for m in gone if status is None or m.status == status)
        return max(0, count - left)

    return replace(
        summary,
        monitors_total=less(summary.monitors_total),
        monitors_up=less(summary.monitors_up, "up"),
        monitors_degraded=less(summary.monitors_degraded, "degraded"),
        monitors_down=less(summary.monitors_down, "down"),
        monitors_paused=less(summary.monitors_paused, "paused"),
        monitors_unknown=less(summary.monitors_unknown, "unknown"),
    )
