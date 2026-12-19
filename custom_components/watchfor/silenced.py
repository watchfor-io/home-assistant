"""Ignored & paused (0.5.0): nothing silenced during an incident gets forgotten.

One list for the dashboard's "Ignored & paused" card, in three groups:

* **muted**: "until back online" devices and "until replaced" batteries,
  and integrations left out until they're back or for some hours (0.6.5);
* **ignored**: devices, entities and integrations left out for good, and
  TVs, speakers and consoles the switch doesn't count;
* **waiting**: watches waiting for a sensor (their check paused in the home).

Each row says since when (as first seen here when nothing better is known)
and has one action. A row is *stale* when it has been so for 30 days, or a
muted device is still offline after 7 days. Stale rows bring one calm
reminder to "Needs attention"; dismissing it hides it until the set of stale
rows changes, or for 30 days at most.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
import hashlib
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from . import describe
from .addons import CONF_IGNORED_ADDONS, CONF_SNOOZED_ADDONS, UNTIL_RUNNING
from .cant_check import CONF_IGNORED_SENSORS, CONF_SNOOZED_SENSORS
from .const import (
    CONF_EXCLUDE_CONFIG_ENTRIES,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_SNOOZED_BATTERIES,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_ENTRIES,
    CONF_WATCHES,
    PRESET_DEVICE_HEALTH,
)
from .describe import entity_name
from .errorlog import CONF_IGNORED_ERROR_LOGS, CONF_SNOOZED_ERROR_LOGS, UNTIL_CALM
from .watches import CustomEvaluator, DeviceHealthEvaluator, entry_display_name

if TYPE_CHECKING:
    from .coordinator import WatchForConfigEntry
    from .extras import DashboardExtras

STALE_AFTER: Final = timedelta(days=30)
STILL_OFFLINE_AFTER: Final = timedelta(days=7)
REMINDER_QUIET: Final = timedelta(days=30)

GROUP_MUTED: Final = "muted"
GROUP_IGNORED: Final = "ignored"
GROUP_WAITING: Final = "waiting"


def _device_name(devices: dr.DeviceRegistry, device_id: str) -> str:
    device = devices.async_get(device_id)
    return str((device.name_by_user or device.name) if device else device_id)


def _offline_since(hass: HomeAssistant, device_id: str) -> datetime | None:
    """When a device went offline (every entity unavailable), else None."""
    entities = er.async_entries_for_device(er.async_get(hass), device_id)
    states = [
        state
        for e in entities
        if e.disabled_by is None and (state := hass.states.get(e.entity_id)) is not None
    ]
    if not states or any(s.state != STATE_UNAVAILABLE for s in states):
        return None
    return min(s.last_changed for s in states)


class SilencedMemo:
    """Since when each row is silenced, who did it, and the reminder's dismissal.

    Kept in the dashboard store (``DashboardExtras.data["silenced"]``).
    """

    def __init__(self, extras: DashboardExtras | None) -> None:
        """Without the store (older setups, tests) nothing is remembered."""
        self._extras = extras
        raw = extras.data.get("silenced") if extras is not None else None
        self.data: dict[str, Any] = dict(raw) if isinstance(raw, Mapping) else {}

    def _save(self) -> None:
        if self._extras is not None:
            self._extras.data["silenced"] = self.data
            self._extras.save()

    @callback
    def since(self, keys: list[str], now: datetime) -> dict[str, datetime]:
        """First-seen time of each key (new ones start now; gone ones are forgotten)."""
        seen: dict[str, str] = dict(self.data.get("since") or {})
        out: dict[str, datetime] = {}
        changed = False
        for key in keys:
            parsed = dt_util.parse_datetime(seen.get(key) or "")
            if parsed is None:
                parsed = now
                seen[key] = now.isoformat()
                changed = True
            out[key] = parsed
        for key in set(seen) - set(keys):
            del seen[key]
            changed = True
        if changed:
            self.data["since"] = seen
            by = dict(self.data.get("by") or {})
            self.data["by"] = {k: v for k, v in by.items() if k in seen}
            self._save()
        return out

    def by(self, key: str) -> str | None:
        """Who silenced it, when known (from the dashboard)."""
        value = (self.data.get("by") or {}).get(key)
        return str(value) if value else None

    @callback
    def note_by(self, key: str, who: str) -> None:
        """Remember who silenced it (the dashboard's Ignore)."""
        by = dict(self.data.get("by") or {})
        by[key] = who
        self.data["by"] = by
        self._save()

    def reminder_dismissed(self, signature: str, now: datetime) -> bool:
        """Dismissed for this very set of stale rows, within 30 days."""
        raw = self.data.get("reminder") or {}
        at = dt_util.parse_datetime(str(raw.get("at") or ""))
        return (
            raw.get("signature") == signature
            and at is not None
            and now - at < REMINDER_QUIET
        )

    @callback
    def dismiss_reminder(self, signature: str, now: datetime) -> None:
        """Hide the reminder until the stale rows change (30 days at most)."""
        self.data["reminder"] = {"signature": signature, "at": now.isoformat()}
        self._save()


def silenced_payload(
    hass: HomeAssistant, entry: WatchForConfigEntry, now: datetime | None = None
) -> dict[str, Any]:
    """The card's rows and the reminder (None when there's nothing to remind)."""
    now = now or dt_util.utcnow()
    runtime = entry.runtime_data
    options = entry.options
    devices = dr.async_get(hass)
    memo = SilencedMemo(getattr(runtime, "extras", None))
    rows: list[dict[str, Any]] = []

    def row(
        group: str, kind: str, key: str, name: str, action: str, **more: Any
    ) -> None:
        rows.append(
            {
                "group": group,
                "kind": kind,
                "key": key,
                "name": name,
                "action": action,
                **more,
            }
        )

    for device_id in options.get(CONF_SNOOZED_DEVICES) or {}:
        offline = _offline_since(hass, device_id)
        row(
            GROUP_MUTED,
            "device",
            f"dev:{device_id}",
            _device_name(devices, device_id),
            "unsnooze_device",
            id=device_id,
            offline_since=offline.isoformat() if offline else None,
            still_offline=offline is not None and now - offline >= STILL_OFFLINE_AFTER,
        )
    for entity_id in options.get(CONF_SNOOZED_BATTERIES) or {}:
        row(
            GROUP_MUTED,
            "battery",
            f"bat:{entity_id}",
            entity_name(hass, entity_id),
            "unsnooze_battery",
            id=entity_id,
        )
    for entry_id, until in (options.get(CONF_SNOOZED_ENTRIES) or {}).items():
        row(
            GROUP_MUTED,
            "integration",
            f"sni:{entry_id}",
            entry_display_name(hass, entry_id),
            "unsnooze_config_entry",
            id=entry_id,
            # "until_loaded", or when the hours are over.
            until=until,
        )
    # 0.7: a watch's sensors ignored while they can't report.
    for entity_id, until in (options.get(CONF_SNOOZED_SENSORS) or {}).items():
        row(
            GROUP_MUTED,
            "sensor",
            f"sns:{entity_id}",
            entity_name(hass, entity_id),
            "unsnooze_sensor",
            id=entity_id,
            # "until_online" (until it reports again), or when the hours are over.
            until=until,
        )
    for entity_id in options.get(CONF_IGNORED_SENSORS) or []:
        row(
            GROUP_IGNORED,
            "sensor",
            f"exs:{entity_id}",
            entity_name(hass, entity_id),
            "unignore_sensor",
            id=entity_id,
        )
    # 0.7.2, System health: integrations' error logs and apps, until they calm
    # down or run again, or for good.
    errors = runtime.heartbeats.errors
    # The apps' own names, read once (not once per app).
    app_names = (
        runtime.heartbeats.addons.own_names()
        if options.get(CONF_IGNORED_ADDONS) or options.get(CONF_SNOOZED_ADDONS)
        else {}
    )
    lang = describe.language(hass)
    for group, kind, prefix, field, action, until in (
        (
            GROUP_MUTED,
            "errors",
            "snr",
            CONF_SNOOZED_ERROR_LOGS,
            "unsnooze_error_log",
            UNTIL_CALM,
        ),
        (
            GROUP_IGNORED,
            "errors",
            "exr",
            CONF_IGNORED_ERROR_LOGS,
            "unignore_error_log",
            None,
        ),
        (
            GROUP_MUTED,
            "addon",
            "sna",
            CONF_SNOOZED_ADDONS,
            "unsnooze_addon",
            UNTIL_RUNNING,
        ),
        (GROUP_IGNORED, "addon", "exa", CONF_IGNORED_ADDONS, "unignore_addon", None),
    ):
        for key in options.get(field) or []:
            row(
                group,
                kind,
                f"{prefix}:{key}",
                errors.name_of(key, lang)
                if kind == "errors"
                else app_names.get(key, key),
                action,
                id=key,
                **({"until": until} if until else {}),
            )
    for entry_id in options.get(CONF_EXCLUDE_CONFIG_ENTRIES) or []:
        row(
            GROUP_IGNORED,
            "integration",
            f"exi:{entry_id}",
            entry_display_name(hass, entry_id),
            "include_config_entry",
            id=entry_id,
        )
    for device_id in options.get(CONF_EXCLUDE_DEVICES) or []:
        row(
            GROUP_IGNORED,
            "device",
            f"exd:{device_id}",
            _device_name(devices, device_id),
            "include_device",
            id=device_id,
        )
    for entity_id in options.get(CONF_EXCLUDE_ENTITIES) or []:
        row(
            GROUP_IGNORED,
            "entity",
            f"exe:{entity_id}",
            entity_name(hass, entity_id),
            "include_entity",
            id=entity_id,
        )
    health = runtime.heartbeats.runners.get(PRESET_DEVICE_HEALTH)
    if health is not None and isinstance(health.evaluator, DeviceHealthEvaluator):
        for device_id, name, hint in health.evaluator.media_left_out:
            row(
                GROUP_IGNORED,
                "media",
                f"med:{device_id}",
                name,
                "count_media_device",
                id=device_id,
                hint=hint,
            )
    waiting_since = {
        f"watch_{raw.get('id')}": raw.get("waiting_since")
        for raw in options.get(CONF_WATCHES) or []
    }
    for runner in runtime.heartbeats.runners.values():
        evaluator = runner.evaluator
        if isinstance(evaluator, CustomEvaluator) and evaluator.spec.waiting:
            row(
                GROUP_WAITING,
                "watch",
                f"wait:{runner.key}",
                runner.name,
                "pick",
                watch=runner.key,
                known_since=waiting_since.get(runner.key),
            )
    since = memo.since([r["key"] for r in rows], now)
    stale_keys: list[str] = []
    for r in rows:
        known = dt_util.parse_datetime(str(r.pop("known_since", None) or ""))
        when = min(filter(None, (known, since[r["key"]])))
        r["since"] = when.isoformat()
        r["by"] = memo.by(r["key"])
        r["stale"] = bool(r.get("still_offline")) or now - when >= STALE_AFTER
        if r["stale"]:
            stale_keys.append(r["key"])
    reminder = None
    if stale_keys:
        signature = hashlib.sha256("|".join(sorted(stale_keys)).encode()).hexdigest()[
            :16
        ]
        if not memo.reminder_dismissed(signature, now):
            reminder = {"count": len(stale_keys), "signature": signature}
    return {"rows": rows, "reminder": reminder}
