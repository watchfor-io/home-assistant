"""Sensor values for WatchFor's sensor groups (``watchfor.report/v2``).

Home Assistant sends, WatchFor judges: for a watch whose WatchFor monitor has
sensor groups switched on, Home Assistant sends the *values* of the watch's
sensors (a full snapshot every few minutes, changes in between) and WatchFor
decides with the groups' rules (water leak, smoke, batteries, offline
devices, …). Everything here is pure: items from states, their order, and
cutting a snapshot into chunks of at most 9,800 bytes that are each valid
JSON. Sending is in ``sensor_groups.py``.

Privacy (stricter than the v1 watch reports):

* only ``sensor`` and ``binary_sensor`` entities of the watch;
* never people, phones, zones or location sensors, not even picked one by one;
* classes outside the allow-list (motion, occupancy, presence, sound, energy,
  anything without a class, …) only say whether they are online
  (``scope: availability``): never their state or when it changed;
* no attributes; names, areas and states are cleaned and clipped;
* keys are opaque, ``sha256(per-install salt + registry id)``, so they
  survive renames and cannot be linked across homes.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import contextlib
from dataclasses import dataclass
import hashlib
import json
import math
import re
from typing import Any, Final
import unicodedata

from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from . import describe
from .report import area_name
from .watches import is_sensitive

REPORT_SCHEMA_V2: Final = "watchfor.report/v2"
# Ingest keeps the first 10,240 bytes of a body; a chunk stays well below.
MAX_CHUNK_BYTES: Final = 9_800
MAX_PARTS: Final = 32
MAX_ITEMS_PER_CHUNK: Final = 500
# The largest plan judges 1,000 sensors per home; never more than that.
MAX_SNAPSHOT_ITEMS: Final = 1_000
# WatchFor judges at most this many items of one delta.
MAX_DELTA_ITEMS: Final = 64
TEXT_MAX: Final = 200
STATE_MAX: Final = 40
UNIT_MAX: Final = 20

SCOPE_FULL: Final = "full"
SCOPE_AVAILABILITY: Final = "availability"
SENT_DOMAINS: Final = frozenset({"sensor", "binary_sensor"})

# Classes whose state or value is sent. Everything else (motion, occupancy,
# presence, sound, vibration, moving, light, lock, plug, running, energy,
# gas or water volume, no class at all, …) only says online/offline.
FULL_CLASSES: Final[Mapping[str, frozenset[str]]] = {
    "binary_sensor": frozenset(
        {
            "moisture",
            "smoke",
            "gas",
            "carbon_monoxide",
            "safety",
            "battery",
            "door",
            "window",
            "garage_door",
            "opening",
            "problem",
            "cold",
            "heat",
            "tamper",
            "connectivity",
            "power",
        }
    ),
    "sensor": frozenset(
        {
            "temperature",
            "humidity",
            "battery",
            "power",
            "illuminance",
            "carbon_monoxide",
            "carbon_dioxide",
            "moisture",
            "pm1",
            "pm25",
            "pm10",
            "volatile_organic_compounds",
            "volatile_organic_compounds_parts",
            "nitrogen_dioxide",
            "ozone",
            "atmospheric_pressure",
            "pressure",
        }
    ),
}

# The order inside every snapshot (and across its chunks): leak first, then
# smoke/gas/CO, batteries, offline devices, the rest. If a plan cap or lost
# chunks cut a snapshot short, the important sensors still arrived.
PRIORITY_LEAK: Final = 0
PRIORITY_ALARM: Final = 1
PRIORITY_BATTERY: Final = 2
PRIORITY_OFFLINE: Final = 3
PRIORITY_OTHER: Final = 4
_PRIORITIES: Final[Mapping[tuple[str, str], int]] = {
    ("binary_sensor", "moisture"): PRIORITY_LEAK,
    ("binary_sensor", "smoke"): PRIORITY_ALARM,
    ("binary_sensor", "gas"): PRIORITY_ALARM,
    ("binary_sensor", "carbon_monoxide"): PRIORITY_ALARM,
    ("binary_sensor", "safety"): PRIORITY_ALARM,
    ("sensor", "carbon_monoxide"): PRIORITY_ALARM,
    ("sensor", "battery"): PRIORITY_BATTERY,
    ("binary_sensor", "battery"): PRIORITY_BATTERY,
}

_CLASS_RE: Final = re.compile(r"^[a-z0-9_]{1,40}$")
# The loose WatchFor ping-path rule: a ping URL never leaves in a name.
_PING_PATH: Final = re.compile(r"/p/[A-Za-z0-9_-]{16,}")
_LINE_BREAKS: Final = frozenset("  ")


def utf16_len(text: str) -> int:
    """Length in UTF-16 code units (how WatchFor counts its limits)."""
    return len(text) + sum(1 for ch in text if ord(ch) > 0xFFFF)


def clip_utf16(text: str, limit: int) -> str:
    """At most ``limit`` UTF-16 units, never splitting a character."""
    if len(text) * 2 <= limit:
        return text
    units = 0
    for index, ch in enumerate(text):
        units += 2 if ord(ch) > 0xFFFF else 1
        if units > limit:
            return text[:index]
    return text


def clean_text(value: object, limit: int = TEXT_MAX) -> str | None:
    """Display text as WatchFor shows it; None when nothing is left.

    Format characters (bidi, zero-width) and U+FFFD go, control characters
    and line breaks become spaces, whitespace collapses, a ping path is
    hidden, and the text is clipped to ``limit`` UTF-16 units.
    """
    if not isinstance(value, str):
        return None
    text = value
    if not (text.isprintable() and "  " not in text and text == text.strip()):
        kept: list[str] = []
        for ch in text:
            category = unicodedata.category(ch)
            if category == "Cf" or ch == "�":
                continue
            kept.append(" " if category == "Cc" or ch in _LINE_BREAKS else ch)
        text = " ".join("".join(kept).split())
    if "/p/" in text:
        text = _PING_PATH.sub("/p/…", text)
    text = clip_utf16(text, limit).rstrip()
    return text or None


def opaque_key(salt: str, value: str) -> str:
    """16 hex characters that stand for ``value`` in this home only."""
    return hashlib.sha256(f"{salt}{value}".encode()).hexdigest()[:16]


def device_key(salt: str, device_id: str) -> str:
    """The opaque key of a device (sensors of one device share it)."""
    return opaque_key(salt, f"device:{device_id}")


def json_number(value: float) -> int | float | None:
    """A finite number, rounded to 4 decimals, without a trailing ``.0``."""
    if not math.isfinite(value):
        return None
    rounded = round(value, 4)
    if rounded.is_integer() and abs(rounded) < 2**53:
        return int(rounded)
    return rounded


def dumps(data: Any) -> str:
    """Compact UTF-8 JSON, keys in the order given."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class ValueItem:
    """One sensor of a values report."""

    key: str
    domain: str
    name: str
    scope: str
    available: bool
    entity_id: str = ""
    key_from_entity_id: bool = False
    area: str | None = None
    device_class: str | None = None
    device: str | None = None
    value: int | float | None = None
    state: str | None = None
    unit: str | None = None
    changed: int | None = None
    reported: int | None = None
    avail_changed: int | None = None
    # "Send entity IDs" (on by default): off leaves ``id`` out.
    send_id: bool = True

    @property
    def priority(self) -> int:
        """Its place in a snapshot (0 = first)."""
        group = _PRIORITIES.get((self.domain, self.device_class or ""))
        if group is not None:
            return group
        return PRIORITY_OTHER if self.available else PRIORITY_OFFLINE

    @property
    def safety(self) -> bool:
        """Leak, smoke, gas and CO: never left out, sent right away."""
        return self.priority <= PRIORITY_ALARM

    @property
    def fingerprint(self) -> tuple[bool, str | None, int | float | None]:
        """What a delta compares: online, state, value."""
        return (self.available, self.state, self.value)

    def as_dict(self) -> dict[str, Any]:
        """The report item (field order as in the contract's examples)."""
        data: dict[str, Any] = {"key": self.key}
        if self.key_from_entity_id:
            data["key_src"] = "entity_id"
        if self.entity_id and self.send_id:
            data["id"] = self.entity_id
        data["name"] = self.name
        if self.area:
            data["area"] = self.area
        data["domain"] = self.domain
        if self.device_class:
            data["class"] = self.device_class
        if self.device:
            data["device"] = self.device
        if self.value is not None:
            data["value"] = self.value
        if self.state is not None:
            data["state"] = self.state
        if self.unit:
            data["unit"] = self.unit
        data["available"] = self.available
        if self.changed is not None:
            data["changed"] = self.changed
        if self.reported is not None:
            data["reported"] = self.reported
        if self.avail_changed is not None:
            data["avail_changed"] = self.avail_changed
        data["scope"] = self.scope
        return data

    def encode(self) -> str:
        """The item as compact JSON."""
        return dumps(self.as_dict())


