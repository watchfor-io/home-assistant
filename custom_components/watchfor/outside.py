"""Outside-in checks of the home's public address + nearest probe region.

Before proposing monitors we ask WatchFor's probes whether this Home
Assistant is reachable from the internet at all. Most homes are not (and
that is fine); for those that are, we offer an HTTPS check and a
certificate check from the probe region closest to the home.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import ipaddress
from typing import Any, Final
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant

from .api import WatchForClient, WatchForError

REGION_BY_TZ_PREFIX: Final = {
    "Europe": "Europe",
    "Africa": "Africa",
    "Asia": "Asia",
    "Australia": "Oceania",
    "Pacific": "Oceania",
    "America": "North America",
    "Atlantic": "Europe",
    "Indian": "Asia",
}
SOUTH_AMERICA: Final = frozenset(
    {"AR", "BO", "BR", "CL", "CO", "EC", "GY", "PE", "PY", "SR", "UY", "VE"}
)
MIDDLE_EAST: Final = frozenset(
    {"AE", "BH", "IL", "IQ", "IR", "JO", "KW", "LB", "OM", "QA", "SA", "SY", "TR", "YE"}
)


@dataclass(slots=True)
class Region:
    """The probe region closest to the home."""

    name: str
    location_ids: list[str] = field(default_factory=list)
    same_country: bool = False


@dataclass(slots=True)
class Diagnosis:
    """Result of the outside-in reachability check."""

    url: str | None
    reachable: bool
    message: str


def public_url(hass: HomeAssistant) -> str | None:
    """Return the home's internet address if one is configured and public."""
    candidates: list[str] = []
    if hass.config.external_url:
        candidates.append(hass.config.external_url)
    try:
        from homeassistant.components import cloud  # noqa: PLC0415

        if "cloud" in hass.config.components and cloud.async_active_subscription(hass):
            candidates.append(cloud.async_remote_ui_url(hass))
    except Exception:  # noqa: BLE001 - Link not set up or remote UI off
        pass
    for url in candidates:
        if _is_public(url):
            return url.rstrip("/")
    return None


def _is_public(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host:
        return False
    if host == "localhost" or host.endswith((".local", ".lan", ".home", ".internal")):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return "." in host
    return address.is_global


async def async_diagnose(client: WatchForClient, url: str | None) -> Diagnosis:
    """Ask a WatchFor probe whether the URL answers from the internet."""
    if url is None:
        return Diagnosis(None, False, "no_public_url")
    try:
        result = await client.run_diagnostic("http-headers", {"target": url})
    except WatchForError as err:
        return Diagnosis(url, False, err.message[:160])
    if result.get("success"):
        return Diagnosis(url, True, "ok")
    return Diagnosis(url, False, str(result.get("error") or "unreachable")[:160])


def _region_for(country: str | None, time_zone: str | None) -> str:
    if country:
        if country.upper() in SOUTH_AMERICA:
            return "South America"
        if country.upper() in MIDDLE_EAST:
            return "Middle East"
    prefix = (time_zone or "").split("/", 1)[0]
    return REGION_BY_TZ_PREFIX.get(prefix, "Europe")


async def async_pick_region(hass: HomeAssistant, client: WatchForClient) -> Region:
    """Pick the closest region and all of its locations (a whole region)."""
    country = (hass.config.country or "").upper() or None
    wanted = _region_for(country, str(hass.config.time_zone))
    try:
        payload = await client.list_locations()
    except WatchForError:
        return Region(wanted)
    rows: list[dict[str, Any]] = [
        r for r in payload.get("data") or [] if isinstance(r, dict)
    ]
    by_region: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_region.setdefault(str(row.get("region") or ""), []).append(row)
    if country:
        for row in rows:
            if str(row.get("country_code") or "").upper() == country:
                region = str(row.get("region") or wanted)
                return Region(
                    region,
                    [str(r["id"]) for r in by_region.get(region, []) if r.get("id")],
                    same_country=True,
                )
    if wanted not in by_region and by_region:
        wanted = "Europe" if "Europe" in by_region else next(iter(by_region))
    return Region(
        wanted, [str(r["id"]) for r in by_region.get(wanted, []) if r.get("id")]
    )
