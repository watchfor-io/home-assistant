"""Serve the WatchFor Lovelace card from the integration itself."""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import CARD_FILENAME, CARD_URL_PATH, DOMAIN, LOGGER, VERSION

CARD_PATH = Path(__file__).parent / "frontend" / CARD_FILENAME
DATA_CARD_REGISTERED = f"{DOMAIN}_card_registered"


def _card_fingerprint() -> str | None:
    if not CARD_PATH.is_file():
        return None
    return hashlib.sha256(CARD_PATH.read_bytes()).hexdigest()[:10]


async def async_register_card(hass: HomeAssistant) -> None:
    """Register the card's static path and load it on every dashboard."""
    if hass.data.get(DATA_CARD_REGISTERED):
        return
    fingerprint = await hass.async_add_executor_job(_card_fingerprint)
    if fingerprint is None:
        LOGGER.debug("Card bundle not found at %s; skipping", CARD_PATH)
        return
    url = f"{CARD_URL_PATH}/{CARD_FILENAME}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(CARD_PATH), cache_headers=True)]
    )
    try:
        add_extra_js_url(hass, f"{url}?v={VERSION}-{fingerprint}")
    except KeyError:
        LOGGER.debug("Frontend not loaded; the card is served but not auto-loaded")
    hass.data[DATA_CARD_REGISTERED] = True
