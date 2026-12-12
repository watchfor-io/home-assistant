"""Watch evaluators: decide inside Home Assistant whether a watch is OK.

Each evaluator subscribes only to what it needs (exact entities through
``async_track_state_change_event`` or the target helper, a few registry
events, or a timer) and keeps only bounded per-entity bookkeeping. The
heartbeat manager calls :meth:`Evaluator.evaluate` and turns the result
into WatchFor pings.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, override

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    EVENT_STATE_CHANGED,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, State, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.target import (
    TargetStateChangedData,
    async_track_target_selector_state_change_event,
)
from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration
from homeassistant.util import dt as dt_util

from . import describe
from .const import (
    CONF_BACKUP_MAX_AGE_HOURS,
    CONF_BATTERY_THRESHOLD,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_INCLUDE_UNKNOWN,
    CONF_INTEGRATION_GRACE_MINUTES,
    CONF_UNAVAILABLE_MINUTES,
    CONF_UPDATE_DAYS,
    DEFAULT_BACKUP_MAX_AGE_HOURS,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_INTEGRATION_GRACE_MINUTES,
    DEFAULT_UNAVAILABLE_MINUTES,
    DEFAULT_UPDATE_DAYS,
    DOMAIN,
)

# Domains whose entities represent physical devices for "device health".
DEVICE_DOMAINS: Final = frozenset(
    {
        "alarm_control_panel",
        "binary_sensor",
        "camera",
        "climate",
        "cover",
        "fan",
        "humidifier",
        "lawn_mower",
        "light",
        "lock",
        "media_player",
        "sensor",
        "siren",
        "switch",
        "vacuum",
        "valve",
        "water_heater",
    }
)
# Integrations whose entities are not physical devices.
SKIP_PLATFORMS: Final = frozenset(
    {DOMAIN, "backup", "sun", "template", "group", "derivative", "utility_meter"}
)

CONDITION_BELOW: Final = "below"
CONDITION_ABOVE: Final = "above"
CONDITION_STATE_IS: Final = "state_is"
CONDITION_STATE_NOT: Final = "state_not"
CONDITION_UNAVAILABLE: Final = "unavailable"
CONDITION_STALE: Final = "stale"
CONDITION_ATTRIBUTE_IS: Final = "attribute_is"
CONDITION_HAPPENS_BY: Final = "happens_by"
CONDITIONS: Final = (
    CONDITION_BELOW,
    CONDITION_ABOVE,
    CONDITION_STATE_IS,
    CONDITION_STATE_NOT,
    CONDITION_UNAVAILABLE,
    CONDITION_STALE,
    CONDITION_ATTRIBUTE_IS,
    CONDITION_HAPPENS_BY,
)
TRIGGER_STATE: Final = "state"
TRIGGER_AUTOMATION: Final = "automation"
TRIGGER_EVENT: Final = "event"


@dataclass(frozen=True, slots=True)
class WatchResult:
    """Outcome of one evaluation."""

    ok: bool | None
    reason: str
    problems: int = 0


class Evaluator(ABC):
    """Base class: one watch evaluated inside Home Assistant."""

    kind: str = "preset"
    sends_keepalive: bool = True
    tick_interval: timedelta | None = timedelta(seconds=60)

    def __init__(self, hass: HomeAssistant, key: str, name: str) -> None:
        """Store identity; subscriptions start in async_start."""
        self.hass = hass
        self.key = key
        self.name = name
        self._unsubs: list[CALLBACK_TYPE] = []
        self._on_change: Callable[[], None] | None = None
        self._on_occurrence: Callable[[str], None] | None = None

    @property
    def lang(self) -> str:
        """The system language now (it can change while Home Assistant runs)."""
        return describe.language(self.hass)

    async def async_start(
        self,
        on_change: Callable[[], None],
        on_occurrence: Callable[[str], None] | None = None,
    ) -> None:
        """Subscribe to whatever can change the result."""
        self._on_change = on_change
        self._on_occurrence = on_occurrence
        await self._async_subscribe()

    async def _async_subscribe(self) -> None:
        """Override to subscribe; default relies on the periodic tick only."""

    @callback
    def stop(self) -> None:
        """Remove every subscription."""
        while self._unsubs:
            self._unsubs.pop()()

    @callback
    def _changed(self, *_: Any) -> None:
        if self._on_change is not None:
            self._on_change()

    @abstractmethod
    def evaluate(self, now: datetime) -> WatchResult:
        """Return the current result (no I/O)."""


# --------------------------------------------------------------------- presets


class BackupEvaluator(Evaluator):
    """Backups: last automatic backup failed or is too old."""

    tick_interval = timedelta(minutes=15)

    def __init__(
        self, hass: HomeAssistant, key: str, name: str, options: Mapping[str, Any]
    ) -> None:
        """Read thresholds from the options."""
        super().__init__(hass, key, name)
        self.max_age = timedelta(
            hours=float(
                options.get(CONF_BACKUP_MAX_AGE_HOURS, DEFAULT_BACKUP_MAX_AGE_HOURS)
            )
        )
        self._event_entity: str | None = None
        self._last_success_entity: str | None = None
        self._next_entity: str | None = None

    def _find_entities(self) -> None:
        registry = er.async_get(self.hass)
        self._event_entity = registry.async_get_entity_id(
            "event", "backup", "automatic_backup_event"
        )
        self._last_success_entity = registry.async_get_entity_id(
            "sensor", "backup", "last_successful_automatic_backup"
        )
        self._next_entity = registry.async_get_entity_id(
            "sensor", "backup", "next_scheduled_automatic_backup"
        )

    @override
    async def _async_subscribe(self) -> None:
        self._find_entities()
        ids = [e for e in (self._event_entity, self._last_success_entity) if e]
        if ids:
            self._unsubs.append(
                async_track_state_change_event(self.hass, ids, self._changed)
            )

    @property
    def available(self) -> bool:
        """Return True when Home Assistant's backup entities exist."""
        if self._event_entity is None and self._last_success_entity is None:
            self._find_entities()
        return self._last_success_entity is not None

    @property
    def scheduled(self) -> bool:
        """Return True when automatic backups are scheduled or have run."""
        if not self.available:
            return False
        for entity_id in (self._next_entity, self._last_success_entity):
            state = self.hass.states.get(entity_id) if entity_id else None
            if state is not None and dt_util.parse_datetime(state.state) is not None:
                return True
        return False

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        if not self.available:
            return WatchResult(False, describe.text(self.lang, "backup_not_setup"), 1)
        last_success: datetime | None = None
        if self._last_success_entity and (
            state := self.hass.states.get(self._last_success_entity)
        ):
            last_success = dt_util.parse_datetime(state.state)
        if self._event_entity and (state := self.hass.states.get(self._event_entity)):
            event_type = state.attributes.get("event_type")
            event_at = dt_util.parse_datetime(state.state)
            if (
                event_type == "failed"
                and event_at is not None
                and (last_success is None or event_at > last_success)
            ):
                reason = state.attributes.get("failed_reason")
                if reason:
                    msg = describe.text(self.lang, "backup_failed", reason=reason)
                else:
                    msg = describe.text(self.lang, "backup_failed_noreason")
                return WatchResult(False, msg, 1)
        if last_success is None:
            key = "backup_never" if self.scheduled else "backup_not_setup"
            return WatchResult(False, describe.text(self.lang, key), 1)
        if now - last_success > self.max_age:
            return WatchResult(
                False,
                describe.text(
                    self.lang,
                    "backup_old",
                    time=describe.format_time(last_success, now),
                ),
                1,
            )
        return WatchResult(
            True,
            describe.text(
                self.lang, "backup_ok", time=describe.format_time(last_success, now)
            ),
        )


