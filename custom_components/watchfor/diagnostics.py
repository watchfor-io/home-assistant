"""Diagnostics (keys, tokens and ping URLs redacted)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .addons import CONF_IGNORED_ADDONS, CONF_SNOOZED_ADDONS
from .coordinator import WatchForConfigEntry
from .home import async_get_home_pinger

TO_REDACT = {
    CONF_API_KEY,
    # 0.6.x's sensor groups salt, kept for a downgrade.
    "sensor_key_salt",
    "token",
    "access_token",
    "refresh_token",
    "ping_url",
    "client_id",
    "target",
    "entity_id",
    "url",
    # 0.7.2: apps' slugs (a local app's can be personal: "local_grandma").
    CONF_IGNORED_ADDONS,
    CONF_SNOOZED_ADDONS,
}


def _online(hass: HomeAssistant, entry_id: str) -> dict[str, Any] | None:
    """The home's alive ping (None without a home)."""
    pinger = async_get_home_pinger(hass, entry_id)
    if pinger is None:
        return None
    return {
        "pings_sent": pinger.pings_sent,
        "last_ping": pinger.last_ping.isoformat() if pinger.last_ping else None,
        "last_error": pinger.last_error,
        "missing": pinger.missing,
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WatchForConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    runtime = entry.runtime_data
    coordinator = runtime.coordinator
    data = coordinator.data
    plan = coordinator.plan
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "can_write": runtime.can_write,
        "access": runtime.access,
        "plan": asdict(plan) if plan else None,
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval_s": coordinator.update_interval.total_seconds()
            if coordinator.update_interval
            else None,
            "requests_sent": runtime.client.request_count,
            "rate_limit_remaining": runtime.client.rate_limit_remaining,
        },
        "snapshot": {
            "summary": asdict(data.summary) if data else None,
            "monitors": len(data.monitors) if data else 0,
            "problem_monitors": len(data.problem_monitors) if data else 0,
            "hosts": len(data.hosts) if data else 0,
            "open_incidents": len(data.incidents) if data else 0,
            "metrics": len(data.metrics) if data else 0,
            "maintenance_windows": len(data.maintenance) if data else 0,
            "truncated": data.monitors_truncated if data else False,
        },
        "watches": [
            {
                "key": runner.key,
                "kind": runner.kind,
                "state": runner.state,
                "problems": runner.result.problems if runner.result else None,
            }
            for runner in runtime.heartbeats.runners.values()
        ],
        "online_heartbeat": _online(hass, entry.entry_id),
        "home": runtime.heartbeats.home.diagnostics(),
    }
