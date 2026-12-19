"""``watchfor.report/v3``: one complete verdict snapshot of a home (0.6.0).

Home Assistant decides WHAT is a problem; one report carries the verdict of
every watch (a "check") to the home's own token, on change and every 10
minutes. Every report is complete, so a lost or coalesced report never loses
state: the newest one says everything.

The contract lives in tests/fixtures/contract/home-report-v3 (README §3,
"Sender contract", and §3.1, "Building a report"):

* ``summary`` is the first key (a body cut by the ingest still yields it)
  and at most 200 characters (older readers show a longer one as nothing).
* Checks go problems first, then by group (safety, devices offline, critical
  batteries, low batteries, system, my watches); more than 64 → the first 64
  and ``checks_truncated``.
* At most 9,800 bytes of UTF-8. The verdict of a sent check (key, group,
  name, status, cause) is never trimmed: OK items go first, then problem
  items (round-robin across checks, each check keeps its problems first),
  then, only when 64 bare verdicts still don't fit, check summaries, then
  names, then the last checks.

This module has no Home Assistant imports: it is the pure builder the
heartbeat manager feeds with the verdicts of its watches.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
import copy
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
import json
import math
import re
from typing import Any, Final

REPORT_SCHEMA_V3: Final = "watchfor.report/v3"
MAX_BYTES: Final = 9_800
MAX_CHECKS: Final = 64
MAX_ITEMS: Final = 50
# Top-level summary: older readers (P0) show a longer one as nothing.
SUMMARY_MAX: Final = 200
CHECK_SUMMARY_MAX: Final = 1_000
NAME_MAX: Final = 120
ITEM_TEXT_MAX: Final = 200
STATE_MAX: Final = 40
VERSION_MAX: Final = 40
LAST_PROBLEM_SUMMARY_MAX: Final = 200
FIX_URL_MAX: Final = 300
ICON_MAX: Final = 70
REFRESH_SECONDS: Final = 600
# A problem that came and went keeps riding along this long after it cleared.
LAST_PROBLEM_SECONDS: Final = 900

MODE_REFRESH: Final = "refresh"
MODE_CHANGE: Final = "change"

GROUP_SAFETY: Final = "safety"
GROUP_DEVICES_OFFLINE: Final = "devices_offline"
GROUP_BATTERIES_LOW: Final = "batteries_low"
GROUP_BATTERIES_CRITICAL: Final = "batteries_critical"
GROUP_SYSTEM: Final = "system"
GROUP_WATCHES: Final = "watches"
# The order checks are sent in (after problems first).
GROUP_ORDER: Final = (
    GROUP_SAFETY,
    GROUP_DEVICES_OFFLINE,
    GROUP_BATTERIES_CRITICAL,
    GROUP_BATTERIES_LOW,
    GROUP_SYSTEM,
    GROUP_WATCHES,
)
BATTERY_GROUPS: Final = frozenset({GROUP_BATTERIES_LOW, GROUP_BATTERIES_CRITICAL})

STATUS_OK: Final = "ok"
STATUS_PROBLEM: Final = "problem"
STATUS_PAUSED: Final = "paused"
STATUS_UNKNOWN: Final = "unknown"
STATUSES: Final = (STATUS_OK, STATUS_PROBLEM, STATUS_PAUSED, STATUS_UNKNOWN)

# Why a check is unknown (v3.2, README §2.7): fixed words, kept in private mode.
PENDING_STARTING: Final = "starting"
PENDING_REASONS: Final = (
    PENDING_STARTING,
    "first_check",
    "waiting_for_sensor",
    "not_seen_yet",
    "sensors_unavailable",
    "nothing_to_check",
    "sensors_gone",
    "schedule",
    "zigbee_waiting",
)

ORIGIN_PRESET: Final = "preset"
ORIGIN_WATCH: Final = "watch"
CAUSE_SENSORS_GONE: Final = "sensors_gone"
# Home Assistant's hint for a problem; WatchFor's own settings decide.
SEVERITY_HINTS: Final = ("critical", "warning", "notify")

LEVEL_OK: Final = "ok"
LEVEL_LOW: Final = "low"
LEVEL_CRITICAL: Final = "critical"

# Patterns of the contract, always used with ``fullmatch`` (Python's ``$``
# also matches before a final newline) and ASCII only.
CHECK_KEY_RE: Final = re.compile(r"[a-z0-9][a-z0-9_]{0,47}", re.ASCII)
WORD_RE: Final = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}", re.ASCII)
# Private mode: an item's state, kind and device class only from these (defaults.json
# private_mode, contract v3.1): a free word could hold a name.
PRIVATE_ITEM_STATES: Final = (
    "OK",
    "Problem",
    "Wet",
    "Dry",
    "Open",
    "Closed",
    "On",
    "Off",
    "Detected",
    "Clear",
    "Online",
    "Offline",
    "Unavailable",
    "Unknown",
    "Low",
    "Critical",
    "Missing",
    "Gone",
)
# 0.7.2, System health: an integration logging far more errors than usual,
# and an app (add-on) that should run but is stopped (contract §2.6a; private
# mode names them "Error log" and "App"). Defined here once, the contract's
# words; report.py gives them to the watches.
KIND_ERROR_SPIKE: Final = "error_spike"
KIND_ADDON_STOPPED: Final = "addon_stopped"
# Home Assistant's report kinds.
PRIVATE_ITEM_KINDS: Final = (
    KIND_ADDON_STOPPED,
    "attribute",
    "backup",
    "coordinator",
    "device_offline",
    KIND_ERROR_SPIKE,
    "event_missing",
    "host_cpu",
    "host_database",
    "host_disk",
    "host_memory",
    "integration_failed",
    "low_battery",
    "repair",
    "sensor_removed",
    "stale",
    "state",
    "threshold",
    "update_pending",
)
# Home Assistant's device classes (2026.12).
PRIVATE_DEVICE_CLASSES: Final = (
    "absolute_humidity",
    "apparent_power",
    "aqi",
    "area",
    "atmospheric_pressure",
    "awning",
    "battery",
    "battery_charging",
    "blind",
    "blood_glucose_concentration",
    "button",
    "carbon_dioxide",
    "carbon_monoxide",
    "cold",
    "conductivity",
    "connectivity",
    "current",
    "curtain",
    "damper",
    "data_rate",
    "data_size",
    "date",
    "dehumidifier",
    "distance",
    "door",
    "doorbell",
    "duration",
    "energy",
    "energy_distance",
    "energy_storage",
    "enum",
    "firmware",
    "frequency",
    "garage",
    "garage_door",
    "gas",
    "gate",
    "glass_break",
    "heat",
    "humidifier",
    "humidity",
    "identify",
    "illuminance",
    "irradiance",
    "light",
    "lock",
    "moisture",
    "monetary",
    "motion",
    "moving",
    "nitrogen_dioxide",
    "nitrogen_monoxide",
    "nitrous_oxide",
    "occupancy",
    "opening",
    "outlet",
    "ozone",
    "ph",
    "plug",
    "pm1",
    "pm10",
    "pm25",
    "pm4",
    "power",
    "power_factor",
    "precipitation",
    "precipitation_intensity",
    "presence",
    "pressure",
    "problem",
    "projector",
    "radon",
    "reactive_energy",
    "reactive_power",
    "receiver",
    "restart",
    "running",
    "safety",
    "shade",
    "shutter",
    "signal_strength",
    "smoke",
    "sound",
    "sound_pressure",
    "speaker",
    "speed",
    "sulphur_dioxide",
    "switch",
    "tamper",
    "temperature",
    "temperature_delta",
    "timestamp",
    "tv",
    "update",
    "uptime",
    "vibration",
    "volatile_organic_compounds",
    "volatile_organic_compounds_parts",
    "voltage",
    "volume",
    "volume_flow_rate",
    "volume_storage",
    "water",
    "weight",
    "wind_direction",
    "wind_speed",
    "window",
)
# Private mode: a watch is named only "Watch <n>" (README §10).
PRIVATE_WATCH_NAME_RE: Final = re.compile(r"Watch [0-9]{1,3}", re.ASCII)
ICON_RE: Final = re.compile(r"mdi:[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
FIX_URL_RE: Final = re.compile(
    r"https://my\.home-assistant\.io/redirect/[a-z0-9_]{1,64}/"
    r"(?:\?[A-Za-z0-9._~%=&+-]{1,200})?",
    re.ASCII,
)
INSTANCE_RE: Final = re.compile(r"[0-9a-f]{64}", re.ASCII)
TIME_ZONE_RE: Final = re.compile(
    r"[A-Za-z][A-Za-z0-9_+-]{0,63}(?:/[A-Za-z0-9_+-]{1,63}){0,3}", re.ASCII
)
LANGUAGE_RE: Final = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}", re.ASCII)


# ------------------------------------------------------------------ batteries


@dataclass(frozen=True, slots=True)
class BatteryThresholds:
    """Low and critical battery limits in % (critical is lower)."""

    low: float = 20
    critical: float = 5
    critical_safety: float = 10


def battery_level(pct: float, safety: bool, limits: BatteryThresholds) -> str:
    """ok, low or critical: critical at or below the critical limit, then low.

    A battery of a device a Safety check watches has its own (higher)
    critical limit. Home Assistant decides; WatchFor never recomputes it.
    """
    critical = limits.critical_safety if safety else limits.critical
    if pct <= critical:
        return LEVEL_CRITICAL
    if pct <= limits.low:
        return LEVEL_LOW
    return LEVEL_OK


def binary_battery_level(low: bool, *, safety: bool) -> str:
    """A binary "battery low" sensor (no %): on → low, critical with Safety."""
    if not low:
        return LEVEL_OK
    return LEVEL_CRITICAL if safety else LEVEL_LOW


def battery_pct(value: float) -> float | int:
    """The percentage as sent: 0–100, whole numbers without ``.0``."""
    clamped = min(max(float(value), 0.0), 100.0)
    rounded = round(clamped, 1)
    return int(rounded) if rounded.is_integer() else rounded


# ---------------------------------------------------------------------- text


# The Unicode 17.0 ``Cf`` set as the contract pins it (defaults.json
# ``report.format_char_ranges_unicode_17``): removed from every text, like
# lone surrogates and U+FFFD. Never the runtime's own idea of ``Cf``.
_FORMAT_RANGES: Final = (
    (0x00AD, 0x00AD),
    (0x0600, 0x0605),
    (0x061C, 0x061C),
    (0x06DD, 0x06DD),
    (0x070F, 0x070F),
    (0x0890, 0x0891),
    (0x08E2, 0x08E2),
    (0x180E, 0x180E),
    (0x200B, 0x200F),
    (0x202A, 0x202E),
    (0x2060, 0x2064),
    (0x2066, 0x206F),
    (0xFEFF, 0xFEFF),
    (0xFFF9, 0xFFFB),
    (0x110BD, 0x110BD),
    (0x110CD, 0x110CD),
    (0x13430, 0x1343F),
    (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A),
    (0xE0001, 0xE0001),
    (0xE0020, 0xE007F),
)


def _dropped(code: int) -> bool:
    return (
        0xD800 <= code <= 0xDFFF
        or code == 0xFFFD
        or any(low <= code <= high for low, high in _FORMAT_RANGES)
    )


def private_state(state: str) -> str:
    """An item's state in private mode: a word of the fixed vocabulary or "".

    "wet" → "Wet", "Offline 30 min" → "Offline"; anything else could name
    something and is left out.
    """
    words = {word.lower(): word for word in PRIVATE_ITEM_STATES}
    for candidate in (state, state.split(" ", 1)[0]):
        if (word := words.get(candidate.lower())) is not None:
            return word
    return ""


def clean_text(value: object, limit: int) -> str:
    """Display text as receivers clean it (README §2), at most ``limit`` long.

    Lone surrogates, U+FFFD and format characters go; controls become
    spaces; whitespace collapses to single spaces. Lengths count Unicode
    code points (JSON Schema ``maxLength``).
    """
    text = "".join(
        " " if ch.isspace() or ord(ch) < 0x20 or 0x7F <= ord(ch) < 0xA0 else ch
        for ch in str(value)
        if not _dropped(ord(ch))
    )
    return " ".join(text.split())[:limit].strip()


def iso_time(value: datetime) -> str:
    """UTC, whole seconds: ``2026-12-14T18:49:00Z``."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------- model


