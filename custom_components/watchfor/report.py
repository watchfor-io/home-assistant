"""What a watch found, item by item (the card's rows, the home's items).

Privacy: items only describe entities the watch already covers. People,
phones, zones and location sensors never get details (only their name and
whether the rule matched); attributes are never sent.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

# 0.7.2, System health's error spikes and stopped apps (private mode's kinds
# too, contract §2.6a): the contract module's words.
from .home_report import KIND_ADDON_STOPPED, KIND_ERROR_SPIKE

MAX_FIELD: Final = 200

KIND_DEVICE: Final = "device_offline"
KIND_BATTERY: Final = "low_battery"
KIND_STATE: Final = "state"
KIND_THRESHOLD: Final = "threshold"
KIND_STALE: Final = "stale"
KIND_ATTRIBUTE: Final = "attribute"
KIND_EVENT: Final = "event_missing"
KIND_BACKUP: Final = "backup"
KIND_UPDATE: Final = "update_pending"
KIND_REPAIR: Final = "repair"
KIND_INTEGRATION: Final = "integration_failed"
KIND_COORDINATOR: Final = "coordinator"
# 0.5.0: a sensor the watch names was removed from Home Assistant.
KIND_REMOVED: Final = "sensor_removed"
# 0.7: Home Assistant restarted without a clean stop (counts and times only).
KIND_RESTARTS: Final = "restarts"
# Why a report is a problem, for WatchFor (0.5.0): only gone sensors.
CAUSE_SENSORS_GONE: Final = "sensors_gone"

_CLASS_ICONS: Final = {
    "battery": "mdi:battery",
    "carbon_monoxide": "mdi:molecule-co",
    "cold": "mdi:snowflake",
    "connectivity": "mdi:lan-connect",
    "door": "mdi:door",
    "energy": "mdi:lightning-bolt",
    "garage": "mdi:garage",
    "garage_door": "mdi:garage",
    "gas": "mdi:meter-gas",
    "heat": "mdi:fire",
    "humidity": "mdi:water-percent",
    "illuminance": "mdi:brightness-5",
    "lock": "mdi:lock",
    "moisture": "mdi:water",
    "motion": "mdi:motion-sensor",
    "occupancy": "mdi:home-account",
    "opening": "mdi:square-outline",
    "plug": "mdi:power-plug",
    "power": "mdi:flash",
    "presence": "mdi:home",
    "problem": "mdi:alert-circle",
    "safety": "mdi:shield-alert",
    "signal_strength": "mdi:wifi",
    "smoke": "mdi:smoke-detector",
    "tamper": "mdi:shield-alert",
    "temperature": "mdi:thermometer",
    "vibration": "mdi:vibrate",
    "window": "mdi:window-closed",
}
_PROBLEM_ICONS: Final = {
    "battery": "mdi:battery-alert",
    "moisture": "mdi:water-alert",
    "door": "mdi:door-open",
    "window": "mdi:window-open",
    "garage_door": "mdi:garage-open",
    "garage": "mdi:garage-open",
}
_DOMAIN_ICONS: Final = {
    "alarm_control_panel": "mdi:shield-home",
    "automation": "mdi:robot",
    "binary_sensor": "mdi:checkbox-blank-circle-outline",
    "camera": "mdi:video",
    "climate": "mdi:thermostat",
    "cover": "mdi:window-shutter",
    "fan": "mdi:fan",
    "humidifier": "mdi:air-humidifier",
    "lawn_mower": "mdi:robot-mower",
    "light": "mdi:lightbulb",
    "lock": "mdi:lock",
    "media_player": "mdi:cast",
    "sensor": "mdi:eye",
    "siren": "mdi:bullhorn",
    "switch": "mdi:toggle-switch-variant",
    "update": "mdi:package-up",
    "vacuum": "mdi:robot-vacuum",
    "valve": "mdi:valve",
    "water_heater": "mdi:thermometer",
}


@dataclass(frozen=True, slots=True)
class ReportItem:
    """One row of a report: a sensor, a device or a check."""

    kind: str
    ok: bool
    name: str
    id: str | None = None
    area: str | None = None
    state: str | None = None
    value: float | str | None = None
    unit: str | None = None
    threshold: float | None = None
    # Batteries (0.6.0): "ok", "low" or "critical", and whether a Safety
    # watch watches its device (its own critical limit).
    level: str | None = None
    safety: bool | None = None
    # The battery level as the home report sends it (0–100, one decimal).
    pct: float | int | None = None
    since: datetime | None = None
    icon: str | None = None
    device_class: str | None = None
    integration: str | None = None
    # For the card only (opens the device); not part of the report.
    device_id: str | None = None
    # For the card only: the group summary row this one belongs to (e.g. every
    # device of an integration that went offline at once). The report keeps
    # only the summary row.
    group: str | None = None
    # For the card only: "tv", "speaker" or "console" (probably switched off).
    hint: str | None = None
    # For the card only: listed but not counted (a TV left out by the switch).
    quiet: bool = False
    # For the card only (0.6.5), a failing integration: its config entry, the
    # entry's title, why it fails in plain words ("unreachable", "retrying",
    # "reauth", "setup_error", "migration_error") and Home Assistant's own
    # reason. Never in a report: the title is the user's own name and the
    # reason can hold an internal address.
    entry_id: str | None = None
    title: str | None = None
    entry_state: str | None = None
    detail: str | None = None
    # ... and the devices it backs ("Open device").
    device_ids: tuple[str, ...] = ()
    # 0.7.2: what WatchFor gets instead of ``name`` (an app outside the
    # public catalogue is "An app"; None: the name as it is).
    report_name: str | None = None
    # For the card only (0.7.2): what its Ignore names (an integration's
    # error log, an app's slug).
    key: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Compact JSON object (no empty fields, strings clipped)."""
        result: dict[str, Any] = {}
        for key in (
            "id",
            "name",
            "area",
            "kind",
            "ok",
            "state",
            "value",
            "unit",
            "threshold",
            "level",
            "safety",
            "since",
            "icon",
            "device_class",
            "integration",
        ):
            value = getattr(self, key)
            if value is None:
                continue
            if isinstance(value, datetime):
                value = (
                    value.astimezone(UTC).replace(microsecond=0).isoformat()
                ).replace("+00:00", "Z")
            elif isinstance(value, str):
                value = value[:MAX_FIELD]
            result[key] = value
        return result


