"""Repair flows: re-create a deleted heartbeat monitor; an integration that looks abandoned."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
import probatio

from .abandoned import ISSUE_PREFIX, keep_watching, stop_watching
from .api import WatchForError
from .const import CONF_HEARTBEATS, DOMAIN, SIGNAL_STATUS_UPDATED
from .heartbeats import async_create_heartbeat
from .watches import WatchSpec

LOGGER = logging.getLogger(__name__)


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
                min_period=entry.runtime_data.heartbeats.plan_heartbeat_min(),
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


class AbandonedIntegrationFlow(RepairsFlow):
    """'Looks like you stopped using <integration>': stop or keep watching it.

    Only WatchFor's own options change; the other integration is never deleted
    or disabled (Home Assistant's own Delete/Disable also clears this).
    """

    def __init__(self, entry_id: str, domain: str, name: str) -> None:
        """Remember the integration."""
        self.entry_id = entry_id
        self.domain = domain
        self.name = name

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Ask what to do."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["stop_watching", "keep_watching"],
            description_placeholders={"name": self.name, "domain": self.domain},
        )

    def _entry(self) -> Any:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        return entry if entry is not None and entry.domain == DOMAIN else None

    async def async_step_stop_watching(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Leave the integration out of device health, then reload."""
        if (entry := self._entry()) is None:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not found"}
            )
        self.hass.config_entries.async_update_entry(
            entry, options=stop_watching(entry.options, self.domain)
        )
        LOGGER.info(
            "Options changed from Repairs: device health no longer watches %s",
            self.domain,
        )
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(data={})

    async def async_step_keep_watching(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Remember the answer; no reload needed."""
        if (entry := self._entry()) is None:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not found"}
            )
        self.hass.config_entries.async_update_entry(
            entry, options=keep_watching(entry.options, self.domain)
        )
        LOGGER.info(
            "Options changed from Repairs: keep watching %s (not suggested again)",
            self.domain,
        )
        async_dispatcher_send(self.hass, SIGNAL_STATUS_UPDATED)
        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create the fix flow for a heartbeat_missing or abandoned_integration issue."""
    data = data or {}
    if issue_id.startswith(ISSUE_PREFIX):
        return AbandonedIntegrationFlow(
            str(data.get("entry_id")), str(data.get("domain")), str(data.get("name"))
        )
    return RecreateHeartbeatFlow(
        str(data.get("entry_id")),
        str(data.get("key")),
        str(data.get("watch", data.get("key"))),
    )


__all__ = ["DOMAIN", "async_create_fix_flow"]