@dataclass(frozen=True, slots=True)
class Battery:
    """A battery item's level, for the two battery checks only.

    ``pct`` None: level only (a binary "battery low" sensor has no %).
    """

    pct: float | int | None
    level: str
    safety: bool


@dataclass(frozen=True, slots=True)
class Item:
    """One row of a check: a sensor, a device, a backup …"""

    ok: bool
    name: str = ""
    id: str = ""
    area: str = ""
    kind: str = ""
    state: str = ""
    since: datetime | None = None
    icon: str = ""
    device_class: str = ""
    integration: str = ""
    battery: Battery | None = None

    def as_dict(
        self, *, battery_check: bool, private: bool = False
    ) -> dict[str, Any] | None:
        """The item as sent; None when it has neither a name nor an id.

        Private mode: no id, name, area, integration or battery % (the
        item's verdict, kind and state only; WatchFor numbers it).
        """
        result: dict[str, Any] = {}
        if not private:
            if ident := clean_text(self.id, ITEM_TEXT_MAX):
                result["id"] = ident
            if name := clean_text(self.name, ITEM_TEXT_MAX):
                result["name"] = name
            if not result:
                return None
            if area := clean_text(self.area, ITEM_TEXT_MAX):
                result["area"] = area
        if WORD_RE.fullmatch(self.kind) and (
            not private or self.kind in PRIVATE_ITEM_KINDS
        ):
            result["kind"] = self.kind
        result["ok"] = self.ok
        state = clean_text(self.state, STATE_MAX)
        if private:
            state = private_state(state)
        if state:
            result["state"] = state
        if self.since is not None and not private:
            result["since"] = iso_time(self.since)
        if not private and len(self.icon) <= ICON_MAX and ICON_RE.fullmatch(self.icon):
            result["icon"] = self.icon
        if WORD_RE.fullmatch(self.device_class) and (
            not private or self.device_class in PRIVATE_DEVICE_CLASSES
        ):
            result["device_class"] = self.device_class
        if not private and (integration := clean_text(self.integration, ITEM_TEXT_MAX)):
            result["integration"] = integration
        if battery_check and self.battery is not None:
            battery: dict[str, Any] = {}
            if self.battery.pct is not None and not private:
                battery["pct"] = self.battery.pct
            battery["level"] = self.battery.level
            battery["safety"] = self.battery.safety
            result["battery"] = battery
        return result