class DeviceHealthEvaluator(Evaluator):
    """Device health: devices unavailable for N minutes, low batteries."""

    def __init__(
        self, hass: HomeAssistant, key: str, name: str, options: Mapping[str, Any]
    ) -> None:
        """Read thresholds and exclusions from the options."""
        super().__init__(hass, key, name)
        self.unavailable_for = timedelta(
            minutes=float(
                options.get(CONF_UNAVAILABLE_MINUTES, DEFAULT_UNAVAILABLE_MINUTES)
            )
        )
        self.include_unknown = bool(options.get(CONF_INCLUDE_UNKNOWN, False))
        self.battery_threshold = float(
            options.get(CONF_BATTERY_THRESHOLD, DEFAULT_BATTERY_THRESHOLD)
        )
        self.exclude_entities = set(options.get(CONF_EXCLUDE_ENTITIES) or [])
        self.exclude_devices = set(options.get(CONF_EXCLUDE_DEVICES) or [])
        self._entities: dict[str, str] = {}
        self._batteries: dict[str, str] = {}
        self._dirty = True

    @override
    async def _async_subscribe(self) -> None:
        @callback
        def mark_dirty(_: Event[Any]) -> None:
            self._dirty = True

        self._unsubs.append(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, mark_dirty)
        )
        self._unsubs.append(
            self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, mark_dirty)
        )

    def _rebuild(self) -> None:
        """Map entity_id → device_id for every watched device entity."""
        registry = er.async_get(self.hass)
        devices = dr.async_get(self.hass)
        result: dict[str, str] = {}
        for entry in registry.entities.values():
            if (
                entry.device_id is None
                or entry.disabled_by is not None
                or entry.entity_category is not None
                or entry.platform in SKIP_PLATFORMS
                or entry.domain not in DEVICE_DOMAINS
                or entry.entity_id in self.exclude_entities
                or entry.device_id in self.exclude_devices
            ):
                continue
            device = devices.async_get(entry.device_id)
            if device is None or device.disabled_by is not None:
                continue
            result[entry.entity_id] = entry.device_id
        self._entities = result
        self._batteries = self._battery_entities()
        self._dirty = False

    def _battery_entities(self) -> dict[str, str]:
        """Battery entities have entity_category diagnostic in many integrations."""
        registry = er.async_get(self.hass)
        result: dict[str, str] = {}
        for entry in registry.entities.values():
            if entry.device_id is None or entry.disabled_by is not None:
                continue
            if entry.domain not in ("sensor", "binary_sensor"):
                continue
            device_class = entry.device_class or entry.original_device_class
            if device_class != "battery" or entry.platform in SKIP_PLATFORMS:
                continue
            if (
                entry.entity_id in self.exclude_entities
                or entry.device_id in self.exclude_devices
            ):
                continue
            result[entry.entity_id] = entry.device_id
        return result

    @property
    def watched_count(self) -> int:
        """Number of devices currently watched."""
        if self._dirty:
            self._rebuild()
        return len(set(self._entities.values()))

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        if self._dirty:
            self._rebuild()
        devices = dr.async_get(self.hass)
        bad_states = {STATE_UNAVAILABLE}
        if self.include_unknown:
            bad_states.add(STATE_UNKNOWN)

        # A device counts as unavailable when ALL its watched entities are.
        per_device: dict[str, list[State | None]] = {}
        for entity_id, device_id in self._entities.items():
            per_device.setdefault(device_id, []).append(self.hass.states.get(entity_id))
        unavailable: list[tuple[datetime, str]] = []
        for device_id, states in per_device.items():
            present = [s for s in states if s is not None]
            if not present or any(s.state not in bad_states for s in present):
                continue
            since = max(s.last_changed for s in present)
            if now - since < self.unavailable_for:
                continue
            device = devices.async_get(device_id)
            name = (device.name_by_user or device.name) if device else device_id
            unavailable.append((since, name or device_id))
        unavailable.sort()

        low: list[str] = []
        for entity_id, device_id in self._batteries.items():
            state = self.hass.states.get(entity_id)
            if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                continue
            device = devices.async_get(device_id)
            name = (device.name_by_user or device.name) if device else None
            name = name or describe.entity_name(self.hass, entity_id)
            if entity_id.startswith("binary_sensor."):
                if state.state == "on":
                    low.append(describe.text(self.lang, "battery_item_low", name=name))
                continue
            try:
                value = float(state.state)
            except ValueError:
                continue
            if value < self.battery_threshold:
                low.append(
                    describe.text(
                        self.lang,
                        "battery_item",
                        name=name,
                        value=describe.format_number(round(value)),
                    )
                )

        parts: list[str] = []
        if unavailable:
            items = [
                describe.text(
                    self.lang,
                    "item_unavailable",
                    name=name,
                    since=describe.text(
                        self.lang, "since", time=describe.format_time(since, now)
                    ),
                )
                for since, name in unavailable
            ]
            parts.append(
                describe.text(
                    self.lang,
                    "devices_unavailable",
                    count=len(items),
                    items=describe.join_items(self.lang, items),
                )
            )
        if low:
            parts.append(
                describe.text(
                    self.lang,
                    "batteries_low",
                    count=len(low),
                    items=describe.join_items(self.lang, sorted(low)),
                )
            )
        if parts:
            return WatchResult(False, ". ".join(parts), len(unavailable) + len(low))
        return WatchResult(
            True,
            describe.text(
                self.lang,
                "devices_ok",
                devices=describe.plural(self.lang, "device", len(per_device)),
            ),
        )


