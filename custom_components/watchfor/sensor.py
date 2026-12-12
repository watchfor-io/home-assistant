"""Sensors.

Only three organization sensors are enabled by default. Per-monitor and
per-host numbers (response time, uptime, last check, CPU/RAM/disk) are
created disabled: they change often, WatchFor already keeps their history,
and enabling them is a per-device choice.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import Host, Monitor, MonitorMetrics, Summary
from .coordinator import WatchForConfigEntry, WatchForCoordinator, WatchForData
from .entity import HostEntity, MonitorEntity, OrgEntity, async_add_dynamic

PARALLEL_UPDATES = 0

MONITOR_STATUSES = ["up", "degraded", "down", "paused", "unknown"]


@dataclass(frozen=True, kw_only=True)
class OrgSensorDescription(SensorEntityDescription):
    """Organization sensor."""

    value_fn: Callable[[Summary], int | float | None]


@dataclass(frozen=True, kw_only=True)
class MonitorSensorDescription(SensorEntityDescription):
    """Monitor sensor."""

    value_fn: Callable[[Monitor, MonitorMetrics | None, WatchForData], Any]
    types: frozenset[str] | None = None


@dataclass(frozen=True, kw_only=True)
class HostSensorDescription(SensorEntityDescription):
    """Host sensor."""

    value_fn: Callable[[Host], Any]


ORG_SENSORS: tuple[OrgSensorDescription, ...] = (
    OrgSensorDescription(
        key="open_incidents",
        translation_key="open_incidents",
        value_fn=lambda s: s.open_incidents,
    ),
    OrgSensorDescription(
        key="monitors_down",
        translation_key="monitors_down",
        value_fn=lambda s: s.monitors_down,
    ),
    OrgSensorDescription(
        key="health_score",
        translation_key="health_score",
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda s: s.health_score,
    ),
    OrgSensorDescription(
        key="monitors_degraded",
        translation_key="monitors_degraded",
        entity_registry_enabled_default=False,
        value_fn=lambda s: s.monitors_degraded,
    ),
    OrgSensorDescription(
        key="monitors_total",
        translation_key="monitors_total",
        entity_registry_enabled_default=False,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.monitors_total,
    ),
)


def _ssl_days(
    monitor: Monitor, metrics: MonitorMetrics | None, data: WatchForData
) -> int | None:
    if metrics is not None and metrics.ssl_expires_at is not None:
        return (metrics.ssl_expires_at - dt_util.utcnow()).days
    for item in data.summary.expiring:
        if item.monitor_id == monitor.id and item.kind == "certificate":
            return item.days_left
    return None


def _last_check(
    monitor: Monitor, metrics: MonitorMetrics | None, data: WatchForData
) -> datetime | None:
    if metrics is None:
        return None
    return metrics.last_check_at or metrics.heartbeat_last_ping_at


MONITOR_SENSORS: tuple[MonitorSensorDescription, ...] = (
    MonitorSensorDescription(
        key="status",
        translation_key="monitor_status",
        device_class=SensorDeviceClass.ENUM,
        options=MONITOR_STATUSES,
        entity_registry_enabled_default=False,
        value_fn=lambda m, _x, _d: m.status,
    ),
    MonitorSensorDescription(
        key="response_time",
        translation_key="response_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
        value_fn=lambda _m, x, _d: x.last_check_duration_ms if x else None,
    ),
    MonitorSensorDescription(
        key="uptime_30d",
        translation_key="uptime_30d",
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=2,
        entity_registry_enabled_default=False,
        value_fn=lambda _m, x, _d: x.uptime_30d if x else None,
    ),
    MonitorSensorDescription(
        key="last_check",
        translation_key="last_check",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_last_check,
    ),
    MonitorSensorDescription(
        key="ssl_days_left",
        translation_key="ssl_days_left",
        native_unit_of_measurement=UnitOfTime.DAYS,
        entity_registry_enabled_default=False,
        types=frozenset({"ssl"}),
        value_fn=_ssl_days,
    ),
)

HOST_SENSORS: tuple[HostSensorDescription, ...] = (
    HostSensorDescription(
        key="cpu",
        translation_key="cpu",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
        value_fn=lambda h: h.cpu_pct,
    ),
    HostSensorDescription(
        key="memory",
        translation_key="memory",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
        value_fn=lambda h: h.memory_pct,
    ),
    HostSensorDescription(
        key="disk",
        translation_key="disk",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
        value_fn=lambda h: h.disk_pct,
    ),
    HostSensorDescription(
        key="last_seen",
        translation_key="last_seen",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda h: h.last_seen_at,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(OrgSensor(coordinator, d) for d in ORG_SENSORS)

    def monitors(c: WatchForCoordinator, monitor: Monitor) -> list[MonitorSensor]:
        return [
            MonitorSensor(c, monitor, d)
            for d in MONITOR_SENSORS
            if d.types is None or monitor.type in d.types
        ]

    def hosts(c: WatchForCoordinator, host: Host) -> list[HostSensor]:
        return [HostSensor(c, host, d) for d in HOST_SENSORS]

    async_add_dynamic(
        entry, async_add_entities, monitor_factory=monitors, host_factory=hosts
    )


class OrgSensor(OrgEntity, SensorEntity):
    """Organization-wide number."""

    entity_description: OrgSensorDescription

    @property
    @override
    def native_value(self) -> int | float | None:
        data = self.coordinator.data
        return self.entity_description.value_fn(data.summary) if data else None


class MonitorSensor(MonitorEntity, SensorEntity):
    """Per-monitor number."""

    entity_description: MonitorSensorDescription

    @property
    @override
    def native_value(self) -> Any:
        monitor = self.monitor
        data = self.coordinator.data
        if monitor is None or data is None:
            return None
        return self.entity_description.value_fn(
            monitor, data.metrics.get(monitor.id), data
        )


class HostSensor(HostEntity, SensorEntity):
    """Per-host number."""

    entity_description: HostSensorDescription

    @property
    @override
    def native_value(self) -> Any:
        host = self.host
        return self.entity_description.value_fn(host) if host else None