@dataclass(frozen=True, slots=True)
class LastProblem:
    """A problem that started and cleared: WatchFor opens and closes it once."""

    at: datetime
    cleared_at: datetime
    summary: str = ""
    # ``sensors_gone`` for an episode of gone sensors (replayed as gone).
    cause: str = ""


@dataclass(frozen=True, slots=True)
class Check:
    """The verdict of one watch."""

    key: str
    group: str
    name: str
    status: str
    origin: str = ""
    since: datetime | None = None
    summary: str = ""
    cause: str = ""
    severity: str = ""
    fix_url: str = ""
    # (problem, ok)
    counts: tuple[int, int] | None = None
    last_problem: LastProblem | None = None
    items: tuple[Item, ...] = ()
    # The watch itself left items out (more than it lists).
    truncated: bool = False
    # Why an unknown check is unknown (v3.2, README §2.7): one of
    # PENDING_REASONS; ``pending_until`` only with "starting".
    pending: str = ""
    pending_until: datetime | None = None

    @property
    def valid(self) -> bool:
        """Key, group and status as the contract allows them."""
        return (
            CHECK_KEY_RE.fullmatch(self.key) is not None
            and self.group in GROUP_ORDER
            and self.status in STATUSES
        )


@dataclass(frozen=True, slots=True)
class Source:
    """Who sends: this home, this integration, this Home Assistant."""

    name: str
    version: str
    instance: str
    platform_version: str = ""
    time_zone: str = ""
    language: str = ""
    # Private mode: verdicts and counts only (the report says so).
    private: bool = False

    def as_dict(self) -> dict[str, Any]:
        """``source`` as sent (an invalid optional field is left out)."""
        result: dict[str, Any] = {
            "kind": "home-assistant",
            "name": clean_text(self.name, NAME_MAX),
            "version": clean_text(self.version, VERSION_MAX),
        }
        if platform := clean_text(self.platform_version, VERSION_MAX):
            result["platform_version"] = platform
        result["instance"] = self.instance
        if len(self.time_zone) <= 64 and TIME_ZONE_RE.fullmatch(self.time_zone):
            result["time_zone"] = self.time_zone
        if len(self.language) <= 16 and LANGUAGE_RE.fullmatch(self.language):
            result["language"] = self.language
        if self.private:
            result["private"] = True
        return result