class SystemHealthEvaluator(Evaluator):
    """System health: old pending updates, open repairs, failing integrations."""

    def __init__(
        self, hass: HomeAssistant, key: str, name: str, options: Mapping[str, Any]
    ) -> None:
        """Read thresholds from the options."""
        super().__init__(hass, key, name)
        self.update_age = timedelta(
            days=float(options.get(CONF_UPDATE_DAYS, DEFAULT_UPDATE_DAYS))
        )
        self.integration_grace = timedelta(
            minutes=float(
                options.get(
                    CONF_INTEGRATION_GRACE_MINUTES, DEFAULT_INTEGRATION_GRACE_MINUTES
                )
            )
        )
        self._failing_since: dict[str, datetime] = {}

    @override
    async def _async_subscribe(self) -> None:
        self._unsubs.append(
            self.hass.bus.async_listen(
                ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, self._changed
            )
        )

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        parts: list[str] = []
        problems = 0

        updates: list[str] = []
        for state in self.hass.states.async_all("update"):
            if state.state != "on" or now - state.last_changed < self.update_age:
                continue
            updates.append(
                describe.text(
                    self.lang,
                    "update_item",
                    name=state.attributes.get("title")
                    or state.attributes.get("friendly_name")
                    or state.entity_id,
                    version=state.attributes.get("latest_version") or "",
                ).strip()
            )
        if updates:
            problems += len(updates)
            parts.append(
                describe.text(
                    self.lang,
                    "updates_pending",
                    days=describe.format_number(self.update_age.days),
                    items=describe.join_items(self.lang, sorted(updates)),
                )
            )

        repairs: list[str] = []
        for issue in ir.async_get(self.hass).issues.values():
            if not issue.active or issue.dismissed_version is not None:
                continue
            if issue.domain == DOMAIN:
                continue
            repairs.append(issue.issue_domain or issue.domain)
        if repairs:
            problems += len(repairs)
            counted = sorted({f"{d} ×{repairs.count(d)}" for d in set(repairs)})
            parts.append(
                describe.text(
                    self.lang,
                    "repairs_open",
                    count=len(repairs),
                    items=describe.join_items(self.lang, counted),
                )
            )

        failing: list[str] = []
        seen: set[str] = set()
        for entry in self.hass.config_entries.async_entries():
            if entry.disabled_by is not None or entry.domain == DOMAIN:
                continue
            if entry.state not in (
                ConfigEntryState.SETUP_ERROR,
                ConfigEntryState.SETUP_RETRY,
                ConfigEntryState.MIGRATION_ERROR,
            ):
                continue
            seen.add(entry.entry_id)
            since = self._failing_since.setdefault(entry.entry_id, now)
            if now - since < self.integration_grace:
                continue
            state_key = f"state_{entry.state.value}"
            failing.append(
                describe.text(
                    self.lang,
                    "integration_item",
                    name=integration_name(self.hass, entry.domain),
                    state=describe.text(self.lang, state_key),
                )
            )
        for entry_id in set(self._failing_since) - seen:
            del self._failing_since[entry_id]
        if failing:
            problems += len(failing)
            parts.append(
                describe.text(
                    self.lang,
                    "integrations_failing",
                    items=describe.join_items(self.lang, sorted(failing)),
                )
            )
        if parts:
            return WatchResult(False, ". ".join(parts), problems)
        return WatchResult(True, describe.text(self.lang, "system_ok"))