def sendable(hass: HomeAssistant, entity_id: str) -> bool:
    """A sensor or binary sensor that is not a person, phone or place."""
    return entity_id.partition(".")[0] in SENT_DOMAINS and not is_sensitive(
        hass, entity_id
    )


def deleted_entry(hass: HomeAssistant, entity_id: str) -> Any | None:
    """What the registry still knows about a removed entity (its user settings)."""
    for entry in er.async_get(hass).deleted_entities.values():
        if entry.entity_id == entity_id:
            return entry
    return None


def device_class_of(
    entry: er.RegistryEntry | None, state: State | None, deleted: Any | None = None
) -> str | None:
    """The entity's device class when it is a plain word, else None.

    The registry first (also when the entity is unavailable or only
    restored), then the state, then what a removed entity's settings kept.
    """
    raw = (entry.device_class or entry.original_device_class) if entry else None
    if raw is None and state is not None:
        raw = state.attributes.get(ATTR_DEVICE_CLASS)
    if raw is None and deleted is not None:
        raw = getattr(deleted, "device_class", None)
    value = str(raw) if raw else ""
    return value if _CLASS_RE.match(value) else None


def name_of(
    hass: HomeAssistant,
    entity_id: str,
    entry: er.RegistryEntry | None,
    deleted: Any | None = None,
) -> str:
    """The name a person knows: friendly name, registry names, the device's name.

    The entity id only when nothing else knows it.
    """
    name = describe.entity_name(hass, entity_id)
    if name != entity_id:
        return name
    if entry is not None and entry.device_id:
        device = dr.async_get(hass).async_get(entry.device_id)
        if device is not None and (device.name_by_user or device.name):
            return str(device.name_by_user or device.name)
    if deleted is not None and getattr(deleted, "name", None):
        return str(deleted.name)
    return entity_id


