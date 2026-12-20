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

0.7.2 review (round 4): each home waits a few seconds more, picked at random
once (CATCH_UP_JITTER_SECONDS), so the homes an outage reaches at once (a
region's internet, an energy provider's cloud) don't all read WatchFor in
the same second.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
import random
from typing import Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.debounce import Debouncer

from .const import LOGGER

# Long enough for the report to go out (a few seconds) and WatchFor to close
# the incident; short enough that the amber barely shows.
CATCH_UP_SECONDS: Final = 25.0
# Up to this much more, picked once per home (never in step with the others).
CATCH_UP_JITTER_SECONDS: Final = 5.0


class IncidentCatchUp:
    """One debounced refresh after watches turn OK or failing."""

    def __init__(
        self,
        hass: HomeAssistant,
        refresh: Callable[[], Awaitable[None]],
        *,
        jitter: float | None = None,
    ) -> None:
        """Refresh with `refresh`, `delay` seconds after the first turn.

        `delay`: CATCH_UP_SECONDS and `jitter` (by default a random part of
        CATCH_UP_JITTER_SECONDS, not a secret: S311 doesn't apply).
        """
        if jitter is None:
            jitter = random.uniform(0, CATCH_UP_JITTER_SECONDS)  # noqa: S311
        self.delay = CATCH_UP_SECONDS + jitter
        self._debouncer: Debouncer[Awaitable[None]] = Debouncer(
            hass,
            LOGGER,
            cooldown=self.delay,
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
