"""Button per monitor: run a check now."""

from __future__ import annotations

from typing import override

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Monitor, WatchForError
from .const import DOMAIN
from .coordinator import WatchForConfigEntry, WatchForCoordinator
from .entity import MonitorEntity, async_add_dynamic, async_require_admin

PARALLEL_UPDATES = 1

CHECK_NOW = ButtonEntityDescription(key="check_now", translation_key="check_now")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up buttons (write access only; not for heartbeats)."""
    if not entry.runtime_data.can_write:
        return

    def monitors(c: WatchForCoordinator, monitor: Monitor) -> list[CheckNowButton]:
        if monitor.type == "heartbeat":
            return []
        return [CheckNowButton(c, monitor, CHECK_NOW)]

    async_add_dynamic(entry, async_add_entities, monitor_factory=monitors)


class CheckNowButton(MonitorEntity, ButtonEntity):
    """Dispatch one immediate check."""

    @override
    async def async_press(self) -> None:
        await async_require_admin(self)
        try:
            await self.coordinator.client.check_now(self.monitor_id)
        except WatchForError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="action_failed",
                translation_placeholders={"error": err.message[:200]},
            ) from err
