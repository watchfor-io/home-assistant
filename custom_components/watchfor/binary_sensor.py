"""Binary sensors: monitor problem, host online, organization problem, watches."""

from __future__ import annotations

from typing import Any, override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Host, Monitor
from .const import SIGNAL_WATCHES_UPDATED
from .coordinator import WatchForConfigEntry, WatchForCoordinator
from .device_automation import ATTR_DISK_USED
from .entity import (
    HostEntity,
    MonitorEntity,
    OrgEntity,
    WatchForEntity,
    async_add_dynamic,
    org_device_info,
)
from .heartbeats import Runner

PARALLEL_UPDATES = 0

MONITOR_PROBLEM = BinarySensorEntityDescription(
    key="problem",
    translation_key="monitor_problem",
    device_class=BinarySensorDeviceClass.PROBLEM,
    name=None,
)
HOST_ONLINE = BinarySensorEntityDescription(
    key="online",
    translation_key="host_online",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    name=None,
)
ORG_PROBLEM = BinarySensorEntityDescription(
    key="problem",
    translation_key="organization_problem",
    device_class=BinarySensorDeviceClass.PROBLEM,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities([OrgProblemBinarySensor(coordinator, ORG_PROBLEM)])

    def monitors(c: WatchForCoordinator, monitor: Monitor) -> list[MonitorEntity]:
        return [MonitorProblemBinarySensor(c, monitor, MONITOR_PROBLEM)]

    def hosts(c: WatchForCoordinator, host: Host) -> list[HostEntity]:
        return [HostOnlineBinarySensor(c, host, HOST_ONLINE)]

    async_add_dynamic(
        entry,
        async_add_entities,
        monitor_factory=monitors,
        host_factory=hosts,
        track=True,
    )

    heartbeats = entry.runtime_data.heartbeats
    added: set[str] = set()

    @callback
    def add_watches() -> None:
        new = [
            WatchBinarySensor(coordinator, runner)
            for key, runner in heartbeats.runners.items()
            if key not in added
        ]
        added.update(heartbeats.runners)
        if new:
            async_add_entities(new)

    add_watches()
    entry.async_on_unload(
        async_dispatcher_connect(
            hass, SIGNAL_WATCHES_UPDATED.format(entry.entry_id), add_watches
        )
    )


class MonitorProblemBinarySensor(MonitorEntity, BinarySensorEntity):
    """On while the monitor is down or degraded."""

    @property
    @override
    def is_on(self) -> bool | None:
        monitor = self.monitor
        if monitor is None:
            return None
        if monitor.status in ("unknown", "paused"):
            return None if monitor.status == "unknown" else False
        return monitor.status in ("down", "degraded")

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        monitor = self.monitor
        if monitor is None:
            return None
        return {"status": monitor.status, "maintenance": monitor.maintenance}


class HostOnlineBinarySensor(HostEntity, BinarySensorEntity):
    """On while the host's agent reports."""

    # Whole-percent disk use, for the "disk above N %" device trigger and
    # condition; kept out of the recorder.
    _unrecorded_attributes = frozenset({ATTR_DISK_USED})

    @property
    @override
    def is_on(self) -> bool | None:
        host = self.host
        if host is None or host.status == "never":
            return None
        return host.status == "online"

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        host = self.host
        if host is None:
            return None
        attributes: dict[str, Any] = {"status": host.status}
        if host.disk_pct is not None:
            attributes[ATTR_DISK_USED] = round(host.disk_pct)
        return attributes


class OrgProblemBinarySensor(OrgEntity, BinarySensorEntity):
    """On while any monitor is down or degraded or an incident is open."""

    @property
    @override
    def is_on(self) -> bool | None:
        data = self.coordinator.data
        if data is None:
            return None
        summary = data.summary
        return bool(
            summary.monitors_down
            or summary.monitors_degraded
            or summary.incidents_firing
            or summary.hosts_offline
        )


class WatchBinarySensor(WatchForEntity, BinarySensorEntity):
    """On while a Home Assistant watch reports a problem to WatchFor."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_translation_key = "watch"
    _unrecorded_attributes = frozenset({"reason"})

    def __init__(self, coordinator: WatchForCoordinator, runner: Runner) -> None:
        """Initialize."""
        super().__init__(coordinator, runner.key)
        self._runner = runner
        self._attr_unique_id = f"{self.org_id}_watch_{runner.key}"
        if runner.kind == "preset":
            # Built-in watches have translated names; custom ones are named
            # by the person who made them.
            self._attr_translation_key = f"watch_{runner.key}"
        else:
            self._attr_name = runner.name
        self._attr_device_info = org_device_info(coordinator)

    async def async_added_to_hass(self) -> None:
        """Listen for watch changes (not coordinator polls)."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_WATCHES_UPDATED.format(self.coordinator.config_entry.entry_id),
                self.async_write_ha_state,
            )
        )

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        """Watch state does not depend on WatchFor polls."""

    @property
    @override
    def available(self) -> bool:
        return True

    @property
    @override
    def is_on(self) -> bool | None:
        result = self._runner.result
        if result is None or result.ok is None:
            return None
        return not result.ok

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        result = self._runner.result
        return {"reason": result.reason if result else None}
