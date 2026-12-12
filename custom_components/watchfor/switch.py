"""Switch per monitor: checks running (on) or paused (off)."""

from __future__ import annotations

from typing import Any, override

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Monitor, WatchForError
from .const import DOMAIN
from .coordinator import WatchForConfigEntry, WatchForCoordinator
from .entity import MonitorEntity, async_add_dynamic, async_require_admin

PARALLEL_UPDATES = 1

MONITORING = SwitchEntityDescription(
    key="monitoring",
    translation_key="monitoring",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up switches (write access only)."""
    if not entry.runtime_data.can_write:
        return

    def monitors(c: WatchForCoordinator, monitor: Monitor) -> list[MonitoringSwitch]:
        return [MonitoringSwitch(c, monitor, MONITORING)]

    async_add_dynamic(entry, async_add_entities, monitor_factory=monitors)


class MonitoringSwitch(MonitorEntity, SwitchEntity):
    """Turn checks of a monitor on (resume) or off (pause)."""

    @property
    @override
    def is_on(self) -> bool | None:
        monitor = self.monitor
        return None if monitor is None else not monitor.paused

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._call(resume=True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._call(resume=False)

    async def _call(self, *, resume: bool) -> None:
        await async_require_admin(self)
        client = self.coordinator.client
        try:
            if resume:
                await client.resume_monitor(self.monitor_id)
            else:
                await client.pause_monitor(self.monitor_id)
        except WatchForError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="action_failed",
                translation_placeholders={"error": err.message[:200]},
            ) from err
        await self.coordinator.async_request_full_refresh()