def integration_name(hass: HomeAssistant, domain: str) -> str:
    """Return the integration's product name.

    Never the entry title: it often holds an e-mail address or a username.
    """
    try:
        return async_get_loaded_integration(hass, domain).name
    except IntegrationNotLoaded:
        return domain


# ---------------------------------------------------------------------- custom


@dataclass(frozen=True, slots=True)
class WatchSpec:
    """A custom watch as stored in the config entry options."""

    id: str
    name: str
    target: Mapping[str, Any]
    condition: str
    value: str = ""
    attribute: str = ""
    for_minutes: float = 0
    stale_hours: float = 24
    stale_basis: str = "last_reported"
    deadline: str = "07:00"
    trigger: str = TRIGGER_STATE
    event_type: str = ""
    integration: str = ""
    severity: str = "warning"

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> WatchSpec:
        """Build from stored options (tolerant to missing keys)."""
        return cls(
            id=str(data["id"]),
            name=str(data.get("name") or "Watch"),
            target=dict(data.get("target") or {}),
            condition=str(data.get("condition") or CONDITION_UNAVAILABLE),
            value=str(data.get("value") or ""),
            attribute=str(data.get("attribute") or ""),
            for_minutes=float(data.get("for_minutes") or 0),
            stale_hours=float(data.get("stale_hours") or 24),
            stale_basis=str(data.get("stale_basis") or "last_reported"),
            deadline=str(data.get("deadline") or "07:00")[:5],
            trigger=str(data.get("trigger") or TRIGGER_STATE),
            event_type=str(data.get("event_type") or ""),
            integration=str(data.get("integration") or ""),
            severity=str(data.get("severity") or "warning"),
        )

    @property
    def key(self) -> str:
        """Heartbeat key in the entry data."""
        return f"watch_{self.id}"

    @property
    def is_schedule(self) -> bool:
        """Return True for 'must happen by T' watches (cron heartbeat)."""
        return self.condition == CONDITION_HAPPENS_BY

    def cron_expression(self) -> str:
        """Daily cron expression for the deadline (minute hour * * *)."""
        hour, _, minute = self.deadline.partition(":")
        return f"{int(minute or 0)} {int(hour)} * * *"


