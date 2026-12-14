"""What the dashboard's "Needs attention" card adds when all is clear.

Coming up (maintenance windows; certificates and domains come with the
monitors), recently (the last resolved incident; backups come with their
watch) and one tip for something not used yet. Only from data the
integration already has: no extra requests to WatchFor.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
import json
import time
from typing import Any, Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import Incident, MaintenanceWindow
from .calendar import occurrences
from .const import DOMAIN

EXTRAS_VERSION: Final = 1
EXTRAS_SAVE_DELAY: Final = 5
# Tips the card can show (one at a time); "dismissed" keeps them away.
TIP_IDS: Final = ("flash_lights", "announce", "battery_watch", "sensor_groups")
# Maintenance windows starting within this long are "coming up".
MAINTENANCE_HORIZON: Final = timedelta(days=14)
MAX_MAINTENANCE: Final = 5
# Automations are looked at no more often than this (the payload is built often).
USAGE_TTL_SECONDS: Final = 60.0
BLUEPRINT_FLASH: Final = "watchfor/flash_lights.yaml"
BLUEPRINT_ANNOUNCE: Final = "watchfor/announce_incidents.yaml"
SPEAKER_WORDS: Final = (
    "tts.",
    "assist_satellite.",
    "announce",
    "media_player.play_media",
)


def extras_key(entry_id: str) -> str:
    """Storage key of an entry's dashboard extras."""
    return f"{DOMAIN}.{entry_id}.dashboard"


async def async_remove_extras(hass: HomeAssistant, entry_id: str) -> None:
    """Delete what the dashboard remembered (entry removed)."""
    await Store[dict[str, Any]](
        hass, EXTRAS_VERSION, extras_key(entry_id)
    ).async_remove()


class DashboardExtras:
    """Dismissed tips and the last resolved incident, kept across restarts."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Nothing is read until async_load."""
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, EXTRAS_VERSION, extras_key(entry_id)
        )
        self.data: dict[str, Any] = {}
        self._usage: dict[str, bool] = {}
        self._usage_at = 0.0

    async def async_load(self) -> None:
        """Read what was saved (a damaged file reads as nothing)."""
        data = await self._store.async_load()
        self.data = data if isinstance(data, dict) else {}

    @property
    def dismissed(self) -> list[str]:
        """The tips someone closed with ✕ (for every user and device)."""
        raw = self.data.get("dismissed_tips")
        return [t for t in raw if t in TIP_IDS] if isinstance(raw, list) else []

    @callback
    def dismiss(self, tip: str) -> bool:
        """Close a tip for good; False when it was closed already."""
        if tip in self.dismissed:
            return False
        self.data["dismissed_tips"] = [*self.dismissed, tip]
        self._save()
        return True

    @property
    def last_resolved(self) -> dict[str, Any] | None:
        """The incident seen resolving last (any monitor of the organization)."""
        raw = self.data.get("last_resolved")
        return dict(raw) if isinstance(raw, Mapping) else None

    @callback
    def resolved(self, incident: Incident, url: str | None) -> None:
        """Remember an incident WatchFor just resolved."""
        self.data["last_resolved"] = {
            "id": incident.id,
            "title": incident.title,
            "monitor_id": incident.monitor_id,
            "monitor_name": incident.monitor_name,
            "started_at": incident.started_at.isoformat()
            if incident.started_at
            else None,
            "resolved_at": (incident.resolved_at or dt_util.utcnow()).isoformat(),
            "url": url,
        }
        self._save()

    def usage(self, device_ids: set[str]) -> dict[str, bool]:
        """What the automations already do with WatchFor (cached a minute)."""
        now = time.monotonic()
        if not self._usage or now - self._usage_at >= USAGE_TTL_SECONDS:
            self._usage = automation_usage(self.hass, device_ids)
            self._usage_at = now
        return self._usage

    def _save(self) -> None:
        self._store.async_delay_save(lambda: self.data, EXTRAS_SAVE_DELAY)

    save = _save


def automation_usage(hass: HomeAssistant, device_ids: set[str]) -> dict[str, bool]:
    """Automations that react to WatchFor, and whether any flashes or speaks.

    WatchFor's in an automation: a WatchFor blueprint, a WatchFor device, or
    "watchfor" anywhere in it (the watchfor_incident event, its actions).
    """
    from homeassistant.components.automation.const import (  # noqa: PLC0415
        DATA_COMPONENT,
    )

    found = {"automations": False, "flash": False, "announce": False}
    component = hass.data.get(DATA_COMPONENT)
    for automation in component.entities if component is not None else ():
        blueprint = str(getattr(automation, "referenced_blueprint", None) or "")
        devices = getattr(automation, "referenced_devices", None) or set()
        raw = getattr(automation, "raw_config", None)
        text = json.dumps(raw, default=str).casefold() if raw else ""
        if not (
            blueprint.startswith("watchfor/")
            or devices & device_ids
            or "watchfor" in text
        ):
            continue
        found["automations"] = True
        if blueprint == BLUEPRINT_FLASH or "light." in text:
            found["flash"] = True
        if blueprint == BLUEPRINT_ANNOUNCE or any(w in text for w in SPEAKER_WORDS):
            found["announce"] = True
    return found


def upcoming_maintenance(
    windows: Iterable[MaintenanceWindow],
    monitor_ids: set[str],
    monitor_tags: set[str],
    now: datetime,
    dashboard_url: str | None,
) -> list[dict[str, Any]]:
    """Maintenance windows starting soon for monitors shown in Home Assistant."""
    out: list[dict[str, Any]] = []
    for window in windows:
        if window.state in ("active", "completed", "disabled"):
            continue
        ids = [i for i in window.monitor_ids if i in monitor_ids]
        if not ids and not set(window.monitor_tags) & monitor_tags:
            continue
        upcoming = [
            e
            for e in occurrences(window, now, now + MAINTENANCE_HORIZON)
            if e.start >= now
        ]
        if not upcoming:
            continue
        out.append(
            {
                "id": window.id,
                "name": window.name,
                "starts_at": upcoming[0].start.isoformat(),
                "duration_minutes": window.duration_minutes,
                "monitor_ids": ids,
                "url": dashboard_url,
            }
        )
    out.sort(key=lambda w: str(w["starts_at"]))
    return out[:MAX_MAINTENANCE]