# --------------------------------------------------------------------- host

# v3.2 (README §2.5): the machine Home Assistant runs on.
HOST_SOURCES: Final = ("supervisor", "psutil")
HOST_UNAVAILABLE: Final = ("no_source", "permission", "error")
# A sample older than this (or taken after ``sent_at``) is never sent.
HOST_SENDER_MAX_AGE_SECONDS: Final = 600
HOST_MAX_BYTES: Final = 9_007_199_254_740_991
HOST_FOR_MAX_SECONDS: Final = 86_400


def host_pct(value: float) -> float | int:
    """A percentage as sent: 0–100, one decimal, whole numbers without ``.0``."""
    rounded = round(min(max(float(value), 0.0), 100.0), 1)
    return int(rounded) if rounded.is_integer() else rounded


def _host_bytes(value: float, low: int = 0) -> int:
    return min(max(int(value), low), HOST_MAX_BYTES)


@dataclass(frozen=True, slots=True)
class HostLimits:
    """The limits Home Assistant judges the readings against (``host.limits``).

    CPU and memory are a problem at or above their % held ``*_for_s``
    seconds; the disk at or above its % or with less than
    ``disk_free_min_bytes`` free (0: off); the database above
    ``db_max_bytes`` (None: off).
    """

    cpu_pct: float = 90
    cpu_for_s: int = 900
    mem_pct: float = 90
    mem_for_s: int = 900
    disk_pct: float = 90
    disk_free_min_bytes: int = 2 * 1024**3
    db_max_bytes: int | None = None

    def as_dict(self) -> dict[str, Any]:
        """``host.limits`` as sent (minimal number forms)."""
        result: dict[str, Any] = {
            "cpu_pct": host_pct(self.cpu_pct),
            "cpu_for_s": min(max(int(self.cpu_for_s), 0), HOST_FOR_MAX_SECONDS),
            "mem_pct": host_pct(self.mem_pct),
            "mem_for_s": min(max(int(self.mem_for_s), 0), HOST_FOR_MAX_SECONDS),
            "disk_pct": host_pct(self.disk_pct),
            "disk_free_min_bytes": _host_bytes(self.disk_free_min_bytes),
        }
        if self.db_max_bytes is not None and self.db_max_bytes >= 1:
            result["db_max_bytes"] = _host_bytes(self.db_max_bytes, 1)
        return result