def has_target(target: Mapping[str, Any]) -> bool:
    """Return True when the target selects anything."""
    return any(
        target.get(key)
        for key in ("entity_id", "device_id", "area_id", "floor_id", "label_id")
    )


# People, phones and places: never pulled in through an area, label, device or
# integration, and their location never leaves the house.
SENSITIVE_DOMAINS: Final = frozenset({"person", "device_tracker", "zone"})
LOCATION_ATTRIBUTES: Final = frozenset(
    {
        "latitude",
        "longitude",
        "gps_accuracy",
        "altitude",
        "location",
        "address",
        "street",
        "street_number",
        "postal_code",
        "city",
        "country",
        "locality",
        "sub_locality",
        "administrative_area",
        "location_name",
        "geocoded_location",
    }
)


def is_sensitive(hass: HomeAssistant, entity_id: str) -> bool:
    """Return True for people, trackers, zones and location sensors."""
    domain = entity_id.partition(".")[0]
    if domain in SENSITIVE_DOMAINS:
        return True
    if domain != "sensor":
        return False
    if "geocoded_location" in entity_id or entity_id.endswith("_location"):
        return True
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and (entry.unique_id or "").endswith("geocoded_location"):
        return True
    state = hass.states.get(entity_id)
    return state is not None and bool({"latitude", "longitude"} & set(state.attributes))


def explicit_entities(target: Mapping[str, Any]) -> set[str]:
    """Entities picked one by one in a target."""
    value = target.get("entity_id")
    if isinstance(value, str):
        return {value}
    return {str(item) for item in value or []}


def drop_sensitive(
    hass: HomeAssistant, ids: set[str], target: Mapping[str, Any]
) -> set[str]:
    """Keep sensitive entities only when they were picked individually."""
    explicit = explicit_entities(target)
    return {i for i in ids if i in explicit or not is_sensitive(hass, i)}


