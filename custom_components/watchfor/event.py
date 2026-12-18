"""Event entities: incident opened / acknowledged / resolved."""

from __future__ import annotations

from typing import override

from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Monitor
from .const import INCIDENT_EVENT_TYPES
from .coordinator import (
    IncidentEvent,
    WatchForConfigEntry,
    WatchForCoordinator,
    incident_event_data,
)
from .entity import MonitorEntity, OrgEntity, async_add_dynamic
from .visibility import admins_only

PARALLEL_UPDATES = 0

MONITOR_INCIDENT = EventEntityDescription(
    key="incident",
    translation_key="incident",
    event_types=INCIDENT_EVENT_TYPES,
)
ORG_INCIDENT = EventEntityDescription(
    key="incident",
    translation_key="organization_incident",
    event_types=INCIDENT_EVENT_TYPES,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up event entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities([OrgIncidentEvent(coordinator, ORG_INCIDENT)])

    def monitors(
        c: WatchForCoordinator, monitor: Monitor
    ) -> list[MonitorIncidentEvent]:
        return [MonitorIncidentEvent(c, monitor, MONITOR_INCIDENT)]

    async_add_dynamic(entry, async_add_entities, monitor_factory=monitors)


# Every Home Assistant user can read an entity's attributes: with
# "Administrators only" (0.6.7) they name no monitor and carry no title.
_ATTRIBUTES = (
    "incident_id",
    "monitor_id",
    "monitor_name",
    "title",
    "severity",
    "started_at",
    "url",
)
_ATTRIBUTES_ADMINS_ONLY = ("incident_id", "monitor_id", "severity", "started_at")


def _attributes(
    coordinator: WatchForCoordinator, event: IncidentEvent
) -> dict[str, object]:
    data = incident_event_data(
        coordinator.hass, coordinator.config_entry, coordinator.client, event
    )
    keys = (
        _ATTRIBUTES_ADMINS_ONLY
        if admins_only(coordinator.config_entry)
        else _ATTRIBUTES
    )
    return {key: data[key] for key in keys}


class MonitorIncidentEvent(MonitorEntity, EventEntity):
    """Fires when an incident of this monitor changes."""

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        data = self.coordinator.data
        fired = False
        if data is not None:
            for event in data.events:
                if (
                    event.incident.id,
                    event.event_type,
                ) in self.coordinator.quiet_events:
                    continue
                if event.incident.monitor_id == self.monitor_id:
                    self._trigger_event(
                        event.event_type, _attributes(self.coordinator, event)
                    )
                    fired = True
        if fired:
            self.async_write_ha_state()
        else:
            super()._handle_coordinator_update()


class OrgIncidentEvent(OrgEntity, EventEntity):
    """Fires for every incident of the organization."""

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        data = self.coordinator.data
        if data is not None and data.events:
            for event in data.events:
                if (
                    event.incident.id,
                    event.event_type,
                ) in self.coordinator.quiet_events:
                    continue
                self._trigger_event(
                    event.event_type, _attributes(self.coordinator, event)
                )
            self.async_write_ha_state()