@dataclass(frozen=True, slots=True)
class HostReading:
    """One reading of CPU, memory, disk and database size (``host``)."""

    cpu_pct: float
    mem_pct: float
    disk_pct: float
    disk_free_bytes: int
    disk_total_bytes: int
    mem_used_bytes: int
    mem_total_bytes: int
    source: str
    sampled_at: datetime
    db_bytes: int | None = None
    limits: HostLimits | None = None

    def as_dict(self) -> dict[str, Any] | None:
        """``host`` as sent; None when it can't be (receivers drop it whole).

        Also None with a value that isn't a finite number (NaN is not JSON).
        """
        numbers = (
            self.cpu_pct,
            self.mem_pct,
            self.disk_pct,
            self.disk_free_bytes,
            self.disk_total_bytes,
            self.mem_used_bytes,
            self.mem_total_bytes,
            0 if self.db_bytes is None else self.db_bytes,
        )
        if not all(math.isfinite(v) for v in numbers):
            return None
        free = _host_bytes(self.disk_free_bytes)
        total = _host_bytes(self.disk_total_bytes, 1)
        used = _host_bytes(self.mem_used_bytes)
        memory = _host_bytes(self.mem_total_bytes, 1)
        if self.source not in HOST_SOURCES or free > total or used > memory:
            return None
        result: dict[str, Any] = {
            "cpu_pct": host_pct(self.cpu_pct),
            "mem_pct": host_pct(self.mem_pct),
            "disk_pct": host_pct(self.disk_pct),
            "disk_free_bytes": free,
            "disk_total_bytes": total,
            "mem_used_bytes": used,
            "mem_total_bytes": memory,
        }
        if self.db_bytes is not None:
            result["db_bytes"] = _host_bytes(self.db_bytes)
        result["source"] = self.source
        result["sampled_at"] = iso_time(self.sampled_at)
        if self.limits is not None:
            result["limits"] = self.limits.as_dict()
        return result


# ------------------------------------------------------------------ building


