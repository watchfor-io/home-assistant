"""Unexpected restarts (0.7): Home Assistant started without a clean stop.

Each entry keeps one flag in a store of its own. "Clean" is written at once
(never the delayed save: a container's 10-second stop would lose it, and
every restart would look like a crash) when Home Assistant stops or the
entry unloads, and taken back right after a start. A start that finds it
not clean was unexpected: a power cut, a crash, a pulled plug.

Only the first setup of an entry since Home Assistant started counts (also
one that retried until the internet came back after a power cut): a reload
never does, and neither does a fresh install or an upgrade from 0.6.x
(nothing stored yet). Two or more within 24 hours are a System health warning; a
single one is a logbook line. Only the times are kept.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Final

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import describe
from .const import DOMAIN, LOGGER

STORE_VERSION: Final = 1
# The unexpected restarts that count (older ones are forgotten).
RESTARTS_WINDOW: Final = timedelta(hours=24)
# Home Assistant's own logbook entry (the logbook integration listens).
EVENT_LOGBOOK_ENTRY: Final = "logbook_entry"
# The entries set up since Home Assistant started (in this process only).
DATA_SET_UP: Final = f"{DOMAIN}_set_up_since_start"


@callback
def first_setup(hass: HomeAssistant, entry_id: str) -> bool:
    """Whether it is the entry's first setup since Home Assistant started.

    A setup that retried until after the start (no internet yet after a
    power cut) is still the first one; a reload or an options change is not.
    """
    seen: set[str] = hass.data.setdefault(DATA_SET_UP, set())
    first = entry_id not in seen
    seen.add(entry_id)
    return first


def store_key(entry_id: str) -> str:
    """Storage key of an entry's restart record."""
    return f"{DOMAIN}.{entry_id}.restarts"


class RestartTracker:
    """Whether the last stop was clean, and the unexpected restarts of a day."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Nothing is read until ``async_start``."""
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, store_key(entry_id)
        )
        self.unclean: list[datetime] = []
        self._unsub: CALLBACK_TYPE | None = None
        self._clean = False

    async def async_start(self, *, starting: bool) -> None:
        """Read the last stop; from now on unclean until a clean stop.

        ``starting``: this entry's first setup since Home Assistant started
        (only then does an unclean flag mean an unexpected restart).
        """
        data = await self._store.async_load()
        now = dt_util.utcnow()
        if isinstance(data, dict):
            times = data.get("unclean")
            self.unclean = [
                when
                for raw in (times if isinstance(times, list) else [])
                if (when := dt_util.parse_datetime(str(raw))) is not None
                and now - when < RESTARTS_WINDOW
            ]
            if starting and data.get("clean") is False:
                LOGGER.warning(
                    "Home Assistant started again without a clean stop "
                    "(a power cut or a crash?)"
                )
                self.unclean.append(now)
                self._log()
        # A plain listener: its remover stays valid after the event fired.
        self._unsub = self.hass.bus.async_listen(
            EVENT_HOMEASSISTANT_STOP, self._async_on_stop
        )
        await self._async_save(clean=False)

    def recent(self, now: datetime) -> list[datetime]:
        """The unexpected restarts of the last 24 hours."""
        return [when for when in self.unclean if now - when < RESTARTS_WINDOW]

    async def _async_on_stop(self, _: Event[Any]) -> None:
        await self.async_clean_stop()

    async def async_clean_stop(self) -> None:
        """Home Assistant stops, or the entry unloads: a clean stop, saved now."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if not self._clean:
            await self._async_save(clean=True)

    async def _async_save(self, *, clean: bool) -> None:
        self._clean = clean
        await self._store.async_save(
            {"clean": clean, "unclean": [when.isoformat() for when in self.unclean]}
        )

    @callback
    def _log(self) -> None:
        """One unexpected restart: a line in the logbook, nothing more."""
        lang = describe.language(self.hass)
        self.hass.bus.async_fire(
            EVENT_LOGBOOK_ENTRY,
            {
                "name": "Home Assistant",
                "message": describe.text(lang, "restart_unexpected_log"),
                "domain": DOMAIN,
            },
        )


async def async_remove_restarts(hass: HomeAssistant, entry_id: str) -> None:
    """The record of a removed entry goes with it."""
    store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, store_key(entry_id))
    await store.async_remove()
