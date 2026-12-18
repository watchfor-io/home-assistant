"""Latest screenshot of a browser check (Playwright), fetched on demand.

Created disabled: enable it on a browser-check device to see its newest
screenshot. Nothing is polled — Home Assistant asks WatchFor only when the
image is viewed, and keeps the bytes for 5 minutes. Only a PNG, JPEG or
WebP (told by its bytes) from WatchFor's own storage is ever shown.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import override

from homeassistant.components.image import ImageEntity, ImageEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import Monitor, WatchForError, parse_datetime
from .api.client import image_type
from .const import LOGGER
from .coordinator import WatchForConfigEntry, WatchForCoordinator
from .entity import MonitorEntity, async_add_dynamic

PARALLEL_UPDATES = 1
CACHE_FOR = timedelta(minutes=5)

SCREENSHOT = ImageEntityDescription(
    key="screenshot",
    translation_key="screenshot",
    entity_registry_enabled_default=False,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WatchForConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up screenshot images for browser checks."""

    def monitors(c: WatchForCoordinator, monitor: Monitor) -> list[BrowserScreenshot]:
        if monitor.type != "playwright":
            return []
        return [BrowserScreenshot(hass, c, monitor)]

    async_add_dynamic(entry, async_add_entities, monitor_factory=monitors)


class BrowserScreenshot(MonitorEntity, ImageEntity):
    """The newest screenshot of a browser check."""

    def __init__(
        self, hass: HomeAssistant, coordinator: WatchForCoordinator, monitor: Monitor
    ) -> None:
        """Initialize."""
        MonitorEntity.__init__(self, coordinator, monitor, SCREENSHOT)
        ImageEntity.__init__(self, hass)
        self._cached: bytes | None = None
        self._fetched: datetime | None = None

    @override
    async def async_image(self) -> bytes | None:
        now = dt_util.utcnow()
        if (
            self._cached is not None
            and self._fetched
            and now - self._fetched < CACHE_FOR
        ):
            return self._cached
        client = self.coordinator.client
        try:
            run = await client.get_latest_browser_run(self.monitor_id)
            urls = (run or {}).get("screenshot_urls") or {}
            if not run or not isinstance(urls, dict) or not urls:
                return self._cached
            url = str(list(urls.values())[-1])
            # The client fetches from WatchFor's storage only and checks the
            # bytes; the type shown is what the bytes are, never a header.
            data, _ = await client.download(url)
        except WatchForError as err:
            LOGGER.debug("Screenshot of %s not available: %s", self.monitor_id, err)
            return self._cached
        if (kind := image_type(data)) is None:
            LOGGER.debug("Screenshot of %s is not a PNG, JPEG or WebP", self.monitor_id)
            return self._cached
        self._cached = data
        self._fetched = now
        self._attr_content_type = kind
        if taken := parse_datetime(run.get("timestamp")):
            self._attr_image_last_updated = taken
        return data
