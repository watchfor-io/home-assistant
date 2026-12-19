"""Other homes in the organization (0.7).

An organization can hold several homes (an agency, a family, several
houses). This Home Assistant shows its own home and the organization's
regular monitors, never another home's checks: their monitors and incidents
are left out of the card, the sensors, Assist, the events and the logbook
(the coordinator drops them, so everything reads the same data). What is
left is one quiet line: how many other homes have a problem, with a link to
the Homes page in WatchFor.

The homes come from ``GET /homes`` (each with its monitor); a monitor of
type ``home`` that isn't this one's is another home's too.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Final, Protocol

from .api import Home, Incident, Monitor, Summary
from .const import CONF_HOME

MONITOR_TYPE_HOME: Final = "home"
# GET /homes answered 403/404: asked again this much later (not every poll).
HOMES_REFUSED_RETRY: Final = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class OtherHomes:
    """The organization's other homes: their monitors, and how many have a problem."""

    monitor_ids: frozenset[str] = frozenset()
    with_problems: int = 0


def own_home_monitor(entry_data: Mapping[str, Any]) -> str:
    """The home monitor of this entry ("" before the home is registered)."""
    home = entry_data.get(CONF_HOME)
    return str(home.get("monitor_id") or "") if isinstance(home, Mapping) else ""


def other_homes_from(
    homes: Iterable[Home], entry_data: Mapping[str, Any]
) -> OtherHomes:
    """Every home but this entry's."""
    home = entry_data.get(CONF_HOME)
    own_id = str(home.get("id") or "") if isinstance(home, Mapping) else ""
    own_monitor = own_home_monitor(entry_data)
    others = [
        h
        for h in homes
        if h.monitor_id and h.id != own_id and h.monitor_id != own_monitor
    ]
    return OtherHomes(
        monitor_ids=frozenset(h.monitor_id for h in others),
        with_problems=sum(1 for h in others if h.has_problems),
    )


# WatchFor's rule for a check's sensors gone from Home Assistant: "<check>: sensors gone".
GONE_RULE_SUFFIX: Final = ": sensors gone"


def sensors_gone(incident: Incident, own_monitor: str) -> bool:
    """An incident of this home about sensors gone (a to-do, never an alarm)."""
    return (
        bool(own_monitor)
        and incident.monitor_id == own_monitor
        and (incident.rule_name or "").endswith(GONE_RULE_SUFFIX)
    )


def refused(known: OtherHomes | None) -> OtherHomes | None:
    """The homes list not allowed now: the known homes stay others, uncounted."""
    return OtherHomes(monitor_ids=known.monitor_ids) if known else None


def with_home_monitors(
    others: OtherHomes | None, monitors: Iterable[Monitor], own_monitor: str
) -> OtherHomes | None:
    """Add the "home" monitors a server lists that aren't this one's.

    They are other homes' even when the homes list can't be read.
    """
    ids = frozenset(
        m.id for m in monitors if m.type == MONITOR_TYPE_HOME and m.id != own_monitor
    )
    if not ids:
        return others
    if others is None:
        return OtherHomes(monitor_ids=ids)
    return replace(others, monitor_ids=others.monitor_ids | ids)


def is_other_home(
    item: Monitor | Incident, others: OtherHomes | None, own_monitor: str
) -> bool:
    """A monitor or an incident of another home in the organization."""
    monitor_id = item.id if isinstance(item, Monitor) else item.monitor_id
    if not monitor_id or monitor_id == own_monitor:
        return False
    if isinstance(item, Monitor) and item.type == MONITOR_TYPE_HOME:
        return True
    return others is not None and monitor_id in others.monitor_ids


def without_incidents(
    summary: Summary, dropped: Iterable[Incident], now: datetime
) -> Summary:
    """The summary's incident counts without these (other homes') incidents."""
    firing = [i for i in dropped if i.status == "firing"]
    acknowledged = [i for i in dropped if i.status == "acknowledged"]
    if not firing and not acknowledged:
        return summary
    recent = sum(
        1
        for i in (*firing, *acknowledged)
        if i.started_at is not None and now - i.started_at < timedelta(hours=24)
    )
    return replace(
        summary,
        incidents_firing=max(0, summary.incidents_firing - len(firing)),
        incidents_firing_critical=max(
            0,
            summary.incidents_firing_critical
            - sum(1 for i in firing if i.severity == "critical"),
        ),
        incidents_firing_warning=max(
            0,
            summary.incidents_firing_warning
            - sum(1 for i in firing if i.severity == "warning"),
        ),
        incidents_acknowledged=max(
            0, summary.incidents_acknowledged - len(acknowledged)
        ),
        incidents_started_24h=max(0, summary.incidents_started_24h - recent),
    )


class _Links(Protocol):
    def dashboard_url(self, path: str = "") -> str:
        """A link into the WatchFor dashboard."""


class _Data(Protocol):
    @property
    def other_homes(self) -> OtherHomes | None:
        """The organization's other homes."""


def other_homes_line(data: _Data | None, client: _Links) -> dict[str, Any] | None:
    """The card's quiet line: how many other homes have a problem, and where.

    The link is built here, on this entry's server (never from an answer).
    """
    others = data.other_homes if data else None
    if others is None or not others.with_problems:
        return None
    return {"problems": others.with_problems, "url": client.dashboard_url("/homes")}
