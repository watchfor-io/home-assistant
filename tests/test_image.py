"""Tests for the browser-check screenshot image (disabled by default)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.watchfor.api import Monitor, WatchForError

from .conftest import (
    NOW,
    MockClient,
    make_config_entry,
    make_monitors,
    setup_entry,
)

PLAYWRIGHT = Monitor.from_api(
    {
        "id": "mon_pw",
        "name": "Shop checkout",
        "type": "playwright",
        "target": "https://shop",
    }
)


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_screenshot_image(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: Any,
    entity_registry: er.EntityRegistry,
) -> None:
    """Only browser checks get an image; it is fetched on demand and cached."""
    freezer.move_to(NOW)
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [*make_monitors(), PLAYWRIGHT]
    mock_client.get_latest_browser_run.return_value = {
        "run_id": "r1",
        "timestamp": "2026-12-11T11:00:00Z",
        "screenshot_urls": {
            "step-1": "https://cdn/a.png",
            "final": "https://cdn/b.png",
        },
    }
    mock_client.download.return_value = (b"PNGDATA", "image/png; charset=binary")
    entry = await setup_entry(hass, make_config_entry())
    images = [
        e
        for e in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if e.domain == "image"
    ]
    assert [e.unique_id for e in images] == ["org_acme_monitor_mon_pw_screenshot"]
    entity = hass.data["image"].get_entity(images[0].entity_id)

    assert await entity.async_image() == b"PNGDATA"
    mock_client.download.assert_awaited_once_with("https://cdn/b.png")
    assert entity.content_type == "image/png"
    assert entity.image_last_updated.isoformat() == "2026-12-11T11:00:00+00:00"

    # Cached for five minutes.
    assert await entity.async_image() == b"PNGDATA"
    assert mock_client.get_latest_browser_run.await_count == 1

    # After the cache: errors and empty runs keep the last picture.
    freezer.tick(timedelta(minutes=6))
    mock_client.get_latest_browser_run.side_effect = WatchForError("down")
    assert await entity.async_image() == b"PNGDATA"
    mock_client.get_latest_browser_run.side_effect = None
    mock_client.get_latest_browser_run.return_value = {
        "run_id": "r2",
        "screenshot_urls": {},
    }
    assert await entity.async_image() == b"PNGDATA"
    mock_client.get_latest_browser_run.return_value = None
    assert await entity.async_image() == b"PNGDATA"

    # A run without a timestamp still updates the picture.
    mock_client.get_latest_browser_run.return_value = {
        "run_id": "r3",
        "screenshot_urls": {"final": "https://cdn/c.png"},
    }
    mock_client.download.return_value = (b"NEW", "")
    assert await entity.async_image() == b"NEW"
    assert entity.content_type == "image/png"


async def test_screenshot_disabled_by_default(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: Any,
    entity_registry: er.EntityRegistry,
) -> None:
    """The image is created disabled."""
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [*make_monitors(), PLAYWRIGHT]
    entry = await setup_entry(hass, make_config_entry())
    image = next(
        e
        for e in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if e.domain == "image"
    )
    assert image.disabled_by is er.RegistryEntryDisabler.INTEGRATION
