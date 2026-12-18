"""Sensors.

Enabled by default: three organization sensors and, per monitor, the
numbers that matter and change slowly — status, days until the certificate
or domain expires (plus the expiry date) and the 30-day uptime (Pro plan
and above, refreshed at most hourly). Fast-changing numbers (response time,
last check, CPU/RAM/disk) are created disabled: WatchFor already keeps
their history, and enabling them is a per-device choice.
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
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .api import Host, Monitor, MonitorMetrics, Summary
from .const import MONITOR_STATUSES, UPTIME_SENSOR_INTERVAL
from .coordinator import (
    WatchForConfigEntry,
    WatchForCoordinator,
    WatchForData,
    has_certificate,
    has_domain_expiry,
    monitor_expiry,
)
from .entity import HostEntity, MonitorEntity, OrgEntity, async_add_dynamic
from .host_sensor import async_setup_host_sensors

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class OrgSensorDescription(SensorEntityDescription):
    """Organization sensor."""

    value_fn: Callable[[Summary], int | float | None]


@dataclass(frozen=True, kw_only=True)
class MonitorSensorDescription(SensorEntityDescription):
    """Monitor sensor."""

    value_fn: Callable[[Monitor, MonitorMetrics | None, WatchForData], Any]
    supported: Callable[[Monitor], bool] | None = None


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
    monitor: Monitor, _metrics: MonitorMetrics | None, data: WatchForData
) -> int | None:
    return monitor_expiry(data, monitor.id).cert_days_left


def _ssl_expires(
    monitor: Monitor, _metrics: MonitorMetrics | None, data: WatchForData
) -> datetime | None:
    return monitor_expiry(data, monitor.id).cert_expires_at


def _domain_days(
    monitor: Monitor, _metrics: MonitorMetrics | None, data: WatchForData
) -> int | None:
    return monitor_expiry(data, monitor.id).domain_days_left


def _domain_expires(
    monitor: Monitor, _metrics: MonitorMetrics | None, data: WatchForData
) -> datetime | None:
    return monitor_expiry(data, monitor.id).domain_expires_at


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
        value_fn=lambda _m, x, _d: (
            round(x.uptime_30d, 2) if x and x.uptime_30d is not None else None
        ),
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
        supported=has_certificate,
        value_fn=_ssl_days,
    ),
    MonitorSensorDescription(
        key="ssl_expires",
        translation_key="ssl_expires",
        device_class=SensorDeviceClass.TIMESTAMP,
        supported=lambda m: m.type == "ssl",
        value_fn=_ssl_expires,
    ),
    MonitorSensorDescription(
        key="domain_days_left",
        translation_key="domain_days_left",
        native_unit_of_measurement=UnitOfTime.DAYS,
        supported=has_domain_expiry,
        value_fn=_domain_days,
    ),
    MonitorSensorDescription(
        key="domain_expires",
        translation_key="domain_expires",
        device_class=SensorDeviceClass.TIMESTAMP,
        supported=has_domain_expiry,
        value_fn=_domain_expires,
    ),
)
# Sensors 0.1.0 created disabled that are enabled by default since 0.2.0.
ENABLED_SINCE_0_2_0: frozenset[str] = frozenset({"status", "ssl_days_left"})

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
            UptimeSensor(c, monitor, d)
            if d.key == "uptime_30d"
            else MonitorSensor(c, monitor, d)
            for d in MONITOR_SENSORS
            if d.supported is None or d.supported(monitor)
        ]

    def hosts(c: WatchForCoordinator, host: Host) -> list[HostSensor]:
        return [HostSensor(c, host, d) for d in HOST_SENSORS]

    async_add_dynamic(
        entry, async_add_entities, monitor_factory=monitors, host_factory=hosts
    )
    # 0.7: the machine Home Assistant runs on (CPU, memory, disk, database).
    async_setup_host_sensors(hass, entry, async_add_entities)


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


class UptimeSensor(MonitorSensor):
    """30-day uptime: enabled with the Pro plan's numbers, changes at most hourly.

    The value slides a little with every refresh while a past outage is in
    the 30-day window; one update an hour keeps the recorder quiet.
    """

    def __init__(
        self,
        coordinator: WatchForCoordinator,
        monitor: Monitor,
        description: MonitorSensorDescription,
    ) -> None:
        """Enabled by default only when the plan provides the numbers."""
        super().__init__(coordinator, monitor, description)
        plan = coordinator.plan
        self._attr_entity_registry_enabled_default = bool(
            plan and plan.allow_prometheus_metrics
        )
        self._value: float | None = None
        self._value_at: datetime | None = None
        self._timer: CALLBACK_TYPE | None = None

    def _refresh(self) -> None:
        now = dt_util.utcnow()
        value = super().native_value
        if (
            self._value is None
            or self._value_at is None
            or now - self._value_at >= UPTIME_SENSOR_INTERVAL
        ):
            self._value = value
            self._value_at = now
        elif value != self._value and self._timer is None:
            # Show the newer value when the hour is over, even if WatchFor
            # sends nothing new by then.
            delay = self._value_at + UPTIME_SENSOR_INTERVAL - now
            self._timer = async_call_later(
                self.hass, delay.total_seconds(), self._deferred
            )

    @callback
    def _deferred(self, _now: datetime) -> None:
        self._timer = None
        self._refresh()
        self.async_write_ha_state()

    @override
    async def async_added_to_hass(self) -> None:
        self._refresh()
        await super().async_added_to_hass()

    @override
    async def async_will_remove_from_hass(self) -> None:
        if self._timer is not None:
            self._timer()
            self._timer = None
        await super().async_will_remove_from_hass()

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        self._refresh()
        super()._handle_coordinator_update()

    @property
    @override
    def native_value(self) -> float | None:
        return self._value


class HostSensor(HostEntity, SensorEntity):
    """Per-host number."""

    entity_description: HostSensorDescription

    @property
    @override
    def native_value(self) -> Any:
        host = self.host
        return self.entity_description.value_fn(host) if host else None