def _icon(value: object) -> str | None:
    """Only ``mdi:*`` names — never URLs or anything else."""
    if isinstance(value, str) and value.startswith("mdi:") and len(value) <= 64:
        return value
    return None


def entity_icon(
    hass: HomeAssistant,
    entity_id: str,
    state: State | None = None,
    *,
    problem: bool = False,
) -> tuple[str | None, str | None]:
    """(icon, device class) of an entity: its own icon, else a default."""
    entry = er.async_get(hass).async_get(entity_id)
    state = state if state is not None else hass.states.get(entity_id)
    device_class = (
        (entry.device_class or entry.original_device_class) if entry else None
    ) or (state.attributes.get("device_class") if state else None)
    device_class = str(device_class) if device_class else None
    icon = (
        _icon(entry.icon if entry else None)
        or _icon(state.attributes.get("icon") if state else None)
        or _icon(entry.original_icon if entry else None)
    )
    if icon is None and device_class:
        if problem:
            icon = _PROBLEM_ICONS.get(device_class)
        icon = icon or _CLASS_ICONS.get(device_class)
    if icon is None:
        icon = _DOMAIN_ICONS.get(entity_id.split(".", 1)[0])
    return icon, device_class


def area_name(
    hass: HomeAssistant, entity_id: str | None, device_id: str | None = None
) -> str | None:
    """Area of the entity, else of its device."""
    area_id: str | None = None
    if entity_id and (entry := er.async_get(hass).async_get(entity_id)):
        area_id = entry.area_id
        device_id = device_id or entry.device_id
    if area_id is None and device_id:
        device = dr.async_get(hass).async_get(device_id)
        area_id = device.area_id if device else None
    if area_id and (area := ar.async_get(hass).async_get_area(area_id)):
        return area.name
    return None


