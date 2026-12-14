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

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
import json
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
ICON_RE: Final = re.compile(r"mdi:[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
FIX_URL_RE: Final = re.compile(
    r"https://my\.home-assistant\.io/[A-Za-z0-9._~%/?=&+-]{0,268}", re.ASCII
)
INSTANCE_RE: Final = re.compile(r"[0-9a-f]{64}", re.ASCII)
TIME_ZONE_RE: Final = re.compile(
    r"[A-Za-z][A-Za-z0-9_+-]{0,63}(?:/[A-Za-z0-9_+-]{1,63}){0,3}", re.ASCII
)
LANGUAGE_RE: Final = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}", re.ASCII)

# `,"items":[` + `]`: what the first kept item of a check adds besides itself.
_ITEMS_FRAME: Final = len(',"items":[]')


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


def battery_pct(value: float) -> float | int:
    """The percentage as sent: 0–100, whole numbers without ``.0``."""
    clamped = min(max(float(value), 0.0), 100.0)
    rounded = round(clamped, 1)
    return int(rounded) if rounded.is_integer() else rounded


# ---------------------------------------------------------------------- text


def clean_text(value: object, limit: int) -> str:
    """Display text: no controls or lone surrogates, one-line, ≤ limit characters.

    Lengths count Unicode code points (JSON Schema ``maxLength``).
    """
    text = "".join(
        ch
        for ch in str(value)
        if not 0xD800 <= ord(ch) <= 0xDFFF and (ch.isprintable() or ch.isspace())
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
    """A battery item's level, for the two battery checks only."""

    pct: float | int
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

    def as_dict(self, *, battery_check: bool) -> dict[str, Any] | None:
        """The item as sent; None when it has neither a name nor an id."""
        result: dict[str, Any] = {}
        if ident := clean_text(self.id, ITEM_TEXT_MAX):
            result["id"] = ident
        if name := clean_text(self.name, ITEM_TEXT_MAX):
            result["name"] = name
        if not result:
            return None
        if area := clean_text(self.area, ITEM_TEXT_MAX):
            result["area"] = area
        if WORD_RE.fullmatch(self.kind):
            result["kind"] = self.kind
        result["ok"] = self.ok
        if state := clean_text(self.state, STATE_MAX):
            result["state"] = state
        if self.since is not None:
            result["since"] = iso_time(self.since)
        if len(self.icon) <= ICON_MAX and ICON_RE.fullmatch(self.icon):
            result["icon"] = self.icon
        if WORD_RE.fullmatch(self.device_class):
            result["device_class"] = self.device_class
        if integration := clean_text(self.integration, ITEM_TEXT_MAX):
            result["integration"] = integration
        if battery_check and self.battery is not None:
            result["battery"] = {
                "pct": self.battery.pct,
                "level": self.battery.level,
                "safety": self.battery.safety,
            }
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


@dataclass(slots=True)
class _Prepared:
    """A check ready to send: its fields, and its items (problems first)."""

    check: Check
    fields: dict[str, Any]
    items: list[dict[str, Any]]
    item_bytes: list[int]
    # Items the check had but can't send (over 50, or left out by the watch).
    cut: bool
    kept: list[int] = field(default_factory=list)


def _check_fields(check: Check, *, names: bool, texts: bool) -> dict[str, Any]:
    """A check's own fields. Trimming drops ``names``, then ``texts``."""
    fields: dict[str, Any] = {"key": check.key}
    if check.origin in (ORIGIN_PRESET, ORIGIN_WATCH):
        fields["origin"] = check.origin
    fields["group"] = check.group
    if names and (name := clean_text(check.name, NAME_MAX)):
        fields["name"] = name
    fields["status"] = check.status
    if texts and check.since is not None:
        fields["since"] = iso_time(check.since)
    if texts and (summary := clean_text(check.summary, CHECK_SUMMARY_MAX)):
        fields["summary"] = summary
    # Never on a battery check (a battery is low, not gone).
    if (
        check.cause == CAUSE_SENSORS_GONE
        and check.status == STATUS_PROBLEM
        and check.group not in BATTERY_GROUPS
    ):
        fields["cause"] = check.cause
    if check.severity in SEVERITY_HINTS:
        fields["severity"] = check.severity
    if (
        texts
        and len(check.fix_url) <= FIX_URL_MAX
        and FIX_URL_RE.fullmatch(check.fix_url)
    ):
        fields["fix_url"] = check.fix_url
    if check.counts is not None:
        problem, ok = check.counts
        fields["counts"] = {"problem": max(int(problem), 0), "ok": max(int(ok), 0)}
    last = check.last_problem
    if last is not None and last.at <= last.cleared_at:
        episode: dict[str, Any] = {
            "at": iso_time(last.at),
            "cleared_at": iso_time(last.cleared_at),
        }
        if texts and (text := clean_text(last.summary, LAST_PROBLEM_SUMMARY_MAX)):
            episode["summary"] = text
        if last.cause == CAUSE_SENSORS_GONE and check.group not in BATTERY_GROUPS:
            episode["cause"] = last.cause
        fields["last_problem"] = episode
    return fields


def _prepare(check: Check, *, names: bool = True, texts: bool = True) -> _Prepared:
    battery_check = check.group in BATTERY_GROUPS
    encoded = [
        data
        for item in check.items
        if (data := item.as_dict(battery_check=battery_check)) is not None
    ]
    ordered = [d for d in encoded if not d["ok"]] + [d for d in encoded if d["ok"]]
    return _Prepared(
        check=check,
        fields=_check_fields(check, names=names, texts=texts),
        items=ordered[:MAX_ITEMS],
        item_bytes=[_size(d) for d in ordered[:MAX_ITEMS]],
        cut=check.truncated or len(ordered) > MAX_ITEMS,
    )


def _check_dict(prepared: _Prepared, *, trimmed: bool) -> dict[str, Any]:
    """A check as sent. ``trimmed``: the report lost items, every check says so."""
    data = dict(prepared.fields)
    kept = (
        [prepared.items[i] for i in sorted(prepared.kept)]
        if trimmed
        else prepared.items
    )
    truncated = prepared.cut or len(kept) < len(prepared.items)
    if trimmed or truncated:
        data["truncated"] = truncated
    if kept:
        data["items"] = kept
    return data


def _fill_items(prepared: list[_Prepared], used: int, limit: int) -> None:
    """Add items round-robin across checks, problems before OK ones.

    Position by position (the first item of every check, then the second …),
    first every problem item, then every OK item; stops at the first item
    that doesn't fit, so a report is the same whatever came after it.
    """
    for want_ok in (False, True):
        for position in range(MAX_ITEMS):
            for check in prepared:
                if position >= len(check.items):
                    continue
                if check.items[position]["ok"] is not want_ok:
                    continue
                cost = check.item_bytes[position] + (
                    _ITEMS_FRAME if not check.kept else 1
                )
                if not check.cut and len(check.kept) + 1 == len(check.items):
                    # The last one: "truncated": true becomes false.
                    cost += 1
                if used + cost > limit:
                    return
                check.kept.append(position)
                used += cost


def summary_text(value: str) -> str:
    """The top-level summary: one line of at most 200 UTF-16 code units."""
    text = clean_text(value, SUMMARY_MAX)
    while len(text.encode("utf-16-le")) > SUMMARY_MAX * 2:
        text = text[:-1].rstrip()
    return text


def build_home_report(
    *,
    summary: str,
    mode: str,
    sent_at_ms: int,
    source: Source,
    checks: Sequence[Check],
    priority: bool = False,
    interval: int = REFRESH_SECONDS,
    boot: str | None = None,
    seq: int | None = None,
    limit: int = MAX_BYTES,
) -> str:
    """The JSON body of a home report, within ``limit`` bytes of UTF-8.

    ``boot`` (an id new at every start) and ``seq`` (counting up within one
    boot) let WatchFor put reports in order whatever the clock says.
    """
    ordered = order_checks(checks)
    checks_truncated = len(ordered) > MAX_CHECKS
    ordered = ordered[:MAX_CHECKS]
    head: dict[str, Any] = {
        "summary": summary_text(summary) or summary_text(source.name) or "Home",
        "schema": REPORT_SCHEMA_V3,
        "mode": mode,
        "sent_at": int(sent_at_ms),
    }
    if boot is not None and seq is not None:
        head["boot"] = boot
        head["seq"] = int(seq)
    if priority and mode == MODE_CHANGE:
        head["priority"] = "safety"
    head["source"] = source.as_dict()
    head["interval"] = int(interval)

    def body(rows: list[dict[str, Any]], cut: bool) -> dict[str, Any]:
        return {
            **head,
            "checks": rows,
            **({"checks_truncated": True} if cut else {}),
        }

    prepared = [_prepare(c) for c in ordered]
    full = body([_check_dict(p, trimmed=False) for p in prepared], checks_truncated)
    if _size(full) <= limit:
        return _dumps(full)

    # Items go first (below). Only when the bare verdicts don't fit either:
    # check names, then summaries, since and fix links.
    bare = body([_check_dict(p, trimmed=True) for p in prepared], checks_truncated)
    for names, texts in ((False, True), (False, False)):
        if _size(bare) <= limit:
            break
        prepared = [_prepare(c, names=names, texts=texts) for c in ordered]
        bare = body([_check_dict(p, trimmed=True) for p in prepared], checks_truncated)
    # Last resort (never with real homes): fewer checks, the least urgent last.
    while _size(bare) > limit:
        prepared.pop()
        checks_truncated = True
        bare = body([_check_dict(p, trimmed=True) for p in prepared], True)
    _fill_items(prepared, _size(bare), limit)
    report = body([_check_dict(p, trimmed=True) for p in prepared], checks_truncated)
    # Never over the budget, whatever the accounting said.
    while _size(report) > limit:
        for check in reversed(prepared):
            if check.kept:
                check.kept.pop()
                break
        report = body(
            [_check_dict(p, trimmed=True) for p in prepared], checks_truncated
        )
    return _dumps(report)
