"""Tests for the outside-in reachability check and probe region choice."""

from __future__ import annotations

import sys
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant
import pytest

from custom_components.watchfor.api import WatchForClient, WatchForError
from custom_components.watchfor.outside import (
    Diagnosis,
    Region,
    _is_public,
    _region_for,
    async_diagnose,
    async_pick_region,
    public_url,
)

from .conftest import MockClient


@pytest.mark.parametrize(
    ("url", "public"),
    [
        ("https://home.example.com", True),
        ("https://8.8.8.8:8123", True),
        ("http://home.example.com", False),
        ("https://", False),
        ("https://localhost:8123", False),
        ("https://homeassistant.local", False),
        ("https://ha.lan", False),
        ("https://192.168.1.10", False),
        ("https://intranet", False),
    ],
)
def test_is_public(url: str, public: bool) -> None:
    """Only https addresses that resolve on the internet count."""
    assert _is_public(url) is public


async def test_public_url_external(hass: HomeAssistant) -> None:
    """The configured external URL is used when it is public."""
    assert public_url(hass) is None
    await hass.config.async_update(external_url="https://ha.example.com/")
    assert public_url(hass) == "https://ha.example.com"
    await hass.config.async_update(external_url="http://192.168.1.2:8123")
    assert public_url(hass) is None


def _fake_cloud(remote_url: str | Exception) -> ModuleType:
    module = ModuleType("homeassistant.components.cloud")
    module.async_active_subscription = MagicMock(return_value=True)  # type: ignore[attr-defined]
    if isinstance(remote_url, Exception):
        module.async_remote_ui_url = MagicMock(side_effect=remote_url)  # type: ignore[attr-defined]
    else:
        module.async_remote_ui_url = MagicMock(return_value=remote_url)  # type: ignore[attr-defined]
    return module


async def test_public_url_cloud(hass: HomeAssistant) -> None:
    """Home Assistant Cloud's remote UI address is used as well."""
    hass.config.components.add("cloud")
    fake = _fake_cloud("https://abc123.ui.nabu.casa")
    with patch.dict(sys.modules, {"homeassistant.components.cloud": fake}):
        assert public_url(hass) == "https://abc123.ui.nabu.casa"
    fake = _fake_cloud(RuntimeError("remote UI off"))
    with patch.dict(sys.modules, {"homeassistant.components.cloud": fake}):
        assert public_url(hass) is None


async def test_diagnose(hass: HomeAssistant, mock_client: MockClient) -> None:
    """A WatchFor probe decides whether the address answers."""
    client = WatchForClient(AsyncMock(), "wf_live_x")
    assert await async_diagnose(client, None) == Diagnosis(None, False, "no_public_url")
    mock_client.run_diagnostic.return_value = {"success": True}
    assert await async_diagnose(client, "https://h.example") == Diagnosis(
        "https://h.example", True, "ok"
    )
    mock_client.run_diagnostic.return_value = {"success": False}
    assert (await async_diagnose(client, "https://h.example")).message == "unreachable"
    mock_client.run_diagnostic.side_effect = WatchForError("x" * 300)
    result = await async_diagnose(client, "https://h.example")
    assert result.reachable is False
    assert len(result.message) == 160


@pytest.mark.parametrize(
    ("country", "time_zone", "region"),
    [
        ("BR", "America/Sao_Paulo", "South America"),
        ("ae", "Asia/Dubai", "Middle East"),
        ("LT", "Europe/Vilnius", "Europe"),
        (None, "Australia/Sydney", "Oceania"),
        (None, "America/New_York", "North America"),
        (None, "Etc/UTC", "Europe"),
        (None, None, "Europe"),
    ],
)
def test_region_for(country: str | None, time_zone: str | None, region: str) -> None:
    """Country first, then the time zone's continent."""
    assert _region_for(country, time_zone) == region


LOCATIONS = {
    "data": [
        {"id": "fra", "region": "Europe", "country_code": "DE"},
        {"id": "vno", "region": "Europe", "country_code": "LT"},
        {"region": "Europe", "country_code": "PL"},
        {"id": "iad", "region": "North America", "country_code": "US"},
        "junk",
    ]
}


async def test_pick_region(hass: HomeAssistant, mock_client: MockClient) -> None:
    """The whole region of the home is used; same country is noted."""
    client = WatchForClient(AsyncMock(), "wf_live_x")
    mock_client.list_locations.return_value = LOCATIONS

    await hass.config.async_update(country="LT", time_zone="Europe/Vilnius")
    assert await async_pick_region(hass, client) == Region(
        "Europe", ["fra", "vno"], same_country=True
    )

    await hass.config.async_update(country="US", time_zone="America/New_York")
    region = await async_pick_region(hass, client)
    assert region == Region("North America", ["iad"], same_country=True)

    await hass.config.async_update(country="JP", time_zone="Asia/Tokyo")
    # No Asian probes: fall back to Europe.
    assert await async_pick_region(hass, client) == Region("Europe", ["fra", "vno"])

    mock_client.list_locations.return_value = {
        "data": [{"id": "syd", "region": "Oceania", "country_code": "AU"}]
    }
    assert await async_pick_region(hass, client) == Region("Oceania", ["syd"])

    mock_client.list_locations.return_value = {}
    assert await async_pick_region(hass, client) == Region("Asia", [])

    mock_client.list_locations.side_effect = WatchForError("down")
    assert await async_pick_region(hass, client) == Region("Asia")
    await hass.config.async_set_time_zone("UTC")
