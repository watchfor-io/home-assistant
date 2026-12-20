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
dashboard is opened.
"""

from __future__ import annotations

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, callback

from . import describe

# One note per install, whichever organization was set up.
NOTICE_DASHBOARD = "watchfor_add_dashboard"
DASHBOARDS_PATH = "/config/lovelace/dashboards"


@callback
def async_show_dashboard_tip(hass: HomeAssistant) -> None:
    """After setup: how to add the WatchFor dashboard (dismissable)."""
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