def watch_has_sensitive(hass: HomeAssistant, spec: WatchSpec) -> bool:
    """Return True when a watch includes a person, phone or location."""
    return spec.attribute.casefold() in LOCATION_ATTRIBUTES or any(
        is_sensitive(hass, entity_id) for entity_id in explicit_entities(spec.target)
    )


def resolve_entities(
    hass: HomeAssistant, target: Mapping[str, Any], integration: str = ""
) -> set[str]:
    """Expand a target (and optional integration filter) to entity ids now."""
    from homeassistant.helpers.target import (  # noqa: PLC0415
        TargetSelection,
        async_extract_referenced_entity_ids,
    )

    ids: set[str] = set()
    if has_target(target):
        selected = async_extract_referenced_entity_ids(
            hass,
            TargetSelection(dict(target)),
            expand_group=False,
            primary_entities_only=False,
        )
        ids = selected.referenced | selected.indirectly_referenced
    if integration:
        registry = er.async_get(hass)
        platform_ids = {
            entry.entity_id
            for entry in registry.entities.values()
            if entry.platform == integration and entry.disabled_by is None
        }
        ids = (ids & platform_ids) if has_target(target) else platform_ids
    return drop_sensitive(hass, ids, target)


class CustomEvaluator(Evaluator):
    """A user-defined watch over any entities, devices, areas or labels."""

    kind = "custom"

    def __init__(self, hass: HomeAssistant, spec: WatchSpec) -> None:
        """Store the spec."""
        super().__init__(hass, spec.key, spec.name)
        self.spec = spec
        self.entity_ids: set[str] = set()
        self._since: dict[str, datetime] = {}
        if spec.is_schedule:
            self.sends_keepalive = False
            self.tick_interval = None

    @override
    async def _async_subscribe(self) -> None:
        spec = self.spec
        if spec.is_schedule and spec.trigger == TRIGGER_EVENT and spec.event_type:
            self._unsubs.append(
                self.hass.bus.async_listen(spec.event_type, self._event_happened)
            )
            return
        if spec.is_schedule and spec.trigger == TRIGGER_AUTOMATION:
            self.entity_ids = resolve_entities(self.hass, spec.target, spec.integration)
            self._unsubs.append(
                self.hass.bus.async_listen("automation_triggered", self._automation_ran)
            )
            return
        if has_target(spec.target):
            integration = spec.integration

            def entity_filter(ids: set[str]) -> set[str]:
                ids = drop_sensitive(self.hass, ids, spec.target)
                if not integration:
                    return ids
                registry = er.async_get(self.hass)
                return {
                    i
                    for i in ids
                    if (e := registry.async_get(i)) is not None
                    and e.platform == integration
                }

            def on_entities(
                added: set[str], removed: set[str], states: Mapping[str, State | None]
            ) -> None:
                self.entity_ids = set(states)
                for entity_id in removed:
                    self._since.pop(entity_id, None)
                self._changed()

            self._unsubs.append(
                await async_track_target_selector_state_change_event(
                    self.hass,
                    dict(spec.target),
                    self._state_changed,
                    entity_filter,
                    on_entities,
                    primary_entities_only=False,
                )
            )
            if not self.entity_ids:
                self.entity_ids = resolve_entities(
                    self.hass, spec.target, spec.integration
                )
        elif spec.integration:
            self._track_integration()

    def _track_integration(self) -> None:
        """Integration-only target: re-resolve on entity registry changes."""
        state_unsub: list[CALLBACK_TYPE] = []

        @callback
        def resubscribe(_: Event[Any] | None = None) -> None:
            ids = resolve_entities(self.hass, {}, self.spec.integration)
            if ids == self.entity_ids and state_unsub:
                return
            self.entity_ids = ids
            if state_unsub:
                state_unsub.pop()()
            state_unsub.append(
                async_track_state_change_event(
                    self.hass, ids, self._plain_state_changed
                )
            )
            self._changed()

        resubscribe()
        self._unsubs.append(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, resubscribe)
        )
        self._unsubs.append(lambda: state_unsub.pop()() if state_unsub else None)

    @callback
    def _plain_state_changed(self, event: Event[Any]) -> None:
        if self.spec.is_schedule:
            self._maybe_occurrence(
                event.data.get("new_state"), event.data.get("old_state")
            )
            return
        self._changed()

    @callback
    def _state_changed(self, data: TargetStateChangedData) -> None:
        if self.spec.is_schedule:
            event = data.state_change_event
            self._maybe_occurrence(event.data["new_state"], event.data["old_state"])
            return
        self._changed()

    @callback
    def _maybe_occurrence(self, new: State | None, old: State | None) -> None:
        if new is None or new.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        if old is not None and old.state == new.state:
            return
        if self.spec.value and not _state_matches(
            new.state, self.spec.value, new.domain
        ):
            return
        if self._on_occurrence:
            self._on_occurrence(describe.entity_name(self.hass, new.entity_id))

    @callback
    def _automation_ran(self, event: Event[Any]) -> None:
        if event.data.get("entity_id") in self.entity_ids and self._on_occurrence:
            self._on_occurrence(str(event.data.get("name") or event.data["entity_id"]))

    @callback
    def _event_happened(self, event: Event[Any]) -> None:
        if self._on_occurrence:
            self._on_occurrence(str(event.event_type))

    def preview(self) -> str:
        """Plain-language description of the rule."""
        return describe_rule(self.hass, self.spec, self.entity_ids or None)

    @override
    def evaluate(self, now: datetime) -> WatchResult:
        spec = self.spec
        if spec.is_schedule:
            return WatchResult(None, "")
        items: list[str] = []
        current: set[str] = set()
        for entity_id in sorted(self.entity_ids):
            state = self.hass.states.get(entity_id)
            item = self._check(entity_id, state, now)
            if item is None:
                self._since.pop(entity_id, None)
                continue
            current.add(entity_id)
            since = self._since.setdefault(entity_id, _since_default(spec, state, now))
            if now - since < timedelta(minutes=spec.for_minutes):
                continue
            items.append(item)
        for entity_id in set(self._since) - current:
            del self._since[entity_id]
        if items:
            return WatchResult(
                False,
                describe.text(
                    self.lang,
                    "reason_entities",
                    count=len(items),
                    items=describe.join_items(self.lang, items),
                ),
                len(items),
            )
        return WatchResult(
            True, describe.text(self.lang, "ok_entities", count=len(self.entity_ids))
        )

    def _check(self, entity_id: str, state: State | None, now: datetime) -> str | None:
        """Return a problem description for one entity, or None when fine."""
        spec = self.spec
        lang = self.lang
        name = describe.entity_name(self.hass, entity_id)
        if spec.condition == CONDITION_UNAVAILABLE:
            if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                since = state.last_changed if state else None
                return describe.text(
                    lang,
                    "item_unavailable",
                    name=name,
                    since=describe.text(
                        lang, "since", time=describe.format_time(since, now)
                    ),
                )
            return None
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        private = is_sensitive(self.hass, entity_id) or (
            spec.attribute.casefold() in LOCATION_ATTRIBUTES
        )
        if spec.condition == CONDITION_STALE:
            basis: datetime = getattr(state, spec.stale_basis, state.last_reported)
            if now - basis > timedelta(hours=spec.stale_hours):
                return describe.text(
                    lang, "item_stale", name=name, time=describe.format_time(basis, now)
                )
            return None
        if spec.condition in (CONDITION_ABOVE, CONDITION_BELOW):
            try:
                value = float(state.state)
                limit = float(spec.value)
            except ValueError:
                return None
            bad = value > limit if spec.condition == CONDITION_ABOVE else value < limit
            if not bad:
                return None
            if private:
                return describe.text(lang, "item_matched", name=name)
            unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
            return describe.text(
                lang,
                "item_value",
                name=name,
                value=describe.format_number(round(value, 2)),
                unit=f" {unit}" if unit else "",
            )
        if spec.condition == CONDITION_STATE_IS:
            if _state_matches(state.state, spec.value, state.domain):
                if private:
                    return describe.text(lang, "item_matched", name=name)
                return describe.text(
                    lang,
                    "item_state",
                    name=name,
                    value=describe.state_label(self.hass, state),
                )
            return None
        if spec.condition == CONDITION_STATE_NOT:
            if not _state_matches(state.state, spec.value, state.domain):
                if private:
                    return describe.text(lang, "item_matched", name=name)
                return describe.text(
                    lang,
                    "item_state",
                    name=name,
                    value=describe.state_label(self.hass, state),
                )
            return None
        if spec.condition == CONDITION_ATTRIBUTE_IS:
            attr = state.attributes.get(spec.attribute)
            if attr is not None and str(attr).casefold() == spec.value.casefold():
                if private:
                    return describe.text(lang, "item_matched", name=name)
                return describe.text(
                    lang,
                    "item_attribute",
                    name=name,
                    attribute=spec.attribute,
                    value=str(attr),
                )
            return None
        return None


