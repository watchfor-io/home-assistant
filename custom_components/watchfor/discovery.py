"""Smart discovery: suggest watches from what this home actually has.

"We found 3 leak sensors, 2 smoke alarms and a freezer thermometer —
watch them from outside?" Each suggestion is a ready custom watch with a
sensible default; nothing leaves the house until the person ticks it.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Final
import uuid

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er

from . import describe
from .watches import (
    CONDITION_ABOVE,
    CONDITION_STATE_IS,
    SKIP_PLATFORMS,
    WatchSpec,
    describe_rule,
)

FREEZER_RE: Final = re.compile(
    r"freez|šaldikl|saldikl|deep ?freeze|chest", re.IGNORECASE
)
FRIDGE_RE: Final = re.compile(r"fridge|refrigerat|šaldytuv|saldytuv", re.IGNORECASE)
MAX_PER_SUGGESTION: Final = 50

_LABELS: Final = {
    "en": {
        "leak": "Water leak",
        "smoke": "Smoke, gas or CO alarm",
        "freezer": "Freezer too warm",
        "fridge": "Fridge too warm",
        "doors": "Door or window left open",
        "garage": "Garage door left open",
        "problem": "Appliance reports a problem",
        "found_leak": "leak sensors: {count}",
        "found_smoke": "smoke/gas/CO alarms: {count}",
        "found_freezer": "freezer thermometers: {count}",
        "found_fridge": "fridge thermometers: {count}",
        "found_doors": "door/window sensors: {count}",
        "found_garage": "garage doors: {count}",
        "found_problem": "appliance problem sensors: {count}",
    },
    "lt": {
        "leak": "Vandens nuotėkis",
        "smoke": "Dūmų, dujų ar CO aliarmas",
        "freezer": "Šaldiklis per šiltas",
        "fridge": "Šaldytuvas per šiltas",
        "doors": "Paliktos atviros durys ar langas",
        "garage": "Paliktas atviras garažas",
        "problem": "Prietaisas praneša apie gedimą",
        "found_leak": "nuotėkio jutiklių: {count}",
        "found_smoke": "dūmų/dujų/CO aliarmų: {count}",
        "found_freezer": "šaldiklio termometrų: {count}",
        "found_fridge": "šaldytuvo termometrų: {count}",
        "found_doors": "durų/langų jutiklių: {count}",
        "found_garage": "garažo vartų: {count}",
        "found_problem": "prietaisų gedimo jutiklių: {count}",
    },
}


@dataclass(frozen=True, slots=True)
class Suggestion:
    """One suggested watch."""

    key: str
    label: str
    found: str
    preview: str
    spec: dict[str, Any]
    count: int


def _label(lang: str, key: str, **kwargs: Any) -> str:
    return _LABELS.get(lang, _LABELS["en"])[key].format(**kwargs)


def _search_text(
    hass: HomeAssistant, entry: er.RegistryEntry, areas: ar.AreaRegistry
) -> str:
    parts = [entry.entity_id, entry.name or "", entry.original_name or ""]
    if state := hass.states.get(entry.entity_id):
        parts.append(str(state.attributes.get("friendly_name") or ""))
    area_id = entry.area_id
    if area_id is None and entry.device_id:
        from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

        if device := dr.async_get(hass).async_get(entry.device_id):
            area_id = device.area_id
            parts.append(device.name_by_user or device.name or "")
    if area_id and (area := areas.async_get_area(area_id)):
        parts.append(area.name)
    return " ".join(parts)


def async_discover(hass: HomeAssistant) -> list[Suggestion]:
    """Return suggested watches for this home (no I/O)."""
    lang = describe.language(hass)
    registry = er.async_get(hass)
    areas = ar.async_get(hass)
    groups: dict[str, list[str]] = {
        "leak": [],
        "smoke": [],
        "freezer": [],
        "fridge": [],
        "doors": [],
        "garage": [],
        "problem": [],
    }
    for entry in registry.entities.values():
        if entry.disabled_by is not None:
            continue
        # Template binary sensors are often the only door/leak sensor a home
        # has (e.g. built from a power plug); other helpers stay skipped.
        if entry.platform in SKIP_PLATFORMS and not (
            entry.platform == "template" and entry.domain == "binary_sensor"
        ):
            continue
        if entry.entity_category is not None:
            continue
        device_class = entry.device_class or entry.original_device_class
        if entry.domain == "binary_sensor":
            if device_class == "moisture":
                groups["leak"].append(entry.entity_id)
            elif device_class in ("smoke", "gas", "carbon_monoxide", "safety"):
                groups["smoke"].append(entry.entity_id)
            elif device_class in ("door", "window", "opening"):
                groups["doors"].append(entry.entity_id)
            elif device_class == "garage_door":
                groups["garage"].append(entry.entity_id)
            elif device_class == "problem":
                groups["problem"].append(entry.entity_id)
        elif entry.domain == "cover" and device_class == "garage":
            groups["garage"].append(entry.entity_id)
        elif entry.domain == "sensor" and device_class == "temperature":
            text = _search_text(hass, entry, areas)
            if FREEZER_RE.search(text):
                groups["freezer"].append(entry.entity_id)
            elif FRIDGE_RE.search(text):
                groups["fridge"].append(entry.entity_id)

    defaults: dict[str, dict[str, Any]] = {
        "leak": {
            "condition": CONDITION_STATE_IS,
            "value": "on",
            "severity": "critical",
        },
        "smoke": {
            "condition": CONDITION_STATE_IS,
            "value": "on",
            "severity": "critical",
        },
        "freezer": {
            "condition": CONDITION_ABOVE,
            "value": "-12",
            "for_minutes": 20,
            "severity": "critical",
        },
        "fridge": {
            "condition": CONDITION_ABOVE,
            "value": "8",
            "for_minutes": 30,
            "severity": "warning",
        },
        "doors": {
            "condition": CONDITION_STATE_IS,
            "value": "on",
            "for_minutes": 30,
            "severity": "warning",
        },
        "garage": {
            "condition": CONDITION_STATE_IS,
            "value": "on,open",
            "for_minutes": 20,
            "severity": "warning",
        },
        "problem": {
            "condition": CONDITION_STATE_IS,
            "value": "on",
            "for_minutes": 10,
            "severity": "warning",
        },
    }
    if groups["garage"]:
        domains = {entity_id.split(".", 1)[0] for entity_id in groups["garage"]}
        if domains == {"cover"}:
            defaults["garage"]["value"] = "open"
        elif domains == {"binary_sensor"}:
            defaults["garage"]["value"] = "on"
    suggestions: list[Suggestion] = []
    for key, entity_ids in groups.items():
        if not entity_ids:
            continue
        ids = sorted(entity_ids)[:MAX_PER_SUGGESTION]
        spec_dict: dict[str, Any] = {
            "id": uuid.uuid4().hex[:12],
            "name": _label(lang, key),
            "target": {"entity_id": ids},
            **defaults[key],
        }
        spec = WatchSpec.from_dict(spec_dict)
        suggestions.append(
            Suggestion(
                key=key,
                label=_label(lang, key),
                found=_label(lang, f"found_{key}", count=len(ids)),
                preview=describe_rule(hass, spec, set(ids)),
                spec=spec_dict,
                count=len(ids),
            )
        )
    return suggestions


def battery_count(hass: HomeAssistant) -> int:
    """How many battery-powered devices device health would watch."""
    registry = er.async_get(hass)
    devices = {
        entry.device_id
        for entry in registry.entities.values()
        if entry.device_id
        and entry.disabled_by is None
        and (entry.device_class or entry.original_device_class) == "battery"
    }
    return len(devices)
