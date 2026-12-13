"""Calendar of WatchFor maintenance windows (read-only).

Read from WatchFor every 15 minutes (only the latest list is kept). The
calendar cannot change anything: any Home Assistant user can add calendar
events, so maintenance is started and ended only through the admin-only
actions `watchfor.start_maintenance` / `watchfor.complete_maintenance`.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import override

from homeassistant.components.calendar import (
    CalendarEntity,
    CalendarEntityDescription,
    CalendarEntityFeature,
    CalendarEvent,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import MaintenanceWindow
from .coordinator import WatchForConfigEntry
from .entity import OrgEntity

PARALLEL_UPDATES = 1
MAX_OCCURRENCES = 200

MAINTENANCE = CalendarEntityDescription(
    key="maintenance", translation_key="maintenance"
)

_STEPS = {
    "daily": timedelta(days=1),
    "weekly": timedelta(weeks=1),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the maintenance calendar."""
    async_add_entities(
        [MaintenanceCalendar(entry.runtime_data.coordinator, MAINTENANCE)]
    )


def occurrences(
    window: MaintenanceWindow, start: datetime, end: datetime
) -> list[CalendarEvent]:
    """A window's occurrences that overlap [start, end)."""
    if window.starts_at is None or window.state == "disabled":
        return []
    length = timedelta(minutes=max(window.duration_minutes, 1))
    first = window.starts_at
    events: list[CalendarEvent] = []
    current = first
    count = 0
    while current < end and count < MAX_OCCURRENCES:
        if current + length > start:
            events.append(
                CalendarEvent(
                    start=current,
                    end=current + length,
                    summary=window.name,
                    description=window.description,
                    uid=window.id,
                    recurrence_id=current.isoformat()
                    if window.recurrence != "once"
                    else None,
                )
            )
        count += 1
        if window.recurrence == "once":
            break
        if window.recurrence == "monthly":
            month = current.month % 12 + 1
            year = current.year + (1 if month == 1 else 0)
            try:
                current = current.replace(year=year, month=month)
            except ValueError:
                break
        else:
            current += _STEPS.get(window.recurrence, timedelta(days=1))
    return events


class MaintenanceCalendar(OrgEntity, CalendarEntity):
    """WatchFor maintenance windows as a calendar."""

    _attr_supported_features = CalendarEntityFeature(0)

    def _windows(self) -> tuple[MaintenanceWindow, ...]:
        data = self.coordinator.data
        return data.maintenance if data else ()

    @property
    @override
    def event(self) -> CalendarEvent | None:
        now = dt_util.utcnow()
        upcoming: list[CalendarEvent] = []
        for window in self._windows():
            upcoming.extend(occurrences(window, now, now + timedelta(days=60)))
        upcoming.sort(key=lambda e: e.start_datetime_local)
        return upcoming[0] if upcoming else None

    @override
    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        events: list[CalendarEvent] = []
        for window in self._windows():
            events.extend(occurrences(window, start_date, end_date))
        events.sort(key=lambda e: e.start_datetime_local)
        return events