def order_checks(checks: Sequence[Check]) -> list[Check]:
    """Problems first, then by group; otherwise as given (first key wins)."""
    seen: set[str] = set()
    unique: list[Check] = []
    for check in checks:
        if not check.valid or check.key in seen:
            continue
        seen.add(check.key)
        unique.append(check)
    return sorted(
        unique,
        key=lambda c: (c.status != STATUS_PROBLEM, GROUP_ORDER.index(c.group)),
    )


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _size(data: Any) -> int:
    return len(_dumps(data).encode())


def _check_dict(check: Check, *, private: bool = False) -> dict[str, Any]:
    """A check as sent before trimming (invalid optional fields left out).

    Private mode (README §10): no summaries; a watch's name only as
    "Watch <n>"; items without what identifies them.
    """
    data: dict[str, Any] = {"key": check.key}
    if check.origin in (ORIGIN_PRESET, ORIGIN_WATCH):
        data["origin"] = check.origin
    data["group"] = check.group
    name = clean_text(check.name, NAME_MAX)
    if (
        private
        and check.origin != ORIGIN_PRESET
        and not PRIVATE_WATCH_NAME_RE.fullmatch(name)
    ):
        name = ""
    if name:
        data["name"] = name
    data["status"] = check.status
    if check.status == STATUS_UNKNOWN and check.pending in PENDING_REASONS:
        data["pending"] = check.pending
        if check.pending == PENDING_STARTING and check.pending_until is not None:
            data["pending_until"] = iso_time(check.pending_until)
    if check.since is not None:
        data["since"] = iso_time(check.since)
    if not private and (summary := clean_text(check.summary, CHECK_SUMMARY_MAX)):
        data["summary"] = summary
    battery_check = check.group in BATTERY_GROUPS
    # Never on a battery check: a dead battery shows under devices offline.
    if (
        check.cause == CAUSE_SENSORS_GONE
        and check.status == STATUS_PROBLEM
        and not battery_check
    ):
        data["cause"] = check.cause
    if check.severity in SEVERITY_HINTS:
        data["severity"] = check.severity
    if len(check.fix_url) <= FIX_URL_MAX and FIX_URL_RE.fullmatch(check.fix_url):
        # Private: no query (it can name an entity).
        data["fix_url"] = check.fix_url.partition("?")[0] if private else check.fix_url
    if check.counts is not None:
        problem, ok = check.counts
        data["counts"] = {"problem": max(int(problem), 0), "ok": max(int(ok), 0)}
    last = check.last_problem
    if last is not None and last.at <= last.cleared_at:
        episode: dict[str, Any] = {
            "at": iso_time(last.at),
            "cleared_at": iso_time(last.cleared_at),
        }
        if not private and (text := clean_text(last.summary, LAST_PROBLEM_SUMMARY_MAX)):
            episode["summary"] = text
        if last.cause == CAUSE_SENSORS_GONE and not battery_check:
            episode["cause"] = last.cause
        data["last_problem"] = episode
    items = [
        encoded
        for item in check.items
        if (encoded := item.as_dict(battery_check=battery_check, private=private))
        is not None
    ]
    if items:
        data["items"] = items
    if check.truncated:
        data["truncated"] = True
    return data


def summary_text(value: str) -> str:
    """The top-level summary: one line of at most 200 UTF-16 code units."""
    text = clean_text(value, SUMMARY_MAX)
    while len(text.encode("utf-16-le")) > SUMMARY_MAX * 2:
        text = text[:-1].rstrip()
    return text


def _order(check: Mapping[str, Any]) -> tuple[int, int]:
    return (
        0 if check.get("status") == STATUS_PROBLEM else 1,
        GROUP_ORDER.index(check["group"]),
    )