def build_item(
    hass: HomeAssistant,
    entity_id: str,
    salt: str,
    *,
    back_at: Mapping[str, int] | None = None,
    send_ids: bool = True,
) -> ValueItem | None:
    """The report item of one entity now (None: not sent at all).

    ``back_at``: when an entity came back online, as this integration saw
    it (``avail_changed`` of an online sensor; Home Assistant itself keeps
    no such time, and ``last_changed`` would reveal motion).
    ``send_ids`` off: no entity id at all (not as the name either).
    """
    if not sendable(hass, entity_id):
        return None
    domain = entity_id.partition(".")[0]
    entry = er.async_get(hass).async_get(entity_id)
    state = hass.states.get(entity_id)
    # Removed from Home Assistant: the registry may still know a little.
    deleted = (
        deleted_entry(hass, entity_id) if entry is None and state is None else None
    )
    device_class = device_class_of(entry, state, deleted)
    scope = SCOPE_FULL if device_class in FULL_CLASSES[domain] else SCOPE_AVAILABILITY
    available = state is not None and state.state != STATE_UNAVAILABLE
    fields: dict[str, Any] = {}
    if state is not None and not available:
        fields["avail_changed"] = int(state.last_changed_timestamp)
    elif back_at and entity_id in back_at:
        fields["avail_changed"] = back_at[entity_id]
    if state is not None and available and scope == SCOPE_FULL:
        fields["changed"] = int(state.last_changed_timestamp)
        fields["reported"] = int(state.last_reported_timestamp)
        if domain == "sensor":
            with contextlib.suppress(ValueError):
                fields["value"] = json_number(float(state.state))
            unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
            # A unit cut short would be a different unit: left out instead.
            if isinstance(unit, str) and utf16_len(unit) <= UNIT_MAX:
                fields["unit"] = clean_text(unit, UNIT_MAX)
        if fields.get("value") is None:
            fields["state"] = clean_text(state.state.lower(), STATE_MAX)
    name = clean_text(name_of(hass, entity_id, entry, deleted))
    if not send_ids and name == entity_id:
        name = None
    fallback = entity_id if send_ids else (device_class or domain).replace("_", " ")
    return ValueItem(
        key=opaque_key(salt, entry.id if entry else entity_id),
        key_from_entity_id=entry is None,
        entity_id=clean_text(entity_id) or "",
        send_id=send_ids,
        name=name or clean_text(fallback) or "?",
        area=clean_text(area_name(hass, entity_id)),
        domain=domain,
        device_class=device_class,
        device=device_key(salt, entry.device_id) if entry and entry.device_id else None,
        scope=scope,
        available=available,
        **fields,
    )


