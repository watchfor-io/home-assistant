"""Show WatchFor incidents nicely in the logbook (Activity)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.logbook import LOGBOOK_ENTRY_MESSAGE, LOGBOOK_ENTRY_NAME
from homeassistant.core import Event, HomeAssistant, callback

from . import describe as texts
from .const import (
    DOMAIN,
    EVENT_INCIDENT,
    EVENT_TYPE_ACKNOWLEDGED,
    EVENT_TYPE_OPENED,
)
from .visibility import admins_only

_VERBS = {
    EVENT_TYPE_OPENED: "logbook_opened",
    EVENT_TYPE_ACKNOWLEDGED: "logbook_acknowledged",
}
_SEVERITIES = {"critical": "severity_critical", "warning": "severity_warning"}


@callback
def async_describe_events(
    hass: HomeAssistant,
    async_describe_event: Callable[
        [str, str, Callable[[Event[Any]], dict[str, str]]], None
    ],
) -> None:
    """Describe WatchFor logbook events."""

    @callback
    def describe(event: Event[Any]) -> dict[str, str]:
        # The logbook has no translation keys for event texts, so these
        # follow the system language like every other runtime text.
        data = event.data
        lang = texts.language(hass)
        verb = texts.text(lang, _VERBS.get(str(data.get("type")), "logbook_resolved"))
        severity = str(data.get("severity") or "critical")
        if key := _SEVERITIES.get(severity):
            severity = texts.text(lang, key)
        detail = data.get("detected") or data.get("message") or ""
        monitor = data.get("monitor_name") or texts.text(lang, "monitor")
        entry = hass.config_entries.async_get_entry(
            str(data.get("config_entry_id") or "")
        )
        if entry is None or admins_only(entry):
            # 0.6.7: every user reads the logbook; with "Administrators
            # only" it names no monitor and says nothing of what happened.
            # Nor for an entry that is gone (removed, set up again): the
            # recorder keeps its events for days, and its choice is unknown.
            detail = ""
            monitor = texts.text(lang, "monitor")
        message = f"{verb} ({severity})"
        if detail:
            message += f": {detail}"
        return {
            LOGBOOK_ENTRY_NAME: texts.with_brand(str(monitor)),
            LOGBOOK_ENTRY_MESSAGE: message,
        }

    async_describe_event(DOMAIN, EVENT_INCIDENT, describe)