def _state_matches(state: str, value: str, domain: str = "") -> bool:
    wanted = {
        describe.normalize_state_value(domain, v).casefold()
        for v in value.split(",")
        if v.strip()
    }
    return state.casefold() in wanted


def _since_default(spec: WatchSpec, state: State | None, now: datetime) -> datetime:
    """When did the problem start? Exact for pure state conditions."""
    if state is not None and spec.condition in (
        CONDITION_STATE_IS,
        CONDITION_STATE_NOT,
        CONDITION_UNAVAILABLE,
    ):
        return state.last_changed
    return now


def describe_rule(
    hass: HomeAssistant, spec: WatchSpec, entity_ids: set[str] | None = None
) -> str:
    """Plain-language preview, e.g. 'Alert me if any battery in Garage drops below 20 %'."""
    lang = describe.language(hass)
    ids = (
        entity_ids
        if entity_ids is not None
        else resolve_entities(hass, spec.target, spec.integration)
    )
    who = describe.describe_target(
        hass, lang, spec.target, ids, integration=spec.integration or None
    )
    if spec.is_schedule:
        if spec.trigger == TRIGGER_EVENT:
            who = f"“{spec.event_type}”"
            happened = describe.text(lang, "happened_event")
        elif spec.trigger == TRIGGER_AUTOMATION:
            happened = describe.text(lang, "happened_automation")
        elif spec.value:
            happened = describe.text(
                lang,
                "happened_state_to",
                value=describe.value_label(hass, ids, spec.value),
            )
        else:
            happened = describe.text(lang, "happened_state")
        return describe.text(
            lang, "preview_happens_by", who=who, happened=happened, time=spec.deadline
        )
    unit = ""
    if ids and spec.condition in (CONDITION_ABOVE, CONDITION_BELOW):
        units = {
            hass.states.get(i).attributes.get(ATTR_UNIT_OF_MEASUREMENT)  # type: ignore[union-attr]
            for i in ids
            if hass.states.get(i) is not None
        }
        if len(units) == 1 and (only := units.pop()):
            unit = f" {only}"
    shown_value = spec.value
    if spec.condition in (CONDITION_STATE_IS, CONDITION_STATE_NOT):
        shown_value = describe.value_label(hass, ids, spec.value)
        if lang == "en":
            shown_value = shown_value.lower()
    what = describe.text(
        lang,
        f"cond_{spec.condition}",
        value=shown_value,
        unit=unit,
        attribute=spec.attribute,
        hours=describe.format_number(spec.stale_hours),
    )
    result = describe.text(lang, "preview_prefix", who=who, what=what)
    if spec.for_minutes and spec.condition not in (CONDITION_STALE,):
        result += describe.text(
            lang, "preview_for", minutes=describe.format_number(spec.for_minutes)
        )
    return result


def device_class_of(state: State) -> str | None:
    """Return the device class attribute of a state."""
    value = state.attributes.get(ATTR_DEVICE_CLASS)
    return str(value) if value else None


__all__ = [
    "CONDITIONS",
    "EVENT_STATE_CHANGED",
    "BackupEvaluator",
    "CustomEvaluator",
    "DeviceHealthEvaluator",
    "Evaluator",
    "SystemHealthEvaluator",
    "WatchResult",
    "WatchSpec",
    "describe_rule",
    "device_class_of",
    "resolve_entities",
]