def entity_item(
    hass: HomeAssistant,
    entity_id: str,
    *,
    kind: str,
    ok: bool,
    name: str,
    ha_state: State | None = None,
    **fields: Any,
) -> ReportItem:
    """An item describing one entity (icon, area, device class, integration)."""
    entry = er.async_get(hass).async_get(entity_id)
    icon, device_class = entity_icon(hass, entity_id, ha_state, problem=not ok)
    return ReportItem(
        kind=kind,
        ok=ok,
        name=name,
        id=entity_id,
        area=area_name(hass, entity_id),
        icon=icon,
        device_class=device_class,
        integration=entry.platform if entry else None,
        device_id=entry.device_id if entry else None,
        **fields,
    )


def private_system_rows(rows: Iterable[ReportItem]) -> list[ReportItem]:
    """Private mode (0.7.2): System health's new rows by kind, nothing more.

    Error spikes are one row (totals only, never per integration); each
    stopped app a row of its own (a count). Their state is "Problem":
    WatchFor names them by kind ("Error log", "App", contract §2.6a).
    """
    out: list[ReportItem] = []
    spike = False
    for item in rows:
        if item.kind == KIND_ERROR_SPIKE:
            if spike:
                continue
            spike = True
        out.append(
            ReportItem(kind=item.kind, ok=item.ok, name="", state="Problem")
            if item.kind in (KIND_ERROR_SPIKE, KIND_ADDON_STOPPED)
            else item
        )
    return out


def private_item(*, kind: str, ok: bool, name: str) -> ReportItem:
    """A person, phone or location sensor: only its name and the outcome."""
    return ReportItem(kind=kind, ok=ok, name=name)


# Report kinds → the card's kinds.
CARD_KINDS: Final = {
    KIND_DEVICE: "offline",
    KIND_BATTERY: "battery",
    KIND_UPDATE: "update",
    KIND_REPAIR: "repair",
    KIND_INTEGRATION: "integration",
    KIND_BACKUP: "backup",
    KIND_STALE: "stale",
    KIND_COORDINATOR: "coordinator",
    KIND_REMOVED: "removed",
    KIND_RESTARTS: "restarts",
    KIND_ERROR_SPIKE: "error_spike",
    KIND_ADDON_STOPPED: "addon_stopped",
    # 0.7.3: a deadline missed ("Did not happen by 07:00"): the card words it in
    # the user's language and time format from its time (``since``).
    KIND_EVENT: "event_missing",
}
MAX_CARD_ITEMS: Final = 100


def card_items(items: Iterable[ReportItem]) -> list[dict[str, Any]]:
    """The problems of a watch for the card ("Needs attention"), at most 100.

    Healthy rows go to WatchFor's report only: the card lists every item it
    gets as something that needs attention.
    """
    rows = [item for item in items if not item.ok or item.quiet][:MAX_CARD_ITEMS]
    return [
        {
            key: value
            for key, value in {
                # 0.7: the recorder is no integration that fails to load.
                "kind": "recorder"
                if item.kind == KIND_INTEGRATION and item.integration == "recorder"
                else CARD_KINDS.get(item.kind, "entity"),
                "ok": item.ok,
                "name": item.name[:MAX_FIELD],
                "since": item.as_dict().get("since"),
                "value": item.value,
                "unit": item.unit,
                "state": item.state,
                "entity_id": item.id if item.id and "." in item.id else None,
                "device_id": item.device_id,
                "icon": item.icon,
                "group": item.group,
                # What "Ignore" offers: the integration, the threshold, a hint.
                "integration": item.integration,
                "threshold": item.threshold,
                "hint": item.hint,
                "quiet": item.quiet or None,
                "entry_id": item.entry_id,
                "title": item.title[:MAX_FIELD] if item.title else None,
                "entry_state": item.entry_state,
                "detail": item.detail[: MAX_FIELD * 2] if item.detail else None,
                "device_ids": list(item.device_ids[:20]) or None,
                "key": item.key,
            }.items()
            if value is not None
        }
        for item in rows
    ]
