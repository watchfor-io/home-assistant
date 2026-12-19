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

# Words that mark a freezer or fridge thermometer by its name, entity ID or
# area. Every language counts whatever language Home Assistant is set to: a
# home's names are often in another language than its UI.
_FREEZER_WORDS: Final = {
    "en": r"freez|deep ?freeze|chest",
    "lt": r"šaldikl|saldikl",
    "de": r"gefrier|tiefkühl|tiefkuhl|tiefkuehl",
    "nl": r"vriezer|diepvries|vrieskist|vrieskast|vriesvak",
    "fr": r"congél|congel",
    "pl": r"zamraż|zamraz|mroźni|mrozni",
    "es": r"congelador",
    "pt": r"congela|arca\ frigor|arca_frigor",
    "pt-BR": r"freezer|congelador|frízer|frizer",
}
_FRIDGE_WORDS: Final = {
    "en": r"fridge|refrigerat",
    "lt": r"šaldytuv|saldytuv",
    "de": r"kühlschrank|kuhlschrank|kuehlschrank",
    "nl": r"koelkast|ijskast|frigo",
    "fr": r"frigo|frigidaire|réfrigér|refriger",
    "pl": r"lodówk|lodowk|chłodziar|chlodziar",
    "es": r"nevera|frigorífico|frigorifico|frigo|refrigerador|heladera",
    "pt": r"frigorífic|frigorific",
    "pt-BR": r"geladeira|refrigerador",
}
FREEZER_RE: Final = re.compile("|".join(_FREEZER_WORDS.values()), re.IGNORECASE)
FRIDGE_RE: Final = re.compile("|".join(_FRIDGE_WORDS.values()), re.IGNORECASE)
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
    "de": {
        "leak": "Wasserleck",
        "smoke": "Rauch-, Gas- oder CO-Alarm",
        "freezer": "Gefrierschrank zu warm",
        "fridge": "Kühlschrank zu warm",
        "doors": "Tür oder Fenster steht offen",
        "garage": "Garagentor steht offen",
        "problem": "Haushaltsgerät meldet ein Problem",
        "found_leak": "Wassermelder: {count}",
        "found_smoke": "Rauch-/Gas-/CO-Melder: {count}",
        "found_freezer": "Gefrierschrank-Thermometer: {count}",
        "found_fridge": "Kühlschrank-Thermometer: {count}",
        "found_doors": "Tür-/Fenstersensoren: {count}",
        "found_garage": "Garagentore: {count}",
        "found_problem": "Problemsensoren von Haushaltsgeräten: {count}",
    },
    "nl": {
        "leak": "Waterlek",
        "smoke": "Rook-, gas- of CO-melder",
        "freezer": "Vriezer te warm",
        "fridge": "Koelkast te warm",
        "doors": "Deur of raam staat open",
        "garage": "Garagedeur staat open",
        "problem": "Apparaat meldt een probleem",
        "found_leak": "lekkagesensoren: {count}",
        "found_smoke": "rook-/gas-/CO-melders: {count}",
        "found_freezer": "vriezerthermometers: {count}",
        "found_fridge": "koelkastthermometers: {count}",
        "found_doors": "deur-/raamsensoren: {count}",
        "found_garage": "garagedeuren: {count}",
        "found_problem": "probleemsensoren van apparaten: {count}",
    },
    "fr": {
        "leak": "Fuite d'eau",
        "smoke": "Alarme fumée, gaz ou CO",
        "freezer": "Congélateur trop chaud",
        "fridge": "Réfrigérateur trop chaud",
        "doors": "Porte ou fenêtre restée ouverte",
        "garage": "Porte de garage restée ouverte",
        "problem": "Un appareil signale un problème",
        "found_leak": "capteurs de fuite : {count}",
        "found_smoke": "alarmes fumée/gaz/CO : {count}",
        "found_freezer": "thermomètres de congélateur : {count}",
        "found_fridge": "thermomètres de réfrigérateur : {count}",
        "found_doors": "capteurs de porte/fenêtre : {count}",
        "found_garage": "portes de garage : {count}",
        "found_problem": "capteurs de panne d'appareil : {count}",
    },
    "pl": {
        "leak": "Wyciek wody",
        "smoke": "Alarm dymu, gazu lub czadu",
        "freezer": "Za ciepła zamrażarka",
        "fridge": "Za ciepła lodówka",
        "doors": "Niezamknięte drzwi lub okno",
        "garage": "Niezamknięta brama garażowa",
        "problem": "Urządzenie AGD zgłasza problem",
        "found_leak": "czujniki zalania: {count}",
        "found_smoke": "czujniki dymu/gazu/czadu: {count}",
        "found_freezer": "termometry w zamrażarce: {count}",
        "found_fridge": "termometry w lodówce: {count}",
        "found_doors": "czujniki drzwi/okien: {count}",
        "found_garage": "bramy garażowe: {count}",
        "found_problem": "czujniki problemów urządzeń AGD: {count}",
    },
    "es": {
        "leak": "Fuga de agua",
        "smoke": "Alarma de humo, gas o CO",
        "freezer": "Congelador demasiado caliente",
        "fridge": "Nevera demasiado caliente",
        "doors": "Puerta o ventana abierta",
        "garage": "Puerta del garaje abierta",
        "problem": "Avería de electrodoméstico",
        "found_leak": "sensores de fugas: {count}",
        "found_smoke": "detectores de humo/gas/CO: {count}",
        "found_freezer": "termómetros de congelador: {count}",
        "found_fridge": "termómetros de nevera: {count}",
        "found_doors": "sensores de puerta/ventana: {count}",
        "found_garage": "puertas de garaje: {count}",
        "found_problem": "sensores de avería de electrodomésticos: {count}",
    },
    "pt": {
        "leak": "Fuga de água",
        "smoke": "Alarme de fumo, gás ou CO",
        "freezer": "Congelador demasiado quente",
        "fridge": "Frigorífico demasiado quente",
        "doors": "Porta ou janela esquecida aberta",
        "garage": "Porta da garagem esquecida aberta",
        "problem": "Eletrodoméstico reporta um problema",
        "found_leak": "sensores de fugas: {count}",
        "found_smoke": "alarmes de fumo/gás/CO: {count}",
        "found_freezer": "termómetros de congelador: {count}",
        "found_fridge": "termómetros de frigorífico: {count}",
        "found_doors": "sensores de porta/janela: {count}",
        "found_garage": "portas de garagem: {count}",
        "found_problem": "sensores de problema de eletrodomésticos: {count}",
    },
    "pt-BR": {
        "leak": "Vazamento de água",
        "smoke": "Alarme de fumaça, gás ou CO",
        "freezer": "Freezer quente demais",
        "fridge": "Geladeira quente demais",
        "doors": "Porta ou janela esquecida aberta",
        "garage": "Porta da garagem esquecida aberta",
        "problem": "Aparelho informa um problema",
        "found_leak": "sensores de vazamento: {count}",
        "found_smoke": "alarmes de fumaça/gás/CO: {count}",
        "found_freezer": "termômetros de freezer: {count}",
        "found_fridge": "termômetros de geladeira: {count}",
        "found_doors": "sensores de porta/janela: {count}",
        "found_garage": "portas de garagem: {count}",
        "found_problem": "sensores de problema de aparelhos: {count}",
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


def kind_label(lang: str, kind: str) -> str:
    """'Water leak', the generic name of a suggestion's kind (system language)."""
    return _label(lang, kind)


# 0.7: a suggestion's name, as stored when its watch was made (in the
# language of then), in every language → its kind.
_DEFAULT_NAMES: Final = {
    name: kind
    for labels in _LABELS.values()
    for kind, name in labels.items()
    if not kind.startswith("found_")
}


def watch_name(hass: HomeAssistant, name: str) -> str:
    """A watch's name as shown in Home Assistant (0.7).

    A watch made from a suggestion keeps its name in the language of the
    day it was made; shown in Home Assistant's language now. A name the
    person typed stays as written (and WatchFor always gets the stored one).
    """
    kind = _DEFAULT_NAMES.get(name.strip())
    return kind_label(describe.language(hass), kind) if kind else name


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
            "group": "safety",
        },
        "smoke": {
            "condition": CONDITION_STATE_IS,
            "value": "on",
            "severity": "critical",
            "group": "safety",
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
            "group": "safety",
        },
        "garage": {
            "condition": CONDITION_STATE_IS,
            "value": "on,open",
            "for_minutes": 20,
            "severity": "warning",
            "group": "safety",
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
