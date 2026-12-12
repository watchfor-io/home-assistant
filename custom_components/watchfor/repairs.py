"""Repair flows: re-create a WatchFor monitor that was deleted in WatchFor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
import probatio

from .api import WatchForError
from .const import CONF_HEARTBEATS, DOMAIN
from .heartbeats import async_create_heartbeat
from .watches import WatchSpec


class RecreateHeartbeatFlow(RepairsFlow):
    """Create the heartbeat monitor again and reload the entry."""

    def __init__(self, entry_id: str, key: str, watch: str) -> None:
        """Remember which watch to fix."""
        self.entry_id = entry_id
        self.key = key
        self.watch = watch

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Start."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Confirm and re-create."""
        if user_input is None:
            return self.async_show_form(
                step_id="confirm",
                data_schema=probatio.Schema({}),
                description_placeholders={"watch": self.watch},
            )
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not loaded"}
            )
        spec = next(
            (
                WatchSpec.from_dict(w)
                for w in entry.options.get("watches") or []
                if WatchSpec.from_dict(w).key == self.key
            ),
            None,
        )
        try:
            ref = await async_create_heartbeat(
                self.hass,
                entry.runtime_data.client,
                entry.options,
                key=self.key,
                spec=spec,
            )
        except WatchForError as err:
            return self.async_abort(
                reason="failed", description_placeholders={"error": err.message[:200]}
            )
        heartbeats = dict(entry.data.get(CONF_HEARTBEATS) or {})
        heartbeats[self.key] = ref
        self.hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_HEARTBEATS: heartbeats}
        )
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create the fix flow for a heartbeat_missing issue."""
    data = data or {}
    return RecreateHeartbeatFlow(
        str(data.get("entry_id")),
        str(data.get("key")),
        str(data.get("watch", data.get("key"))),
    )


__all__ = ["DOMAIN", "async_create_fix_flow"]