def order_items(items: Iterable[ValueItem]) -> list[ValueItem]:
    """Safety first, then batteries, offline devices, the rest (stable by id)."""
    return sorted(items, key=lambda item: (item.priority, item.entity_id, item.key))


def cap_items(
    ordered: Sequence[ValueItem], max_sensors: int | None
) -> tuple[list[ValueItem], int]:
    """What a snapshot sends under the plan's cap, and how many are left out.

    Leak, smoke, gas and CO sensors always go (safety is never paywalled);
    the others while their place in the snapshot is under the cap, which is
    how WatchFor counts it too.
    """
    limit = MAX_SNAPSHOT_ITEMS if max_sensors is None else max_sensors
    kept: list[ValueItem] = []
    for item in ordered:
        if len(kept) >= MAX_SNAPSHOT_ITEMS:
            break
        if item.safety or len(kept) < limit:
            kept.append(item)
    return kept, len(ordered) - len(kept)


@dataclass(frozen=True, slots=True)
class Envelope:
    """What every report of one home says about its sender."""

    home: str
    version: str
    instance: str
    interval: int
    units_system: str = "metric"


def units_system(hass: HomeAssistant) -> str:
    """``metric`` or ``us_customary`` (a display hint for WatchFor)."""
    return "us_customary" if hass.config.units is US_CUSTOMARY_SYSTEM else "metric"


def home_name(hass: HomeAssistant) -> str:
    """The home's name as reports carry it."""
    return clean_text(hass.config.location_name or "", 120) or "Home"


def _summary(home: str, tail: str) -> str:
    return clip_utf16(home, TEXT_MAX - utf16_len(tail)) + tail


def snapshot_summary(home: str, total: int, part: int, parts: int) -> str:
    """``Test Home · 6 sensors · values (1/3)``."""
    word = "sensor" if total == 1 else "sensors"
    tail = f" · {total} {word} · values"
    if parts > 1:
        tail += f" ({part + 1}/{parts})"
    return _summary(home, tail)


def delta_summary(home: str, count: int) -> str:
    """``Test Home · 1 change``."""
    return _summary(home, f" · {count} {'change' if count == 1 else 'changes'}")


def render(
    envelope: Envelope,
    *,
    mode: str,
    summary: str,
    sent_at: int,
    batch: Mapping[str, int | str] | None,
    dropped: int,
    items: Sequence[str],
) -> str:
    """One report: the envelope (``summary`` first) around encoded items."""
    head: dict[str, Any] = {
        "summary": summary,
        "schema": REPORT_SCHEMA_V2,
        "mode": mode,
        "source": {
            "kind": "home-assistant",
            "name": envelope.home,
            "version": envelope.version,
            "instance": envelope.instance,
        },
        "sent_at": sent_at,
        "interval": envelope.interval,
    }
    if batch is not None:
        head["batch"] = dict(batch)
    head["units_system"] = envelope.units_system
    head["dropped"] = dropped
    head["items"] = []
    frame = dumps(head)
    # The frame ends with "items":[]} - the items go between the brackets.
    return f"{frame[:-2]}{','.join(items)}]}}"


