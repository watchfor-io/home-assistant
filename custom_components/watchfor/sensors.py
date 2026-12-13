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


def hardware_ids(*texts: str | None) -> set[str]:
    """Zigbee IEEE (``ieee:<16 hex>``) and MAC (``mac:<12 hex>``) addresses in texts.

    ZHA writes ``00:15:8d:00:01:23:45:67``, Zigbee2MQTT ``0x00158d0001234567``;
    both read as the same ``ieee:00158d0001234567``.
    """
    found: set[str] = set()
    for text in texts:
        if not text:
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


@callback
def sensor_status(hass: HomeAssistant, entity_id: str) -> str:
    """present, unavailable, disabled or gone (see the module docstring)."""
    entry = er.async_get(hass).async_get(entity_id)
    state = hass.states.get(entity_id)
    if entry is None and state is None:
        return GONE
    if entry is not None and entry.disabled_by is not None:
        return DISABLED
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
            snap["device_name"] = device.name_by_user or device.name
            area_id = area_id or device.area_id
            texts += [ident for _, ident in device.identifiers]
            texts += [conn for _, conn in getattr(device, "connections", ())]
        if area_id and (area := ar.async_get(hass).async_get_area(area_id)):
            snap["area"] = area.name
    if hw := sorted(hardware_ids(*texts)):
        snap["hardware"] = hw
    return {k: v for k, v in snap.items() if v not in (None, "", [])}


def display_name(
    hass: HomeAssistant, entity_id: str, snap: Mapping[str, Any] | None
) -> str:
    """The name a person knows: live, then remembered, then from the id."""
    name = describe.entity_name(hass, entity_id)
    if name != entity_id:
        return name
    if snap:
        if snap.get("name"):
            return str(snap["name"])
        if snap.get("device_name"):
            return str(snap["device_name"])
    return humanize(entity_id)


def safety_kind(snap: Mapping[str, Any] | None) -> str | None:
    """Leak or smoke for the sensors that protect a spot, else None."""
    device_class = (snap or {}).get("device_class")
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
    # same_device (same hardware address), similar_name, new, same_kind
    reason: str
    integration: str = ""

    @property
    def strong(self) -> bool:
        """The same device: safe to take without asking (if allowed)."""
        return self.score >= STRONG_SCORE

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

    Same domain, and the same device class when it is known. The same
    hardware address wins; then names alike, sensors added recently and the
    same area.
    """
    snap = snap or {}
    domain = str(snap.get("domain") or entity_id.partition(".")[0])
    wanted_class = snap.get("device_class")
    hardware = set(snap.get("hardware") or [])
    words = _tokens(snap.get("name"), snap.get("device_name"), humanize(entity_id))
    area = snap.get("area")
    skip = set(exclude) | {entity_id}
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
        device_class = _device_class(hass, entry, entry.entity_id)
        if wanted_class and device_class != wanted_class:
            continue
        device = devices.async_get(entry.device_id) if entry.device_id else None
        texts: list[str | None] = [entry.unique_id]
        if device is not None:
            texts += [ident for _, ident in device.identifiers]
            texts += [conn for _, conn in getattr(device, "connections", ())]
        score, reason = 0, "same_kind"
        if hardware and hardware & hardware_ids(*texts):
            score, reason = STRONG_SCORE, "same_device"
        name = describe.entity_name(hass, entry.entity_id)
        device_name = (device.name_by_user or device.name) if device else None
        theirs = _tokens(name, device_name, entry.original_name, entry.entity_id)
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
    ``rules``: watch key → the severity its "Run Failed" rule was set to for
    gone sensors (cleared once it is back at the watch's own severity).
    """

    def __init__(self, hass: HomeAssistant, entry_id: str | None) -> None:
        """Without an entry id it lives in memory only (tests, previews)."""
        self._store: Store[dict[str, Any]] | None = (
            Store(hass, STORE_VERSION, store_key(entry_id)) if entry_id else None
        )
        self.snapshots: dict[str, dict[str, Any]] = {}
        self.gone: dict[str, dict[str, str]] = {}
        self.notified: set[str] = set()
        self.rules: dict[str, str] = {}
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
        rules = data.get("rules")
        if isinstance(rules, dict):
            self.rules = {str(k): str(v) for k, v in rules.items()}

    def _data(self) -> dict[str, Any]:
        return {
            "snapshots": self.snapshots,
            "gone": self.gone,
            "notified": sorted(self.notified),
            "rules": self.rules,
        }

    @callback
    def save(self) -> None:
        """Save a little later (changes are batched)."""
        if self._store is not None:
            self._store.async_delay_save(self._data, STORE_SAVE_DELAY)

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

    @callback
    def forget(self, keep_entities: Iterable[str], keep_watches: Iterable[str]) -> None:
        """Drop what no watch names any more."""
        entities = set(keep_entities)
        watches = set(keep_watches)
        before = (
            len(self.snapshots),
            len(self.gone),
            len(self.notified),
            len(self.rules),
        )
        # In place: evaluators hold these very dicts.
        for key in set(self.snapshots) - entities:
            del self.snapshots[key]
        for key in set(self.gone) - watches:
            del self.gone[key]
        self.notified = {n for n in self.notified if n.partition("|")[0] in watches}
        for key in set(self.rules) - watches:
            del self.rules[key]
        if before != (
            len(self.snapshots),
            len(self.gone),
            len(self.notified),
            len(self.rules),
        ):
            self.save()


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
def integration_down(hass: HomeAssistant, entity_id: str) -> str | None:
    """The integration an unavailable entity waits for, when that one isn't running.

    Its config entry not loaded, or (Zigbee2MQTT) the bridge its device hangs
    off reporting offline. None when nothing better than "offline" is known.
    """
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    config_entry = (
        hass.config_entries.async_get_entry(entry.config_entry_id)
        if entry.config_entry_id
        else None
    )
    if (
        config_entry is not None
        and config_entry.disabled_by is None
        and config_entry.state is not ConfigEntryState.LOADED
    ):
        try:
            return async_get_loaded_integration(hass, entry.platform).name
        except IntegrationNotLoaded:
            return entry.platform
    if entry.device_id is None:
        return None
    device = dr.async_get(hass).async_get(entry.device_id)
    via = getattr(device, "via_device_id", None)
    if via is None:
        return None
    for coordinator in async_find_coordinators(hass):
        if coordinator.kind != KIND_Z2M or coordinator.device_id != via:
            continue
        if coordinator_status(hass, coordinator).online is False:
            return "Zigbee2MQTT"
    return None
