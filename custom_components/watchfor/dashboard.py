"""The WatchFor dashboard: how to add it.

The card registers a dashboard strategy (``custom:watchfor``), so WatchFor
is in Settings › Dashboards › Add dashboard like Home Assistant's own
dashboards: picked there, it builds itself from the organization and the
home, and stays the person's to edit, move or delete.

WatchFor never creates, changes or deletes a dashboard itself (0.7.3, HACS
review: Lovelace's dashboards collection is private to Home Assistant).
A dashboard an earlier version added in the sidebar is the person's now and
stays as it is, also when WatchFor is removed.

After setup a note says how to add it, with a link to Settings ›
Dashboards. It goes away when dismissed, or by itself once the WatchFor
dashboard is opened (by anyone: the dashboard is there).

0.7.4: never after setup while a WatchFor dashboard is known to be there:
one was opened on this install (remembered until the last organization is
removed), or an earlier version added one in the sidebar (its id is in an
entry's data). The card dismisses the note too wherever it runs: on a page
that opened a WatchFor dashboard before the note came (the tab left open),
and when it finds one in Settings › Dashboards (frontend/src/dashboard-note.ts,
Home Assistant's own dashboard commands, as the signed-in person).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from . import describe
from .const import DOMAIN, LEGACY_DASHBOARD_KEYS

# One note per install, whichever organization was set up.
NOTICE_DASHBOARD = "watchfor_add_dashboard"
DASHBOARDS_PATH = "/config/lovelace/dashboards"
# 0.7.4: when a WatchFor dashboard was first opened on this install.
STORE_KEY = f"{DOMAIN}.dashboard"
STORE_VERSION = 1
DATA_DASHBOARD: HassKey[dict[str, Any]] = HassKey(f"{DOMAIN}_dashboard")


async def _seen(hass: HomeAssistant) -> dict[str, Any]:
    """What this install remembers of its WatchFor dashboards (loaded once)."""
    if (seen := hass.data.get(DATA_DASHBOARD)) is None:
        store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, STORE_KEY)
        stored = await store.async_load()
        # Two pages asking at once: the first one loaded is kept.
        seen = hass.data.setdefault(
            DATA_DASHBOARD,
            {
                "store": store,
                "opened": stored.get("opened") if isinstance(stored, dict) else None,
            },
        )
    return seen


async def async_dashboard_known(hass: HomeAssistant) -> bool:
    """A WatchFor dashboard is known to be there (opened here, or an earlier version's)."""
    if any(
        entry.data.get(LEGACY_DASHBOARD_KEYS[0])
        for entry in hass.config_entries.async_entries(DOMAIN)
    ):
        return True
    return bool((await _seen(hass))["opened"])


async def async_show_dashboard_tip(hass: HomeAssistant) -> None:
    """After setup: how to add the WatchFor dashboard (dismissable).

    Not while one is known to be there (0.7.4).
    """
    if await async_dashboard_known(hass):
        return
    lang = describe.language(hass)
    persistent_notification.async_create(
        hass,
        describe.text(lang, "dashboard_tip", path=DASHBOARDS_PATH),
        title=describe.text(lang, "dashboard_tip_title"),
        notification_id=NOTICE_DASHBOARD,
    )


@callback
def async_dismiss_dashboard_tip(hass: HomeAssistant) -> None:
    """The dashboard is open (or WatchFor removed): the note has done its job."""
    persistent_notification.async_dismiss(hass, NOTICE_DASHBOARD)


async def async_dashboard_opened(hass: HomeAssistant) -> None:
    """A WatchFor dashboard is on screen (or found): the note goes, and stays away.

    Remembered, so a later setup (another organization) says nothing.
    """
    async_dismiss_dashboard_tip(hass)
    seen = await _seen(hass)
    if seen["opened"]:
        return
    seen["opened"] = dt_util.utcnow().isoformat()
    await seen["store"].async_save({"opened": seen["opened"]})


async def async_forget_dashboard(hass: HomeAssistant) -> None:
    """The last organization removed: the note goes, and what was remembered.

    Set up again, the note comes back (the dashboard may have gone with it);
    the card dismisses it if a WatchFor dashboard is still there.
    """
    async_dismiss_dashboard_tip(hass)
    seen = await _seen(hass)
    seen["opened"] = None
    await seen["store"].async_remove()
