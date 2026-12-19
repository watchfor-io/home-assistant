"""The three fixes for a sensor that left Home Assistant (0.5.0).

*Replace* puts another sensor in its place, *Remove* drops it from the
watch, *Wait* drops it but remembers it, so the watch can take a matching
sensor later; a watch with nothing left to check waits for a sensor (quiet,
its WatchFor monitor paused, history kept). A watch over an area, device,
label or integration has nothing left once that covers no sensor any more.
The same functions serve the dashboard, Repairs and the options flow, so a
fix reads the same everywhere. Everything here only changes options (and
forgets fixed sensors of an area or device that is empty now); the caller
reloads.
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
from .quiet import async_quiet_reload
from .sensors import shared_memory
from .watches import GROUP_KEYS, resolve_entities

LOGGER = logging.getLogger(__name__)

REPLACE: Final = "replace"
REMOVE: Final = "remove"
WAIT: Final = "wait"
ACTIONS: Final = (REPLACE, REMOVE, WAIT)
# Not a person's choice: a waiting watch over an area or device that covers a
# sensor again checks it again (``entity_id`` is unused).
RESUME: Final = "resume"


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


def _has_more(
    target: Mapping[str, Any], integration: str, hass: HomeAssistant | None
) -> bool:
    """Anything left to watch besides single entities (devices, areas, …).

    With ``hass``: only when that covers an entity now (an area whose
    sensors were all deleted has nothing left).
    """
    group = {key: target[key] for key in GROUP_KEYS if target.get(key)}
    if not (integration or group):
        return False
    if hass is None:
        return True
    return bool(resolve_entities(hass, group, integration))


def apply_fixes(
    options: Mapping[str, Any],
    fixes: Iterable[Fix],
    *,
    hass: HomeAssistant | None = None,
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
            if fix.action == RESUME:
                waiting_for = []
                done.append(f"{watch.get('name')}: checks again (a sensor is back)")
                continue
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
            target, str(watch.get("integration") or ""), hass
        )
        if watch["waiting"] and not was_waiting:
            watch["waiting_since"] = dt_util.utcnow().isoformat()
        elif not watch["waiting"]:
            watch.pop("waiting_since", None)
            watch.pop("waiting_auto", None)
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
def forget_fixed(hass: HomeAssistant, entry_id: str, fixes: Iterable[Fix]) -> bool:
    """Fixed sensors of an empty area or device are no longer expected."""
    return shared_memory(hass, entry_id).drop_covered(
        (fix.key, fix.entity_id) for fix in fixes if fix.entity_id
    )


@callback
def async_save(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    options: dict[str, Any],
    done: list[str],
    *,
    who: str,
    fixes: Iterable[Fix] = (),
) -> bool:
    """Store the new options and reload (nothing when nothing changed)."""
    forgot = forget_fixed(hass, entry.entry_id, fixes)
    changed = options != dict(entry.options)
    if not done or not (changed or forgot):
        return False
    LOGGER.info("Watches changed (%s): %s", who, "; ".join(done))
    if changed:
        hass.config_entries.async_update_entry(entry, options=options)
    async_quiet_reload(hass, entry.entry_id)
    return True


__all__ = [
    "ACTIONS",
    "DOMAIN",
    "RESUME",
    "Fix",
    "apply_fixes",
    "async_save",
    "follow_renames",
    "forget_fixed",
]
