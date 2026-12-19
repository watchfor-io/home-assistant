"""A watch of your own, checked and stored (0.7.1).

The one place the options flow (Configure › Add a watch / Edit) and the
dashboard's watch editor (``watchfor/watches/update``) check a custom
watch's settings and turn them into what the options keep. Each check says
which field is wrong with a short code the flow and the card translate.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
import re
from typing import Any, Final

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_load_integrations

from .const import GONE_ALL_MODES
from .describe import normalize_state_value, state_label
from .sensors import display_name
from .watches import (
    CONDITION_ABOVE,
    CONDITION_ATTRIBUTE_IS,
    CONDITION_BELOW,
    CONDITION_HAPPENS_BY,
    CONDITION_STALE,
    CONDITION_STATE_IS,
    CONDITION_STATE_NOT,
    CONDITIONS,
    LOCATION_ATTRIBUTES,
    TRIGGER_AUTOMATION,
    TRIGGER_EVENT,
    TRIGGER_STATE,
    WatchSpec,
    has_target,
)

SEVERITIES: Final = ("warning", "critical")
TRIGGERS: Final = (TRIGGER_AUTOMATION, TRIGGER_STATE, TRIGGER_EVENT)
STALE_BASES: Final = ("last_reported", "last_updated", "last_changed")
# "default": the setting for every watch (stored as "").
GONE_ACTIONS: Final = ("default", *GONE_ALL_MODES)
FOR_MINUTES_MAX: Final = 1440
STALE_HOURS_MIN: Final = 0.25
STALE_HOURS_MAX: Final = 720
NAME_MAX: Final = 80
DEADLINE_RE: Final = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
TARGET_KEYS: Final = ("entity_id", "device_id", "area_id", "label_id")
# What the editor shows and changes (everything else a watch keeps stays).
EDITABLE: Final = (
    "name",
    "target",
    "integration",
    "condition",
    "value",
    "attribute",
    "for_minutes",
    "stale_hours",
    "stale_basis",
    "deadline",
    "trigger",
    "event_type",
    "severity",
    "gone_action",
)


def target_error(target: Mapping[str, Any], integration: str, condition: str) -> str:
    """``target_required`` unless something is picked (or it's "must happen by")."""
    if has_target(target) or integration.strip() or condition == CONDITION_HAPPENS_BY:
        return ""
    return "target_required"


def attribute_error(attribute: object) -> str:
    """Never a person's or a place's location (0.6.0)."""
    return (
        "attribute_private"
        if str(attribute or "").casefold() in LOCATION_ATTRIBUTES
        else ""
    )


def _number(value: object) -> float | None:
    try:
        number = float(str(value).strip().replace(",", "."))
    except TypeError, ValueError:
        return None
    # NaN or infinity is no number.
    return number if math.isfinite(number) else None


# Longest text a watch keeps (a state is at most 255 characters in Home
# Assistant; an event type and an integration's domain at most 64).
TEXT_MAX: Final = 255
NAME_TEXT_MAX: Final = 64
# Most ids of one kind in a target (an id at most TEXT_MAX long).
TARGET_LIST_MAX: Final = 500


def _too_long(value: str, limit: int = TEXT_MAX) -> bool:
    return len(value) > limit


def name_error(name: str, stored: str | None = None) -> str:
    """A watch's name over NAME_MAX: "too_long" (the editor and Configure alike).

    Only a new or changed name: the one the watch is stored with passes
    whatever its length (0.7.1 review: a longer name from before the limit
    blocked saving its other settings).
    """
    name = " ".join(name.split())
    if stored is not None and name == " ".join(stored.split()):
        return ""
    return "too_long" if _too_long(name, NAME_MAX) else ""


def _target_size_error(raw: object) -> str:
    """The target's size: "too_many" ids of one kind, "too_long" an id, else ""."""
    if not isinstance(raw, Mapping):
        return ""
    for key in TARGET_KEYS:
        items = raw.get(key)
        items = [items] if isinstance(items, str) else items
        if not isinstance(items, list | tuple):
            continue
        if len(items) > TARGET_LIST_MAX:
            return "too_many"
        if any(isinstance(i, str) and _too_long(i) for i in items):
            return "too_long"
    return ""


def clean_target(raw: object) -> dict[str, list[str]]:
    """A target as kept: lists of entity, device, area and label ids."""
    target: dict[str, list[str]] = {}
    if not isinstance(raw, Mapping):
        return target
    for key in TARGET_KEYS:
        value = raw.get(key)
        items = [value] if isinstance(value, str) else value
        if isinstance(items, list | tuple):
            kept = [str(i) for i in items if isinstance(i, str) and i]
            if kept:
                target[key] = list(dict.fromkeys(kept))
    return target


def check_watch(
    fields: Mapping[str, Any], *, stored_name: str | None = None
) -> tuple[dict[str, Any], dict[str, str]]:
    """A custom watch's settings as they are kept, and what is wrong.

    ``fields``: the editable settings (``EDITABLE``); ``stored_name``: the
    name the watch is stored with (kept as it is, it is never refused).
    Returns the cleaned settings and ``{field: code}`` (empty when it can be
    saved).
    """
    errors: dict[str, str] = {}
    out: dict[str, Any] = {}
    name = " ".join(str(fields.get("name") or "").split())
    if not name:
        errors["name"] = "name_required"
    elif code := name_error(name, stored_name):
        # QA 0.7.1: refused, never cut to fit and saved.
        errors["name"] = code
    out["name"] = name
    condition = str(fields.get("condition") or "")
    if condition not in CONDITIONS:
        errors["condition"] = "condition_invalid"
    out["condition"] = condition
    out["target"] = clean_target(fields.get("target"))
    out["integration"] = str(fields.get("integration") or "").strip()
    if code := target_error(out["target"], out["integration"], condition):
        errors["target"] = code
    if code := _target_size_error(fields.get("target")):
        errors["target"] = code
    if _too_long(out["integration"], NAME_TEXT_MAX):
        errors["integration"] = "too_long"
    value = str(fields.get("value") if fields.get("value") is not None else "").strip()
    out["value"] = value
    out["attribute"] = str(fields.get("attribute") or "").strip()
    if condition in (CONDITION_ABOVE, CONDITION_BELOW):
        if not value:
            errors["value"] = "value_required"
        elif _number(value) is None:
            errors["value"] = "value_number"
    elif condition in (CONDITION_STATE_IS, CONDITION_STATE_NOT) and not value:
        errors["value"] = "value_required"
    elif condition == CONDITION_ATTRIBUTE_IS:
        if code := attribute_error(out["attribute"]):
            errors["attribute"] = code
        elif not out["attribute"]:
            errors["attribute"] = "value_required"
    if _too_long(value):
        errors["value"] = "too_long"
    if _too_long(out["attribute"]):
        errors["attribute"] = "too_long"
    minutes = _number(fields.get("for_minutes", 0))
    if minutes is None or not 0 <= minutes <= FOR_MINUTES_MAX:
        errors["for_minutes"] = "for_minutes_range"
    out["for_minutes"] = minutes if minutes is not None else 0
    hours = _number(fields.get("stale_hours", 24))
    if condition == CONDITION_STALE and (
        hours is None or not STALE_HOURS_MIN <= hours <= STALE_HOURS_MAX
    ):
        errors["stale_hours"] = "stale_hours_range"
    out["stale_hours"] = hours if hours is not None else 24
    basis = str(fields.get("stale_basis") or "last_reported")
    out["stale_basis"] = basis if basis in STALE_BASES else "last_reported"
    deadline = str(fields.get("deadline") or "07:00")[:5]
    if condition == CONDITION_HAPPENS_BY and not DEADLINE_RE.fullmatch(deadline):
        errors["deadline"] = "deadline_invalid"
    out["deadline"] = deadline
    trigger = str(fields.get("trigger") or TRIGGER_STATE)
    out["trigger"] = trigger if trigger in TRIGGERS else TRIGGER_STATE
    out["event_type"] = str(fields.get("event_type") or "").strip()
    if condition == CONDITION_HAPPENS_BY:
        if out["trigger"] == TRIGGER_EVENT:
            out["value"] = ""
            errors.pop("value", None)
            if not out["event_type"]:
                errors["event_type"] = "event_type_required"
            elif _too_long(out["event_type"], NAME_TEXT_MAX):
                errors["event_type"] = "too_long"
        else:
            out["event_type"] = ""
            if out["trigger"] == TRIGGER_AUTOMATION:
                out["value"] = ""
                errors.pop("value", None)
    severity = str(fields.get("severity") or "warning")
    if severity not in SEVERITIES:
        errors["severity"] = "severity_invalid"
    out["severity"] = severity
    gone = str(fields.get("gone_action") or "")
    out["gone_action"] = "" if gone in ("", "default") else gone
    if out["gone_action"] and out["gone_action"] not in GONE_ALL_MODES:
        errors["gone_action"] = "gone_action_invalid"
    return out, errors


def stored_watch(
    draft: Mapping[str, Any], *, previous: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """What the options keep for a watch: its fields only, its key kept.

    Something to watch again (a sensor or an integration picked): no longer
    waiting for a sensor. An edit keeps the watch's id, check key and group,
    so WatchFor's check (its history, its alarm) stays the same one.
    """
    merged = {**(previous or {}), **draft}
    if has_target(merged.get("target") or {}) or merged.get("integration"):
        merged["waiting"] = False
        merged.pop("waiting_for", None)
        merged.pop("waiting_since", None)
    return {k: v for k, v in merged.items() if k in WatchSpec.__dataclass_fields__}


def editable(watch: Mapping[str, Any]) -> dict[str, Any]:
    """A stored watch's editable settings, as the editor shows them."""
    spec = WatchSpec.from_dict(watch)
    return {
        "id": spec.id,
        "name": spec.name,
        "target": clean_target(spec.target),
        "integration": spec.integration,
        "condition": spec.condition,
        "value": spec.value,
        "attribute": spec.attribute,
        "for_minutes": spec.for_minutes,
        "stale_hours": spec.stale_hours,
        "stale_basis": spec.stale_basis,
        "deadline": spec.deadline,
        "trigger": spec.trigger,
        "event_type": spec.event_type,
        "severity": spec.severity,
        "gone_action": spec.gone_action or "default",
    }


def entity_names(
    hass: HomeAssistant,
    target: Mapping[str, Any],
    snapshots: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, str]]:
    """The target's sensors with the names Home Assistant shows.

    One no longer in Home Assistant: the name it had (QA 0.7.1: its chip
    showed "sensor.freezer_…"), as the watch remembers it, else from its id.
    """
    result = []
    for entity_id in target.get("entity_id") or []:
        state = hass.states.get(entity_id)
        name = (
            state.name
            if state is not None
            else display_name(hass, entity_id, (snapshots or {}).get(entity_id))
        )
        result.append({"entity_id": entity_id, "name": name})
    return result


# ------------------------------------------------- states to pick from

# The states an entity can be in, by its domain (what Home Assistant's own
# state picker offers). Entities with a list of their own (a select, an enum
# sensor, a thermostat's modes) offer that list.
_DOMAIN_STATES: Final[dict[str, tuple[str, ...]]] = {
    "alarm_control_panel": (
        "disarmed",
        "armed_home",
        "armed_away",
        "armed_night",
        "armed_vacation",
        "armed_custom_bypass",
        "arming",
        "disarming",
        "pending",
        "triggered",
    ),
    "automation": ("on", "off"),
    "binary_sensor": ("on", "off"),
    "calendar": ("on", "off"),
    "camera": ("idle", "recording", "streaming"),
    "cover": ("open", "closed", "opening", "closing"),
    "device_tracker": ("home", "not_home"),
    "fan": ("on", "off"),
    "humidifier": ("on", "off"),
    "input_boolean": ("on", "off"),
    "lawn_mower": ("mowing", "docked", "paused", "returning", "error"),
    "light": ("on", "off"),
    "lock": (
        "locked",
        "unlocked",
        "locking",
        "unlocking",
        "open",
        "opening",
        "jammed",
    ),
    "media_player": (
        "playing",
        "paused",
        "idle",
        "on",
        "off",
        "standby",
        "buffering",
    ),
    "person": ("home", "not_home"),
    "plant": ("ok", "problem"),
    "remote": ("on", "off"),
    "schedule": ("on", "off"),
    "script": ("on", "off"),
    "siren": ("on", "off"),
    "sun": ("above_horizon", "below_horizon"),
    "switch": ("on", "off"),
    "timer": ("active", "paused", "idle"),
    "update": ("on", "off"),
    "vacuum": ("cleaning", "docked", "returning", "paused", "idle", "error"),
    "valve": ("open", "closed", "opening", "closing"),
}
# The attribute that lists an entity's states ("options" for the rest).
_STATE_LISTS: Final = {"climate": "hvac_modes", "water_heater": "operation_list"}
# Labels shown for one state shared by different kinds ("Wet / Open").
_MAX_LABELS: Final = 3
# More sensors than this: their states aren't compared one by one.
_MAX_COMPARED: Final = 50


def known_states(hass: HomeAssistant, entity_id: str) -> list[str] | None:
    """The states an entity can be in, or None when they aren't known.

    A person or tracker can also be in a zone (its name is the state).
    """
    domain = entity_id.partition(".")[0]
    state = hass.states.get(entity_id)
    if state is not None:
        listed = state.attributes.get(_STATE_LISTS.get(domain, "options"))
        if isinstance(listed, (list, tuple)) and listed:
            return [str(value) for value in listed]
    fixed = _DOMAIN_STATES.get(domain)
    if fixed is None:
        return None
    states = list(fixed)
    if domain in ("person", "device_tracker"):
        states += [
            zone.name
            for zone in hass.states.async_all("zone")
            if zone.entity_id != "zone.home"
        ]
    return states


def _label(hass: HomeAssistant, entity_id: str, raw: str) -> str:
    state = hass.states.get(entity_id)
    attributes = state.attributes if state is not None else {}
    return state_label(hass, State(entity_id, raw, attributes))


def _number_state(state: State | None) -> bool:
    if state is None:
        return False
    if state.attributes.get("unit_of_measurement"):
        return True
    return _number(state.state) is not None


async def async_state_choices(
    hass: HomeAssistant, entity_ids: Iterable[str]
) -> dict[str, Any]:
    """What the chosen sensors can be, labelled as Home Assistant shows them.

    ``options``: the states every chosen sensor shares (raw ``value``, the
    ``label`` in the server's language; "Wet / Open" when kinds differ).
    ``entity_ids``: the sensors compared, so the dashboard words the states
    in its user's language (QA 0.7.1: an English server showed a Lithuanian
    user "Wet"); the label is its fallback. ``none_shared``: their states
    are known but they share none. Neither: their states aren't known (a
    value is typed). ``numeric``/``unit``: all of them are numbers now (the
    unit when they share one).
    """
    registry = er.async_get(hass)
    # Only entities Home Assistant has (a made-up id isn't looked at).
    ids = sorted(
        entity_id
        for entity_id in entity_ids
        if hass.states.get(entity_id) is not None or registry.async_get(entity_id)
    )[:_MAX_COMPARED]
    components = {entity_id.partition(".")[0] for entity_id in ids}
    components |= {
        entry.platform for entity_id in ids if (entry := registry.async_get(entity_id))
    }
    await async_load_integrations(hass, components)
    shared: list[str] | None = None
    for entity_id in ids:
        states = known_states(hass, entity_id)
        if states is None:
            shared = None
            break
        shared = states if shared is None else [s for s in shared if s in states]
    options: list[dict[str, str]] = []
    for raw in shared or []:
        labels: list[str] = []
        for entity_id in ids:
            label = _label(hass, entity_id, raw)
            if label not in labels:
                labels.append(label)
        options.append({"value": raw, "label": " / ".join(labels[:_MAX_LABELS])})
    now = [hass.states.get(entity_id) for entity_id in ids]
    units = {
        str(unit)
        for state in now
        if state is not None and (unit := state.attributes.get("unit_of_measurement"))
    }
    return {
        "options": options,
        "entity_ids": ids,
        "none_shared": shared == [],
        "numeric": bool(ids) and all(_number_state(state) for state in now),
        "unit": units.pop() if len(units) == 1 else None,
    }


def shown_value(
    hass: HomeAssistant, condition: str, ids: Iterable[str], value: str
) -> str:
    """A wanted state as the editor's picker has it ("open" → "on").

    Older watches may keep a binary sensor's state as its word; it means
    the same, so the picker shows it picked.
    """
    domains = {entity_id.partition(".")[0] for entity_id in ids}
    if condition not in (CONDITION_STATE_IS, CONDITION_STATE_NOT) or len(domains) != 1:
        return value
    domain = domains.pop()
    return ",".join(normalize_state_value(domain, part) for part in value.split(","))
