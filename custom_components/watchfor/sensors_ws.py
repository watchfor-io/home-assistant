"""Dashboard commands for gone sensors (0.5.0, administrators only).

``watchfor/sensors/candidates`` lists replacements for a gone sensor (best
first); ``watchfor/sensors/fix`` replaces, removes or waits for one, with the
same rules as Repairs and the options flow, then reloads the entry.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
import probatio

from .const import DOMAIN, SIGNAL_STATUS_UPDATED
from .coordinator import WatchForConfigEntry
from .fixes import ACTIONS, REPLACE, WAIT, Fix, apply_fixes, async_save
from .silenced import SilencedMemo
from .watches import CustomEvaluator
from .z2m import Z2mError


@callback
def async_setup_sensors_ws(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_candidates)
    websocket_api.async_register_command(hass, ws_fix)
    websocket_api.async_register_command(hass, ws_z2m)
    websocket_api.async_register_command(hass, ws_silenced_dismiss)


def _entry(hass: HomeAssistant, entry_id: str | None) -> WatchForConfigEntry | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED and (
            entry_id is None or entry.entry_id == entry_id
        ):
            return entry
    return None


def _named(entry: WatchForConfigEntry, watch: str, entity_id: str) -> bool:
    """The watch exists and names (or waits for) this entity."""
    runner = entry.runtime_data.heartbeats.runners.get(watch)
    evaluator = runner.evaluator if runner else None
    if not isinstance(evaluator, CustomEvaluator):
        return False
    waiting = {str(w["entity_id"]) for w in evaluator.spec.waiting_for}
    return entity_id in evaluator.watched() or entity_id in waiting


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/sensors/candidates",
        probatio.Optional("entry_id"): str,
        probatio.Required("watch"): str,
        probatio.Required("entity_id"): str,
        probatio.Optional("limit", default=6): probatio.All(
            int, probatio.Range(min=1, max=50)
        ),
    }
)
@callback
def ws_candidates(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Sensors that could take a gone one's place, best first."""
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None or not _named(entry, msg["watch"], msg["entity_id"]):
        connection.send_error(msg["id"], "not_found", "No such watch or sensor")
        return
    gone = entry.runtime_data.heartbeats.gone
    found = gone.candidates(msg["watch"], msg["entity_id"], limit=msg["limit"])
    connection.send_result(
        msg["id"],
        {
            "candidates": [c.as_dict() for c in found if c.score > 0]
            or [c.as_dict() for c in found]
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/sensors/fix",
        probatio.Optional("entry_id"): str,
        probatio.Required("watch"): str,
        probatio.Required("entity_id"): str,
        probatio.Required("action"): probatio.In(ACTIONS),
        probatio.Optional("replacement"): str,
    }
)
@callback
def ws_fix(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Replace, remove or wait for one sensor of a watch; the entry reloads."""
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None or not _named(entry, msg["watch"], msg["entity_id"]):
        connection.send_error(msg["id"], "not_found", "No such watch or sensor")
        return
    replacement = msg.get("replacement")
    if msg["action"] == REPLACE and (
        not replacement or hass.states.get(replacement) is None
    ):
        connection.send_error(msg["id"], "invalid_format", "Pick a sensor that exists")
        return
    gone = entry.runtime_data.heartbeats.gone
    snapshot = (
        gone.memory.snapshots.get(msg["entity_id"]) if msg["action"] == WAIT else None
    )
    fixes = [Fix(msg["watch"], msg["entity_id"], msg["action"], replacement, snapshot)]
    options, done = apply_fixes(entry.options, fixes, hass=hass)
    who = connection.user.name if connection.user else "?"
    async_save(
        hass, entry, options, done, who=f"WatchFor dashboard, {who}", fixes=fixes
    )
    connection.send_result(msg["id"], {"changed": done})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/z2m/availability",
        probatio.Optional("entry_id"): str,
        probatio.Required("action"): probatio.In(["enable", "restart", "dismiss"]),
    }
)
@websocket_api.async_response
async def ws_z2m(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The card's Zigbee2MQTT Availability tip: turn on, restart, not now."""
    entry = _entry(hass, msg.get("entry_id"))
    tip = entry.runtime_data.heartbeats.z2m if entry else None
    if tip is None or tip.state is None:
        connection.send_error(msg["id"], "not_found", "Zigbee2MQTT not found")
        return
    who = f"{connection.user.name if connection.user else '?'} (WatchFor dashboard)"
    try:
        if msg["action"] == "enable":
            restart = await tip.async_enable(who)
            connection.send_result(msg["id"], {"restart_required": restart})
            return
        if msg["action"] == "restart":
            await tip.async_restart(who)
        else:
            tip.dismiss()
    except Z2mError as err:
        connection.send_error(msg["id"], "z2m_failed", str(err))
        return
    connection.send_result(msg["id"], {"restart_required": False})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "watchfor/silenced/dismiss",
        probatio.Optional("entry_id"): str,
        probatio.Required("signature"): str,
    }
)
@callback
def ws_silenced_dismiss(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Hide the "silenced for a while" reminder until the set changes (30 days at most)."""
    entry = _entry(hass, msg.get("entry_id"))
    if entry is None:
        connection.send_error(msg["id"], "not_found", "WatchFor isn't loaded")
        return
    SilencedMemo(entry.runtime_data.extras).dismiss_reminder(
        msg["signature"], dt_util.utcnow()
    )
    async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)
    connection.send_result(msg["id"], {"dismissed": msg["signature"]})
