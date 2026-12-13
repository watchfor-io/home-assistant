"""The three fixes for a sensor that left Home Assistant (0.5.0).

*Replace* puts another sensor in its place, *Remove* drops it from the
watch, *Wait* drops it but remembers it, so the watch can take a matching
sensor later; a watch with nothing left to check waits for a sensor (quiet,
its WatchFor monitor paused, history kept). The same functions serve the
dashboard, Repairs and the options flow, so a fix reads the same everywhere.
Everything here only changes options; the caller reloads.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import logging
from typing import Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import CONF_WATCHES, DOMAIN

LOGGER = logging.getLogger(__name__)

REPLACE: Final = "replace"
REMOVE: Final = "remove"
WAIT: Final = "wait"
ACTIONS: Final = (REPLACE, REMOVE, WAIT)


@dataclass(frozen=True, slots=True)
class Fix:
    """One fix: which watch, which sensor, what to do (and with what)."""

    key: str
    entity_id: str
    action: str
    replacement: str | None = None
    # What is known about the gone sensor (kept while the watch waits).
    snapshot: Mapping[str, Any] | None = None


def _ids(target: Mapping[str, Any]) -> list[str]:
    value = target.get("entity_id")
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value or []]


def _has_more(target: Mapping[str, Any], integration: str) -> bool:
    """Anything left to watch besides single entities (devices, areas, …)."""
    return bool(integration) or any(
        target.get(key) for key in ("device_id", "area_id", "floor_id", "label_id")
    )


def apply_fixes(
    options: Mapping[str, Any], fixes: Iterable[Fix]
) -> tuple[dict[str, Any], list[str]]:
    """New options with the fixes applied, and what changed (for the log)."""
    by_key: dict[str, list[Fix]] = {}
    for fix in fixes:
        by_key.setdefault(fix.key, []).append(fix)
    watches: list[dict[str, Any]] = []
    done: list[str] = []
    for raw in options.get(CONF_WATCHES) or []:
        watch = dict(raw)
        key = f"watch_{watch.get('id')}"
        todo = by_key.get(key)
        if not todo:
            watches.append(watch)
            continue
        target = dict(watch.get("target") or {})
        ids = _ids(target)
        waiting_for = [dict(w) for w in watch.get("waiting_for") or []]
        for fix in todo:
            waiting_for = [
                w for w in waiting_for if w.get("entity_id") != fix.entity_id
            ]
            if fix.action == REPLACE and fix.replacement:
                if fix.entity_id in ids:
                    ids[ids.index(fix.entity_id)] = fix.replacement
                elif fix.replacement not in ids:
                    ids.append(fix.replacement)
                # Picked twice (two gone sensors, one new one): once.
                ids = list(dict.fromkeys(ids))
                done.append(f"{watch.get('name')}: {fix.entity_id} → {fix.replacement}")
                continue
            if fix.entity_id in ids:
                ids.remove(fix.entity_id)
            if fix.action == WAIT:
                waiting_for.append(
                    {**dict(fix.snapshot or {}), "entity_id": fix.entity_id}
                )
                done.append(
                    f"{watch.get('name')}: waits for a sensor instead of {fix.entity_id}"
                )
            else:
                done.append(f"{watch.get('name')}: {fix.entity_id} removed")
        target["entity_id"] = ids
        if not ids:
            target.pop("entity_id")
        watch["target"] = target
        watch["waiting_for"] = waiting_for
        if not waiting_for:
            watch.pop("waiting_for")
        # Nothing left to check: the watch waits for a sensor (an empty watch).
        was_waiting = bool(watch.get("waiting"))
        watch["waiting"] = not ids and not _has_more(
            target, str(watch.get("integration") or "")
        )
        if watch["waiting"] and not was_waiting:
            watch["waiting_since"] = dt_util.utcnow().isoformat()
        elif not watch["waiting"]:
            watch.pop("waiting_since", None)
        watches.append(watch)
    return {**options, CONF_WATCHES: watches}, done


def follow_renames(
    options: Mapping[str, Any], renames: Mapping[str, str]
) -> tuple[dict[str, Any], list[str]]:
    """Entity ids renamed in Home Assistant: every watch follows them."""
    watches: list[dict[str, Any]] = []
    done: list[str] = []
    for raw in options.get(CONF_WATCHES) or []:
        watch = dict(raw)
        target = dict(watch.get("target") or {})
        ids = _ids(target)
        new_ids = list(dict.fromkeys(renames.get(i, i) for i in ids))
        if new_ids != ids:
            target["entity_id"] = new_ids
            watch["target"] = target
            done += [
                f"{watch.get('name')}: {old} → {renames[old]}"
                for old in ids
                if old in renames
            ]
        watches.append(watch)
    return {**options, CONF_WATCHES: watches}, done


@callback
def async_save(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    options: dict[str, Any],
    done: list[str],
    *,
    who: str,
) -> bool:
    """Store the new options and reload (nothing when nothing changed)."""
    if not done or options == dict(entry.options):
        return False
    LOGGER.info("Watches changed (%s): %s", who, "; ".join(done))
    hass.config_entries.async_update_entry(entry, options=options)
    hass.config_entries.async_schedule_reload(entry.entry_id)
    return True


__all__ = ["ACTIONS", "DOMAIN", "Fix", "apply_fixes", "async_save", "follow_renames"]