def trim_home_report(report: dict[str, Any], limit: int = MAX_BYTES) -> dict[str, Any]:
    """Fit a report into ``limit`` bytes (``trimHomeReportV3``, README §3.1).

    Checks problems first, then by group (stable); at most 64 checks and 50
    items each (not-OK items first). Then, only while too large and measured
    after every removal: the last OK item of the check with the most (ties:
    the later check), then not-OK items the same way, then names (last check
    first), then the ``host`` block (or ``host_unavailable``), then
    summary/since/fix_url, then counts/origin/severity/pending_until/the
    episode's summary/an empty items list, then the episode, and only for a
    pathological report the last checks. A verdict is never trimmed. Keys
    the trimmer adds go at the end of their object.
    """
    r = copy.deepcopy(report)
    checks: list[dict[str, Any]] = sorted(r["checks"], key=_order)
    if len(checks) > MAX_CHECKS:
        checks = checks[:MAX_CHECKS]
        r["checks_truncated"] = True
    r["checks"] = checks
    for check in checks:
        if not isinstance(check.get("items"), list):
            continue
        items = [i for i in check["items"] if not i["ok"]] + [
            i for i in check["items"] if i["ok"]
        ]
        check["items"] = items[:MAX_ITEMS]
        if len(items) > MAX_ITEMS:
            check["truncated"] = True

    total = _size(r)

    def edit(check: dict[str, Any], change: Callable[[], None]) -> None:
        nonlocal total
        before = _size(check)
        change()
        total += _size(check) - before

    for ok in (True, False):
        while total > limit:
            best = -1
            most = 0
            for index, check in enumerate(checks):
                count = sum(1 for i in check.get("items") or [] if i["ok"] is ok)
                if count and count >= most:
                    best, most = index, count
            if best < 0:
                break
            target = checks[best]

            def drop_item(check: dict[str, Any] = target, want: bool = ok) -> None:
                items = check["items"]
                last = max(j for j, i in enumerate(items) if i["ok"] is want)
                del items[last]
                check["truncated"] = True

            edit(target, drop_item)

    def drop_name(check: dict[str, Any]) -> None:
        check.pop("name", None)

    def drop_texts(check: dict[str, Any]) -> None:
        for key in ("summary", "since", "fix_url"):
            check.pop(key, None)

    def drop_extras(check: dict[str, Any]) -> None:
        for key in ("counts", "origin", "severity", "pending_until"):
            check.pop(key, None)
        if isinstance(last := check.get("last_problem"), dict):
            last.pop("summary", None)
        if check.get("items") == []:
            del check["items"]

    def drop_episode(check: dict[str, Any]) -> None:
        check.pop("last_problem", None)

    steps: tuple[Callable[[dict[str, Any]], None], ...] = (
        drop_name,
        drop_texts,
        drop_extras,
        drop_episode,
    )
    for step in steps:
        for check in reversed(checks):
            if total <= limit:
                break
            edit(check, partial(step, check))
        if (
            step is drop_name
            and total > limit
            and ("host" in r or "host_unavailable" in r)
        ):
            # v3.2: a reading never outranks a verdict (the host_resources
            # check keeps its own).
            r.pop("host", None)
            r.pop("host_unavailable", None)
            total = _size(r)
    while total > limit and checks:
        checks.pop()
        r["checks_truncated"] = True
        total = _size(r)
    return r


def build_home_report(
    *,
    summary: str,
    mode: str,
    sent_at_ms: int,
    seq: int,
    boot: str,
    source: Source,
    checks: Sequence[Check],
    priority: bool = False,
    interval: int = REFRESH_SECONDS,
    limit: int = MAX_BYTES,
    host: HostReading | None = None,
    host_unavailable: str = "",
) -> str:
    """The JSON body of a home report, within ``limit`` bytes of UTF-8.

    ``boot`` (an id new at every start or load, never reused) and ``seq``
    (counting up within one boot) let WatchFor put reports in order,
    whatever the clock says. ``host`` (the machine's readings) or else
    ``host_unavailable`` (why there are none) go only while WatchFor lists
    the ``host_resources`` feature; the caller decides.
    """
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    for check in checks:
        if check.valid and check.key not in seen:
            seen.add(check.key)
            rows.append(_check_dict(check, private=source.private))
    report: dict[str, Any] = {
        "summary": summary_text(summary) or summary_text(source.name) or "Home",
        "schema": REPORT_SCHEMA_V3,
        "mode": mode,
        "sent_at": int(sent_at_ms),
        "seq": int(seq),
        "boot": boot,
    }
    if priority and mode == MODE_CHANGE:
        report["priority"] = "safety"
    report["source"] = source.as_dict()
    report["interval"] = int(interval)
    readings = host.as_dict() if host is not None else None
    if readings is not None:
        report["host"] = readings
    elif host_unavailable in HOST_UNAVAILABLE:
        report["host_unavailable"] = host_unavailable
    report["checks"] = rows
    return _dumps(trim_home_report(report, limit))
