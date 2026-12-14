"""Diagnostics (keys, tokens and ping URLs redacted)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .const import CONF_SENSOR_KEY_SALT
from .coordinator import WatchForConfigEntry
from .heartbeats import HeartbeatManager, Runner, async_get_alive_pinger
from .sensor_groups import timestamp

TO_REDACT = {
    CONF_API_KEY,
    CONF_SENSOR_KEY_SALT,
    "token",
    "access_token",
    "refresh_token",
    "ping_url",
    "client_id",
    "target",
    "entity_id",
    "url",
}


def _online(hass: HomeAssistant, entry_id: str) -> dict[str, Any] | None:
    pinger = async_get_alive_pinger(hass, entry_id)
    if pinger is None:
        return None
    return {
        "pings_sent": pinger.pings_sent,
        "last_ping": pinger.last_ping.isoformat() if pinger.last_ping else None,
        "last_error": pinger.last_error,
        "missing": pinger.missing,
    }


def _sensor_groups(heartbeats: HeartbeatManager, runner: Runner) -> dict[str, Any]:
    """Sensor groups of one watch: what WatchFor said, what is sent (counts)."""
    groups = heartbeats.capabilities.advertised(runner.monitor_id)
    return {
        "values_capable": heartbeats.values_capable(runner),
        "advertised": groups.as_dict() if groups else None,
        "values": runner.values.diagnostics() if runner.values else None,
        "refused_for_s": max(round(runner.values_blocked_until - timestamp()), 0),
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
                "last_ping": runner.last_ping.isoformat() if runner.last_ping else None,
                "last_error": runner.last_error,
                "missing": runner.missing,
                "sensor_groups": _sensor_groups(runtime.heartbeats, runner),
            }
            for runner in runtime.heartbeats.runners.values()
        ],
        "pings_sent": runtime.heartbeats.pings_sent,
        "online_heartbeat": _online(hass, entry.entry_id),
        "home": runtime.heartbeats.home.diagnostics(),
    }
