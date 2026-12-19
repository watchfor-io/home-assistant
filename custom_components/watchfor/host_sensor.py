"""Sensors of the machine Home Assistant runs on (0.7, host resources).

CPU, memory and disk in %, free disk space and the database size: the
numbers the home's ``host_resources`` check judges, so automations and the
history can use them too (state class "measurement": long-term statistics,
the dashboard's 24-hour lines). Made once the install has a source; none on
an install without one.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfInformation
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import describe
from .const import DOMAIN
from .home_report import HostReading
from .host import (
    HARDWARE_PAGE,
    INSTALL_OS,
    KIND_CPU,
    KIND_DATABASE,
    KIND_DISK,
    KIND_MEMORY,
    SIGNAL_HOST,
    HostMonitor,
)
from .quiet import QuietReloadEntity

if TYPE_CHECKING:
    from .coordinator import WatchForConfigEntry

MIB = 1024**2
GIB = 1024**3


@dataclass(frozen=True, kw_only=True)
class HaHostSensorDescription(SensorEntityDescription):
    """A number of the Home Assistant host."""

    value_fn: Callable[[HostReading], float | None]


HA_HOST_SENSORS: tuple[HaHostSensorDescription, ...] = (
    HaHostSensorDescription(
        key=KIND_CPU,
        translation_key=KIND_CPU,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda r: round(r.cpu_pct, 1),
    ),
    HaHostSensorDescription(
        key=KIND_MEMORY,
        translation_key=KIND_MEMORY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda r: round(r.mem_pct, 1),
    ),
    HaHostSensorDescription(
        key=KIND_DISK,
        translation_key=KIND_DISK,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda r: round(r.disk_pct, 1),
    ),
    HaHostSensorDescription(
        key="host_disk_free",
        translation_key="host_disk_free",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda r: round(r.disk_free_bytes / GIB, 2),
    ),
    HaHostSensorDescription(
        key=KIND_DATABASE,
        translation_key=KIND_DATABASE,
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda r: None if r.db_bytes is None else round(r.db_bytes / MIB, 1),
    ),
)


@callback
def async_setup_host_sensors(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the host sensors once the install has a source (now or later)."""
    monitor = entry.runtime_data.heartbeats.host
    org_id = entry.runtime_data.organization_id
    added = False

    @callback
    def add() -> None:
        nonlocal added
        if added or not monitor.available:
            return
        added = True
        async_add_entities(
            HaHostSensor(monitor, org_id, description)
            for description in HA_HOST_SENSORS
        )

    add()
    if not added:
        entry.async_on_unload(
            async_dispatcher_connect(hass, SIGNAL_HOST.format(entry.entry_id), add)
        )


class HaHostSensor(QuietReloadEntity, SensorEntity):
    """One number of the Home Assistant host (read every minute)."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    entity_description: HaHostSensorDescription

    def __init__(
        self,
        monitor: HostMonitor,
        org_id: str,
        description: HaHostSensorDescription,
    ) -> None:
        """Attach to the monitor of the entry."""
        self.monitor = monitor
        self.entity_description = description
        self._attr_unique_id = f"{org_id}_ha_{description.key}"
        lang = describe.language(monitor.hass)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"ha_host_{org_id}")},
            name=describe.text(lang, "host_device"),
            model=monitor.installation or None,
            configuration_url=f"homeassistant:/{HARDWARE_PAGE}"
            if monitor.installation == INSTALL_OS
            else None,
        )

    @override
    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_HOST.format(self.monitor.entry.entry_id),
                self.async_write_ha_state,
            )
        )

    @property
    @override
    def available(self) -> bool:
        return self.native_value is not None

    @property
    @override
    def native_value(self) -> float | None:
        monitor = self.monitor
        if monitor.reading is None or monitor.unavailable:
            return None
        return self.entity_description.value_fn(monitor.reading)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """The total next to the share (for the dashboard's "3.3 of 8 GB")."""
        reading = self.monitor.reading
        if reading is None:
            return None
        if self.entity_description.key == KIND_MEMORY:
            return {"total_bytes": reading.mem_total_bytes}
        if self.entity_description.key in (KIND_DISK, "host_disk_free"):
            return {"total_bytes": reading.disk_total_bytes}
        return None


def host_sensor_ids(hass: HomeAssistant, org_id: str) -> dict[str, str | None]:
    """The host sensors' entity ids by key, for the dashboard (None: not made)."""
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

    registry = er.async_get(hass)
    return {
        description.key: registry.async_get_entity_id(
            "sensor", DOMAIN, f"{org_id}_ha_{description.key}"
        )
        for description in HA_HOST_SENSORS
    }
