"""Read WatchFor again soon after a watch turns OK or failing (0.7).

A watch that was failing has an incident in WatchFor; the home's report says
it is OK again and WatchFor closes it. Until the next poll the card would
show the watch OK with its incident still open (amber). So once a watch's
verdict turns OK, the coordinator refreshes about 25 seconds later: one
refresh however many watches turned OK meanwhile. 0.7.2 QA: the same once a
watch turns failing (WatchFor opens its incident), so Open incidents never
says "None" while the watch's dialog already lists it; 0.7.2 QA final: and
once any check turns into a problem WatchFor is told of (can't check, a
sensor gone, a Zigbee outage), from whatever it was before (also "not
checked"), except its first verdict since the start.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.debounce import Debouncer

from .const import LOGGER

# Long enough for the report to go out (a few seconds) and WatchFor to close
# the incident; short enough that the amber barely shows.
CATCH_UP_SECONDS: Final = 25.0


class IncidentCatchUp:
    """One debounced refresh after watches turn OK or failing."""

    def __init__(
        self, hass: HomeAssistant, refresh: Callable[[], Awaitable[None]]
    ) -> None:
        """Refresh with `refresh`, CATCH_UP_SECONDS after the first turn."""
        self._debouncer: Debouncer[Awaitable[None]] = Debouncer(
            hass,
            LOGGER,
            cooldown=CATCH_UP_SECONDS,
            immediate=False,
            function=refresh,
        )

    @callback
    def watch_ok(self) -> None:
        """A watch turned OK: refresh soon (coalesced with any other)."""
        self._debouncer.async_schedule_call()

    @callback
    def watch_failing(self) -> None:
        """A watch turned failing: refresh soon, the same way (0.7.2 QA)."""
        self._debouncer.async_schedule_call()

    @callback
    def stop(self) -> None:
        """Entry unload: nothing more."""
        self._debouncer.async_shutdown()
