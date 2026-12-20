"""Sensors a watch names, and what to do when they leave (0.5.0).

Four cases are told apart per entity:

* **gone**: neither a state nor an entity registry entry: deleted, renamed
  outside the registry, or re-paired under a new id. Counted once it has been
  gone for ``GONE_GRACE`` on end (the clock survives reloads and restarts),
  never while Home Assistant starts.
* **can't report**: still in Home Assistant, but unavailable (its integration
  isn't running, the device is offline or out of reach).
* **turned off**: disabled by the person, its device or its integration
  entry. Not an alarm; nothing checks it.
* **renamed**: the registry knows the same sensor (platform + unique id)
  under a new entity id. The watch follows it by itself.

A snapshot of every watched entity is kept while it is there (name, device,
area, class and the hardware address its integration knows it by), so a gone
sensor still has a name a person knows and a replacement can be found: the
same Zigbee device re-paired under another integration (ZHA → Zigbee2MQTT)
has the same IEEE address, a re-added Wi-Fi device the same MAC.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
import re
from typing import Any, Final

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_CLASS, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.storage import Store
from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration
from homeassistant.util import dt as dt_util

from . import describe
from .const import DOMAIN
from .zigbee import KIND_Z2M, async_find_coordinators, coordinator_status

PRESENT: Final = "present"
UNAVAILABLE: Final = "unavailable"
DISABLED: Final = "disabled"
GONE: Final = "gone"

# Gone this long without a break before it counts (a re-paired device or a
# reloaded YAML entity is back within moments; MQTT discovery after a broker
# or Zigbee2MQTT restart within a minute or two).
GONE_GRACE: Final = timedelta(minutes=15)
# Unavailable this long on end before "can't report" is a problem.
UNAVAILABLE_GRACE: Final = timedelta(minutes=15)
# Added to Home Assistant this recently: a likely replacement.
RECENT_STRONG: Final = timedelta(days=2)
RECENT_WEAK: Final = timedelta(days=14)
# A candidate this good is "the same sensor" (same hardware address).
STRONG_SCORE: Final = 100
# Names this alike (shared words / all words) make a suggestion on their own.
STRONG_NAME_MATCH: Final = 0.5
MAX_CANDIDATES: Final = 6

STORE_VERSION: Final = 1
STORE_SAVE_DELAY: Final = 30

# Safety sensors: a watch over these says plainly that nothing protects that
# spot while they are gone.
LEAK_CLASSES: Final = frozenset({"moisture"})
SMOKE_CLASSES: Final = frozenset({"smoke", "gas", "carbon_monoxide", "safety"})

_COLON8 = re.compile(r"(?<![0-9a-f:])((?:[0-9a-f]{2}:){7}[0-9a-f]{2})(?![0-9a-f:])")
_HEX16 = re.compile(r"0x([0-9a-f]{16})(?![0-9a-f])")
_COLON6 = re.compile(r"(?<![0-9a-f:])((?:[0-9a-f]{2}:){5}[0-9a-f]{2})(?![0-9a-f:])")
_TOKEN = re.compile(r"[a-z0-9]+")
# Words that say nothing about which sensor it is.
_NOISE: Final = frozenset(
    {
        "binary",
        "sensor",
        "the",
        "a",
        "and",
        "of",
        "zigbee",
        "zigbee2mqtt",
        "zha",
        "mqtt",
        "ias",
        "zone",
    }
)


def hardware_ids(*texts: object) -> set[str]:
    """Zigbee IEEE (``ieee:<16 hex>``) and MAC (``mac:<12 hex>``) addresses in texts.

    ZHA writes ``00:15:8d:00:01:23:45:67``, Zigbee2MQTT ``0x00158d0001234567``;
    both read as the same ``ieee:00158d0001234567``.
    """
    found: set[str] = set()
    for text in texts:
        if not isinstance(text, str) or not text:
            continue
        low = text.lower()
        found.update(f"ieee:{m.replace(':', '')}" for m in _COLON8.findall(low))
        found.update(f"ieee:{m}" for m in _HEX16.findall(low))
        found.update(f"mac:{m.replace(':', '')}" for m in _COLON6.findall(low))
    return found


def humanize(entity_id: str) -> str:
    """``binary_sensor.kitchen_leak_1`` → ``Kitchen leak 1`` (nothing better known)."""
    words = entity_id.partition(".")[2].replace("_", " ").strip()
    return (words[:1].upper() + words[1:]) if words else entity_id


def _tokens(*texts: str | None) -> set[str]:
    return {
        t
        for text in texts
        if text
        for t in _TOKEN.findall(text.lower())
        if t not in _NOISE and len(t) > 1
    }


def _device_class(
    hass: HomeAssistant, entry: er.RegistryEntry | None, entity_id: str
) -> str | None:
    raw = (entry.device_class or entry.original_device_class) if entry else None
    if raw is None and (state := hass.states.get(entity_id)) is not None:
        raw = state.attributes.get(ATTR_DEVICE_CLASS)
    return str(raw) if raw else None


def turned_off_by_you(hass: HomeAssistant, entry: er.RegistryEntry) -> bool:
    """Disabled by a person: the entity itself, or its device.

    An integration (or its config entry) that is turned off disables its
    entities too; that is not "you turned this sensor off": the sensor can't
    report, and that stays a problem.
    """
    if entry.disabled_by is er.RegistryEntryDisabler.USER:
        return True
    if entry.disabled_by is er.RegistryEntryDisabler.DEVICE and entry.device_id:
        device = dr.async_get(hass).async_get(entry.device_id)
        return getattr(device, "disabled_by", None) is dr.DeviceEntryDisabler.USER
    return False


def off_with_integration(hass: HomeAssistant, entity_id: str) -> bool:
    """Disabled with its integration or device, not by you: it can't report.

    Home Assistant leaves such entities out of area, device, label and
    integration lookups, so a watch over those has to remember them.
    """
    entry = er.async_get(hass).async_get(entity_id)
    return (
        entry is not None
        and entry.disabled_by is not None
        and not turned_off_by_you(hass, entry)
    )


@callback
def sensor_status(hass: HomeAssistant, entity_id: str) -> str:
    """present, unavailable, disabled or gone (see the module docstring)."""
    entry = er.async_get(hass).async_get(entity_id)
    state = hass.states.get(entity_id)
    if entry is None and state is None:
        return GONE
    if entry is not None and entry.disabled_by is not None:
        return DISABLED if turned_off_by_you(hass, entry) else UNAVAILABLE
    if state is None or state.state == STATE_UNAVAILABLE:
        return UNAVAILABLE
    return PRESENT


@callback
def snapshot(hass: HomeAssistant, entity_id: str) -> dict[str, Any] | None:
    """What Home Assistant knows about an entity now (None when it is gone)."""
    entry = er.async_get(hass).async_get(entity_id)
    state = hass.states.get(entity_id)
    if entry is None and state is None:
        return None
    name = describe.entity_name(hass, entity_id)
    snap: dict[str, Any] = {
        "domain": entity_id.partition(".")[0],
        "name": name if name != entity_id else None,
        "device_class": _device_class(hass, entry, entity_id),
    }
    texts: list[str | None] = []
    if entry is not None:
        snap["platform"] = entry.platform
        snap["unique_id"] = entry.unique_id
        snap["created_at"] = entry.created_at.isoformat()
        texts.append(entry.unique_id)
        area_id = entry.area_id
        if entry.device_id and (
            device := dr.async_get(hass).async_get(entry.device_id)
        ):
            snap["device_id"] = entry.device_id
            snap["device_name"] = device.name_by_user or device.name
            area_id = area_id or device.area_id
            texts += _pair_values(device.identifiers)
            texts += _pair_values(
                device.connections if isinstance(device, dr.DeviceEntry) else ()
            )
        if area_id and (area := ar.async_get(hass).async_get_area(area_id)):
            snap["area"] = area.name
    if hw := sorted(hardware_ids(*texts)):
        snap["hardware"] = hw
    return {k: v for k, v in snap.items() if v not in (None, "", [])}


# Words in an entity id that say what kind of sensor it was (for a sensor
# gone before 0.5.0 kept a snapshot: the leak and smoke wording stays).
_GUESSED_CLASSES: Final = (
    (re.compile(r"(?:^|_)(?:w?leak|moisture|water|flood)(?:_|$)"), "moisture"),
    (re.compile(r"(?:^|_)(?:smoke|fire)(?:_|$)"), "smoke"),
    (re.compile(r"(?:^|_)(?:gas|methane|lpg)(?:_|$)"), "gas"),
    (re.compile(r"(?:^|_)(?:co|carbon_monoxide)(?:_|$)"), "carbon_monoxide"),
)


@callback
def snapshot_from_registry(
    hass: HomeAssistant, entity_id: str
) -> dict[str, Any] | None:
    """What Home Assistant's registry still keeps about a removed entity.

    For a watch from before 0.5.0 (no snapshot): the platform, the unique id
    (ZHA's and Zigbee2MQTT's carry the device's IEEE address), the name and
    class set by hand (removed devices are not read).
    """
    deleted = next(
        (
            e
            for e in er.async_get(hass).deleted_entities.values()
            if e.entity_id == entity_id
        ),
        None,
    )
    if deleted is None:
        return None
    hardware = sorted(hardware_ids(deleted.unique_id))
    snap: dict[str, Any] = {
        "domain": entity_id.partition(".")[0],
        "platform": deleted.platform,
        "unique_id": deleted.unique_id,
        "name": deleted.name,
        # Only a class set by hand is a fact; a guess from the id is kept
        # apart (the leak/smoke wording only, never for matching or WatchFor).
        "device_class": deleted.device_class,
        "class_guess": guess_class(entity_id),
        "hardware": hardware,
        "created_at": deleted.created_at.isoformat(),
        "from_registry": True,
    }
    if deleted.area_id and (area := ar.async_get(hass).async_get_area(deleted.area_id)):
        snap["area"] = area.name
    return {k: v for k, v in snap.items() if v not in (None, "", [])}


def _pair_values(pairs: Iterable[Any]) -> list[str]:
    """The second item of each (domain, id) pair, skipping malformed ones.

    Registry data written by older integrations can hold pairs that are not
    two strings (a one-item tuple, a bare string); one of those must never
    stop the integration from starting.
    """
    values: list[str] = []
    for pair in pairs or ():
        if (
            isinstance(pair, (tuple, list))
            and len(pair) >= 2
            and isinstance(pair[1], str)
        ):
            values.append(pair[1])
    return values


def guess_class(entity_id: str) -> str | None:
    """A leak, smoke, gas or CO sensor by its entity id, else None."""
    object_id = entity_id.partition(".")[2]
    for pattern, device_class in _GUESSED_CLASSES:
        if pattern.search(object_id):
            return device_class
    return None


def display_name(
    hass: HomeAssistant, entity_id: str, snap: Mapping[str, Any] | None
) -> str:
    """The name a person knows: live, then remembered, then from the id.

    A remembered "Kitchen leak sensor Water leak" (device name + the
    entity's own name) reads as the device: "Kitchen leak sensor".
    """
    name = describe.entity_name(hass, entity_id)
    if name != entity_id:
        return name
    if snap:
        remembered = str(snap.get("name") or "")
        device_name = str(snap.get("device_name") or "")
        if device_name and (not remembered or remembered.startswith(device_name)):
            return device_name
        if remembered:
            return remembered
    return humanize(entity_id)


def safety_kind(snap: Mapping[str, Any] | None, entity_id: str = "") -> str | None:
    """Leak or smoke for the sensors that protect a spot, else None.

    Without a known class, the entity id tells (``…_water_leak``, ``…_smoke``).
    """
    snap = snap or {}
    device_class = (
        snap.get("device_class")
        or snap.get("class_guess")
        or (guess_class(entity_id) if entity_id else None)
    )
    if device_class in LEAK_CLASSES:
        return "leak"
    if device_class in SMOKE_CLASSES:
        return "smoke"
    return None


@callback
def renamed_to(hass: HomeAssistant, snap: Mapping[str, Any] | None) -> str | None:
    """The new entity id of the same sensor (same platform and unique id)."""
    if not snap or not snap.get("platform") or not snap.get("unique_id"):
        return None
    return er.async_get(hass).async_get_entity_id(
        str(snap["domain"]), str(snap["platform"]), str(snap["unique_id"])
    )


@dataclass(frozen=True, slots=True)
class Candidate:
    """A sensor that could take a gone one's place."""

    entity_id: str
    name: str
    score: int
    # same_sensor (the very entity, back), same_device (same hardware address
    # or device), similar_name, new, same_kind
    reason: str
    integration: str = ""
    # How alike the names are (0 … 1).
    similarity: float = 0.0

    @property
    def strong(self) -> bool:
        """The same device: safe to take without asking (if allowed)."""
        return self.score >= STRONG_SCORE

    @property
    def suggestable(self) -> bool:
        """Good enough to offer as the one-click suggestion.

        A real signal only: the same device (address or device), or names
        clearly alike. "Added recently" alone is never enough.
        """
        return self.strong or self.similarity >= STRONG_NAME_MATCH

    def as_dict(self) -> dict[str, Any]:
        """For the card and the websocket."""
        return {
            "entity_id": self.entity_id,
            "name": self.name,
            "reason": self.reason,
            "strong": self.strong,
            "integration": self.integration,
        }


@callback
def candidates(
    hass: HomeAssistant,
    snap: Mapping[str, Any] | None,
    entity_id: str,
    *,
    exclude: Iterable[str] = (),
    limit: int = MAX_CANDIDATES,
) -> list[Candidate]:
    """Sensors that could replace a gone one, best first.

    Same domain, and the same device class when it is known. The very
    entity back in Home Assistant (re-paired under the same id) comes first,
    then the same hardware address; then names alike, sensors added recently
    and the same area.
    """
    snap = snap or {}
    domain = str(snap.get("domain") or entity_id.partition(".")[0])
    wanted_class = snap.get("device_class")
    hardware = set(snap.get("hardware") or [])
    words = _tokens(snap.get("name"), snap.get("device_name"), humanize(entity_id))
    area = snap.get("area")
    skip = set(exclude)
    now = dt_util.utcnow()
    devices = dr.async_get(hass)
    areas = ar.async_get(hass)
    found: list[Candidate] = []
    for entry in er.async_get(hass).entities.values():
        if (
            entry.domain != domain
            or entry.disabled_by is not None
            or entry.platform == DOMAIN
            or entry.entity_id in skip
        ):
            continue
        same = entry.entity_id == entity_id
        device_class = _device_class(hass, entry, entry.entity_id)
        if wanted_class and device_class != wanted_class and not same:
            continue
        device = devices.async_get(entry.device_id) if entry.device_id else None
        texts: list[str | None] = [entry.unique_id]
        if device is not None:
            texts += _pair_values(device.identifiers)
            texts += _pair_values(
                device.connections if isinstance(device, dr.DeviceEntry) else ()
            )
        score, reason = 0, "same_kind"
        if (hardware and hardware & hardware_ids(*texts)) or (
            snap.get("device_id") and entry.device_id == snap.get("device_id")
        ):
            score, reason = STRONG_SCORE, "same_device"
        if same:
            score, reason = 2 * STRONG_SCORE, "same_sensor"
        name = describe.entity_name(hass, entry.entity_id)
        device_name = (device.name_by_user or device.name) if device else None
        theirs = _tokens(name, device_name, entry.original_name, entry.entity_id)
        similar = 0.0
        if words and theirs:
            similar = len(words & theirs) / len(words | theirs)
            if similar >= 0.25 and reason == "same_kind":
                reason = "similar_name"
            score += round(similar * 40)
        age = now - entry.created_at
        if age <= RECENT_STRONG:
            score += 25
            if reason == "same_kind":
                reason = "new"
        elif age <= RECENT_WEAK:
            score += 10
        area_id = entry.area_id or (device.area_id if device else None)
        if area and area_id and (a := areas.async_get_area(area_id)) and a.name == area:
            score += 10
        found.append(
            Candidate(
                entity_id=entry.entity_id,
                name=name if name != entry.entity_id else humanize(entry.entity_id),
                score=score,
                reason=reason,
                integration=entry.platform,
                similarity=round(similar, 2),
            )
        )
    found.sort(key=lambda c: (-c.score, c.name.casefold(), c.entity_id))
    return found[:limit]


def store_key(entry_id: str) -> str:
    """Storage key of an entry's sensor memory."""
    return f"{DOMAIN}.{entry_id}.sensors"


class SensorMemory:
    """Snapshots and "gone since" clocks of one entry's watches, across restarts.

    ``snapshots``: entity id → snapshot (kept while any watch names it).
    ``gone``: watch key → entity id → when it was first seen gone (ISO).
    ``notified``: "watch key|entity id" pairs already told in a notification.
    ``covered``: watch key → the entities its area, device, label or
    integration covered (a deleted one stays gone, not silently dropped).
    ``unavailable``: watch key → entity id → since when it can't report.
    ``alarm``: watch key → entity id → its last real reading, when that was
    the alarm (0.7): ``{"since": ISO, "text": "Bathroom leak sensor: wet",
    "last": "wet", "reading": {...}}``. ``reading`` (0.7.1) is the state and
    what translates it (platform, translation key, device class, unit): the
    word is made when shown, in the language then. ``last`` is the word it
    was given (all an alarm kept by 0.7.0 has); empty for a private sensor.
    While the sensor can't report the alarm stands, also after a restart.
    ``hidden`` (0.7.2): watch key → entity id → since when a Zigbee
    coordinator that can't speak hides it (its held verdict lasts a week).
    ``fresh`` (0.7.2): watch key → entity id → since when it has its own
    "can't report" grace (its coordinator back, it still unavailable).
    """

    def __init__(self, hass: HomeAssistant, entry_id: str | None) -> None:
        """Without an entry id it lives in memory only (tests, previews)."""
        self._hass = hass
        self._store: Store[dict[str, Any]] | None = (
            Store(hass, STORE_VERSION, store_key(entry_id)) if entry_id else None
        )
        self.snapshots: dict[str, dict[str, Any]] = {}
        self.gone: dict[str, dict[str, str]] = {}
        self.notified: set[str] = set()
        self.covered: dict[str, list[str]] = {}
        self.unavailable: dict[str, dict[str, str]] = {}
        self.alarm: dict[str, dict[str, dict[str, Any]]] = {}
        self.hidden: dict[str, dict[str, str]] = {}
        self.fresh: dict[str, dict[str, str]] = {}
        self.loaded = False

    async def async_load(self) -> None:
        """Read what was saved, once (a damaged file reads as nothing)."""
        if self._store is None or self.loaded:
            return
        self.loaded = True
        data = await self._store.async_load()
        if not isinstance(data, dict):
            return
        snapshots = data.get("snapshots")
        if isinstance(snapshots, dict):
            self.snapshots = {
                str(k): dict(v) for k, v in snapshots.items() if isinstance(v, dict)
            }
        gone = data.get("gone")
        if isinstance(gone, dict):
            self.gone = {
                str(k): {str(e): str(t) for e, t in v.items()}
                for k, v in gone.items()
                if isinstance(v, dict)
            }
        notified = data.get("notified")
        if isinstance(notified, list):
            self.notified = {str(x) for x in notified}
        covered = data.get("covered")
        if isinstance(covered, dict):
            self.covered = {
                str(k): [str(e) for e in v]
                for k, v in covered.items()
                if isinstance(v, list)
            }
        unavailable = data.get("unavailable")
        if isinstance(unavailable, dict):
            self.unavailable = {
                str(k): {str(e): str(t) for e, t in v.items()}
                for k, v in unavailable.items()
                if isinstance(v, dict)
            }
        for name in ("hidden", "fresh"):
            raw = data.get(name)
            if isinstance(raw, dict):
                setattr(
                    self,
                    name,
                    {
                        str(k): {str(e): str(t) for e, t in v.items()}
                        for k, v in raw.items()
                        if isinstance(v, dict)
                    },
                )
        alarm = data.get("alarm")
        if isinstance(alarm, dict):
            self.alarm = {
                str(k): {
                    str(e): {
                        "since": str(a["since"]),
                        "text": str(a.get("text") or ""),
                        "last": str(a.get("last") or ""),
                        "reading": _reading_row(a.get("reading")),
                    }
                    for e, a in v.items()
                    if isinstance(a, dict) and a.get("since")
                }
                for k, v in alarm.items()
                if isinstance(v, dict)
            }

    def _data(self) -> dict[str, Any]:
        return {
            "snapshots": self.snapshots,
            "gone": self.gone,
            "notified": sorted(self.notified),
            "covered": self.covered,
            "unavailable": self.unavailable,
            "alarm": self.alarm,
            "hidden": self.hidden,
            "fresh": self.fresh,
        }

    @callback
    def save(self) -> None:
        """Save a little later (changes are batched)."""
        if self._store is not None:
            self._store.async_delay_save(self._data, STORE_SAVE_DELAY)

    @callback
    def save_now(self) -> None:
        """Write at once (a held alarm begins or ends)."""
        if self._store is not None:
            self._hass.async_create_task(
                self._store.async_save(self._data()), "watchfor: save held alarms"
            )

    async def async_remove(self) -> None:
        """Delete what was saved (the entry is removed); nothing is written later."""
        if self._store is not None:
            await self._store.async_remove()

    @callback
    def remember(self, hass: HomeAssistant, entity_ids: Iterable[str]) -> None:
        """Refresh the snapshots of the entities that are there now."""
        changed = False
        for entity_id in entity_ids:
            snap = snapshot(hass, entity_id)
            if snap is None:
                continue
            old = self.snapshots.get(entity_id)
            # Keep what a restored placeholder doesn't know (its name, area).
            merged = {**(old or {}), **snap}
            if merged != old:
                self.snapshots[entity_id] = merged
                changed = True
        if changed:
            self.save()

    def gone_clock(self, key: str) -> dict[str, datetime]:
        """When each of a watch's entities was first seen gone."""
        out: dict[str, datetime] = {}
        for entity_id, raw in (self.gone.get(key) or {}).items():
            if (when := dt_util.parse_datetime(raw)) is not None:
                out[entity_id] = when
        return out

    @callback
    def set_gone_clock(self, key: str, clock: Mapping[str, datetime]) -> None:
        """Store a watch's clock (only when it changed)."""
        raw = {e: t.isoformat() for e, t in clock.items()}
        if raw == (self.gone.get(key) or {}):
            return
        if raw:
            self.gone[key] = raw
        else:
            self.gone.pop(key, None)
        self.save()

    def clock(
        self, store: Mapping[str, Mapping[str, str]], key: str
    ) -> dict[str, datetime]:
        """A watch's per-entity times from one of the stores."""
        out: dict[str, datetime] = {}
        for entity_id, raw in (store.get(key) or {}).items():
            if (when := dt_util.parse_datetime(raw)) is not None:
                out[entity_id] = when
        return out

    @callback
    def set_watch_facts(
        self,
        key: str,
        covered: Iterable[str],
        unavailable: Mapping[str, datetime],
        hidden: Mapping[str, datetime] | None = None,
        fresh: Mapping[str, datetime] | None = None,
    ) -> None:
        """Store what a watch covers, since when sensors can't report or are hidden."""
        changed = False
        for store, clock in ((self.hidden, hidden), (self.fresh, fresh)):
            raw_clock = {e: t.isoformat() for e, t in (clock or {}).items()}
            if raw_clock != (store.get(key) or {}):
                if raw_clock:
                    store[key] = raw_clock
                else:
                    store.pop(key, None)
                changed = True
        covered_list = sorted(covered)
        if covered_list != self.covered.get(key, []):
            if covered_list:
                self.covered[key] = covered_list
            else:
                self.covered.pop(key, None)
            changed = True
        raw = {e: t.isoformat() for e, t in unavailable.items()}
        if raw != (self.unavailable.get(key) or {}):
            if raw:
                self.unavailable[key] = raw
            else:
                self.unavailable.pop(key, None)
            changed = True
        if changed:
            self.save()

    def alarm_facts(
        self, key: str
    ) -> dict[str, tuple[datetime, str, str, dict[str, str]]]:
        """A watch's held alarms: since when, what it said, its word, its reading."""
        out: dict[str, tuple[datetime, str, str, dict[str, str]]] = {}
        for entity_id, raw in (self.alarm.get(key) or {}).items():
            if (when := dt_util.parse_datetime(raw.get("since", ""))) is not None:
                out[entity_id] = (
                    when,
                    raw.get("text", ""),
                    raw.get("last", ""),
                    _reading_row(raw.get("reading")),
                )
        return out

    @callback
    def set_alarm(
        self,
        key: str,
        alarm: Mapping[str, tuple[datetime, str, str, Mapping[str, str]]],
    ) -> None:
        """Store a watch's held alarms (only when they changed)."""
        raw = {
            e: {
                "since": t.isoformat(),
                "text": text,
                "last": last,
                "reading": dict(reading),
            }
            for e, (t, text, last, reading) in alarm.items()
        }
        before = self.alarm.get(key) or {}
        if raw == before:
            return
        if raw:
            self.alarm[key] = raw
        else:
            self.alarm.pop(key, None)
        # A hold that begins or ends is written at once: a crash right after
        # a leak is seen must not lose it. Anything else waits for the batch.
        if set(raw) != set(before):
            self.save_now()
        else:
            self.save()

    @callback
    def drop_covered(self, pairs: Iterable[tuple[str, str]]) -> bool:
        """Stop expecting these (watch key, entity id) of an empty area or device."""
        changed = False
        for key, entity_id in pairs:
            covered = self.covered.get(key)
            if covered and entity_id in covered:
                covered.remove(entity_id)
                if not covered:
                    del self.covered[key]
                changed = True
        if changed:
            self.save()
        return changed

    @callback
    def forget(self, keep_entities: Iterable[str], keep_watches: Iterable[str]) -> None:
        """Drop what no watch names any more."""
        entities = set(keep_entities)
        watches = set(keep_watches)
        before = (len(self.snapshots), len(self.gone), len(self.notified))
        # In place: evaluators hold these very dicts.
        for key in set(self.snapshots) - entities:
            del self.snapshots[key]
        for key in set(self.gone) - watches:
            del self.gone[key]
        self.notified = {n for n in self.notified if n.partition("|")[0] in watches}
        for store in (
            self.covered,
            self.unavailable,
            self.alarm,
            self.hidden,
            self.fresh,
        ):
            for key in set(store) - watches:
                del store[key]
        if before != (len(self.snapshots), len(self.gone), len(self.notified)):
            self.save()


def _reading_row(raw: Any) -> dict[str, str]:
    """A kept reading as strings; nothing when missing (an alarm kept by 0.7.0)."""
    if not isinstance(raw, dict):
        return {}
    return {str(k): str(v) for k, v in raw.items() if v is not None}


DATA_MEMORY: Final = f"{DOMAIN}_sensor_memory"


@callback
def shared_memory(hass: HomeAssistant, entry_id: str) -> SensorMemory:
    """One memory per entry for as long as Home Assistant runs.

    Reloads (every options change) reuse it, so nothing waits on a delayed
    save in between.
    """
    memories: dict[str, SensorMemory] = hass.data.setdefault(DATA_MEMORY, {})
    if entry_id not in memories:
        memories[entry_id] = SensorMemory(hass, entry_id)
    return memories[entry_id]


async def async_remove_shared_memory(hass: HomeAssistant, entry_id: str) -> None:
    """The entry is removed: drop its memory and the saved file."""
    memory = hass.data.get(DATA_MEMORY, {}).pop(entry_id, None)
    if memory is None:
        memory = SensorMemory(hass, entry_id)
    await memory.async_remove()


@callback
def why_cant_report(hass: HomeAssistant, entity_id: str) -> tuple[str, bool] | None:
    """(integration, turned off) when that integration keeps a sensor from reporting.

    Its config entry turned off (e.g. ZHA switched off to free the stick),
    not loaded, or (Zigbee2MQTT) the bridge its device hangs off offline.
    None when nothing better than "offline" is known.
    """
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    config_entry = (
        hass.config_entries.async_get_entry(entry.config_entry_id)
        if entry.config_entry_id
        else None
    )
    if config_entry is not None and (
        config_entry.disabled_by is not None
        or config_entry.state is not ConfigEntryState.LOADED
    ):
        try:
            name = async_get_loaded_integration(hass, entry.platform).name
        except IntegrationNotLoaded:
            name = entry.platform
        return name, config_entry.disabled_by is not None
    if entry.device_id is None:
        return None
    device = dr.async_get(hass).async_get(entry.device_id)
    via = device.via_device_id if isinstance(device, dr.DeviceEntry) else None
    if via is None:
        return None
    for coordinator in async_find_coordinators(hass):
        if coordinator.kind != KIND_Z2M or coordinator.device_id != via:
            continue
        if coordinator_status(hass, coordinator).online is False:
            return "Zigbee2MQTT", False
    return None


@callback
def integration_down(hass: HomeAssistant, entity_id: str) -> str | None:
    """The integration an unavailable sensor waits for, if known (see why_cant_report)."""
    why = why_cant_report(hass, entity_id)
    return why[0] if why else None