def _size(text: str) -> int:
    return len(text.encode())


@dataclass(frozen=True, slots=True)
class Snapshot:
    """A full snapshot, cut into chunks of one batch."""

    chunks: tuple[str, ...]
    items: tuple[ValueItem, ...]
    dropped: int


def build_snapshot(
    envelope: Envelope,
    items: Sequence[ValueItem],
    *,
    batch_id: str,
    sent_at: int,
    dropped: int = 0,
) -> Snapshot:
    """Cut ``items`` (already ordered and capped) into chunks of one batch.

    Every chunk is a complete report of at most 9,800 bytes with the same
    ``sent_at`` and ``batch.id``; ``batch.offset`` is the place of its first
    item in the snapshot. Items that would need more than 32 chunks are left
    out and counted in ``dropped``.
    """
    encoded = [item.encode() for item in items]
    count = len(items)
    # The largest the envelope can get (every number at its widest).
    widest = render(
        envelope,
        mode="values",
        summary=snapshot_summary(envelope.home, count, MAX_PARTS - 1, MAX_PARTS),
        sent_at=sent_at,
        batch={
            "id": batch_id,
            "part": MAX_PARTS - 1,
            "parts": MAX_PARTS,
            "total": count,
            "offset": count,
        },
        dropped=dropped + count,
        items=(),
    )
    room = MAX_CHUNK_BYTES - _size(widest)
    groups: list[list[int]] = []
    current: list[int] = []
    used = 0
    for index, text in enumerate(encoded):
        size = _size(text)
        if size > room:
            dropped += 1
            continue
        if current and (used + 1 + size > room or len(current) >= MAX_ITEMS_PER_CHUNK):
            groups.append(current)
            current, used = [], 0
        used += size + (1 if current else 0)
        current.append(index)
    if current or not groups:
        groups.append(current)
    if len(groups) > MAX_PARTS:
        dropped += sum(len(group) for group in groups[MAX_PARTS:])
        groups = groups[:MAX_PARTS]
    total = sum(len(group) for group in groups)
    chunks: list[str] = []
    offset = 0
    for part, group in enumerate(groups):
        chunks.append(
            render(
                envelope,
                mode="values",
                summary=snapshot_summary(envelope.home, total, part, len(groups)),
                sent_at=sent_at,
                batch={
                    "id": batch_id,
                    "part": part,
                    "parts": len(groups),
                    "total": total,
                    "offset": offset,
                },
                dropped=dropped,
                items=[encoded[index] for index in group],
            )
        )
        offset += len(group)
    return Snapshot(
        chunks=tuple(chunks),
        items=tuple(items[index] for group in groups for index in group),
        dropped=dropped,
    )


def build_delta(
    envelope: Envelope, items: Sequence[ValueItem], *, sent_at: int
) -> tuple[str | None, list[ValueItem], list[ValueItem]]:
    """One delta with as many of ``items`` as fit, in their order.

    Returns ``(body, sent, too_big)``: ``body`` is None when nothing fits;
    ``too_big`` are items that can never fit one report (left out for good).
    At most 64 items (what WatchFor judges of a delta) and 9,800 bytes; the
    rest waits for the next delta.
    """
    frame = render(
        envelope,
        mode="delta",
        summary=delta_summary(envelope.home, MAX_DELTA_ITEMS),
        sent_at=sent_at,
        batch=None,
        dropped=0,
        items=(),
    )
    room = MAX_CHUNK_BYTES - _size(frame)
    sent: list[ValueItem] = []
    texts: list[str] = []
    too_big: list[ValueItem] = []
    used = 0
    for item in items:
        if len(sent) >= MAX_DELTA_ITEMS:
            break
        text = item.encode()
        size = _size(text)
        if size > room:
            too_big.append(item)
            continue
        if used + size + (1 if texts else 0) > room:
            break
        used += size + (1 if texts else 0)
        texts.append(text)
        sent.append(item)
    if not sent:
        return None, sent, too_big
    body = render(
        envelope,
        mode="delta",
        summary=delta_summary(envelope.home, len(sent)),
        sent_at=sent_at,
        batch=None,
        dropped=0,
        items=texts,
    )
    return body, sent, too_big
