"""The ``watchfor.report/v3`` sender rules in Python (fixtures README §3).

The JSON Schema (schema.json) plus what it can't say, as
``homeReportV3SenderIssues`` in www's ``lib/homes/contract/report-v3.ts``
does. Python's ``re`` ``$`` also matches before a final newline, so keys
are checked again with ``fullmatch``.
"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any

from jsonschema import Draft202012Validator

CONTRACT = Path(__file__).parent / "fixtures" / "contract" / "home-report-v3"
SCHEMA = Draft202012Validator(json.loads((CONTRACT / "schema.json").read_text()))
MAX_BYTES = 9_800
_KEY = re.compile(r"[a-z0-9][a-z0-9_]{0,47}", re.ASCII)
_SNIFF = re.compile(r'"schema"[ \t\n\r]*:[ \t\n\r]*"watchfor\.report/v3"')
_FIRST = re.compile(r'^\{[ \t\n\r]*"summary"[ \t\n\r]*:')
_CHECKS_KEY = re.compile(r'"checks"[ \t\n\r]*:')
_MODE_KEY = re.compile(r'"mode"[ \t\n\r]*:')
_PRIORITY_KEY = re.compile(r'"priority"[ \t\n\r]*:')
_PCT_NOT_MINIMAL = re.compile(
    r'"pct"[ \t\n\r]*:[ \t\n\r]*-?[0-9]+(?:\.[0-9]*)?[eE]'
    r'|"pct"[ \t\n\r]*:[ \t\n\r]*-?[0-9]+\.0+(?![0-9])'
)
# v3.2: the host's numbers in their minimal form (HOME_HOST_NUMBER_NOT_MINIMAL_RE).
_WS = "[ \t\n\r]*"
_HOST_NOT_MINIMAL = re.compile(
    rf'"(?:cpu|mem|disk)_pct"{_WS}:{_WS}-?[0-9]+(?:\.[0-9]*)?[eE]'
    rf'|"(?:cpu|mem|disk)_pct"{_WS}:{_WS}-?[0-9]+\.(?:0+(?![0-9])|[0-9]{{2,}})'
    rf'|"(?:disk_free|disk_total|mem_used|mem_total|db|disk_free_min|db_max)_bytes"'
    rf"{_WS}:{_WS}-?[0-9]+[.eE]"
    rf'|"(?:cpu|mem)_for_s"{_WS}:{_WS}-?[0-9]+[.eE]'
)
_HOST_SENDER_MAX_AGE = 600


def _head(body: str) -> str:
    """The body before its first top-level-looking ``"checks"`` key."""
    match = _CHECKS_KEY.search(body)
    return body[: match.start()] if match else body


_FORMAT = [
    (int(low, 16), int(high, 16))
    for low, high in json.loads((CONTRACT / "defaults.json").read_text())["report"][
        "format_char_ranges_unicode_17"
    ]
]


def _cleaned(value: str) -> str:
    """Empty once cleaned (README §2) or not."""
    kept = "".join(
        ch
        for ch in value
        if not (0xD800 <= ord(ch) <= 0xDFFF or ord(ch) == 0xFFFD)
        and not any(low <= ord(ch) <= high for low, high in _FORMAT)
    )
    return "".join(ch for ch in kept if not ch.isspace() and ord(ch) >= 0x20)


_BATTERY_GROUPS = ("batteries_low", "batteries_critical")
_PRIVATE = json.loads((CONTRACT / "defaults.json").read_text())["private_mode"]
_PRESET_KEYS = frozenset(_PRIVATE["preset_keys"])
_WATCH_KEY = re.compile(_PRIVATE["watch_key_pattern"].strip("^$"), re.ASCII)
_WATCH_NAME = re.compile(_PRIVATE["watch_name_pattern"].strip("^$"), re.ASCII)
_STATES = frozenset(_PRIVATE["item_states"])
_KINDS = frozenset(_PRIVATE["item_kinds"])
_CLASSES = frozenset(_PRIVATE["device_classes"])
_PRIVATE_HEAD = re.compile(_PRIVATE["head_pattern"])


def _seconds(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def sender_issues(body: str) -> list[str]:
    """Why ``body`` is not a conforming sender body (empty: it is)."""
    issues: list[str] = []
    if body.startswith("﻿"):
        issues.append("bom")
    if len(body.encode()) > MAX_BYTES:
        issues.append("bytes")
    if not _FIRST.match(body):
        issues.append("summary_not_first")
    if not _SNIFF.search(body):
        issues.append("schema_not_literal")
    head = _head(body)
    if head == body or not _MODE_KEY.search(head):
        issues.append("header_after_checks")
    if _PCT_NOT_MINIMAL.search(body):
        issues.append("battery_pct_form")
    if _HOST_NOT_MINIMAL.search(body):
        issues.append("host_number_form")
    try:
        doc = json.loads(body.removeprefix("﻿"))
    except ValueError:
        issues.append("not_json")
        return issues
    if list(SCHEMA.iter_errors(doc)) or any(
        not _KEY.fullmatch(c.get("key", ""))
        for c in doc.get("checks", [])
        if isinstance(c, dict)
    ):
        issues.append("schema")
        return issues
    if len(doc["summary"].encode("utf-16-le")) > 400:
        issues.append("summary_too_long")
    if doc.get("priority") and doc["mode"] != "change":
        issues.append("priority_on_refresh")
    if doc.get("priority") and not _PRIORITY_KEY.search(head):
        issues.append("header_after_checks")
    if host := doc.get("host"):
        if (
            host["disk_free_bytes"] > host["disk_total_bytes"]
            or host["mem_used_bytes"] > host["mem_total_bytes"]
        ):
            issues.append("host_inconsistent")
        sampled = int(_seconds(host["sampled_at"]))
        sent = doc["sent_at"] // 1000
        if sampled > sent or sampled < sent - _HOST_SENDER_MAX_AGE:
            issues.append("host_stale")
    if doc.get("host") and doc.get("host_unavailable"):
        issues.append("host_with_unavailable")
    private = doc["source"].get("private") is True
    if private and not _PRIVATE_HEAD.search(head):
        issues.append("header_after_checks")
    keys: set[str] = set()
    for check in doc["checks"]:
        if check["key"] in keys:
            issues.append("duplicate_key")
        keys.add(check["key"])
        if private:
            if "summary" in check or "summary" in (check.get("last_problem") or {}):
                issues.append("private_summary")
            preset = check.get("origin") == "preset"
            if check["key"] not in _PRESET_KEYS and not _WATCH_KEY.fullmatch(
                check["key"]
            ):
                issues.append("private_key")
            if (
                not preset
                and "name" in check
                and not _WATCH_NAME.fullmatch(check["name"])
            ):
                issues.append("private_name")
            if "?" in check.get("fix_url", ""):
                issues.append("private_fix_url")
        if check.get("cause") and check["status"] != "problem":
            issues.append("cause_without_problem")
        if check.get("pending") and check["status"] != "unknown":
            issues.append("pending_without_unknown")
        if "pending_until" in check and check.get("pending") != "starting":
            issues.append("pending_until_without_starting")
        if check["group"] in _BATTERY_GROUPS and (
            check.get("cause") or (check.get("last_problem") or {}).get("cause")
        ):
            issues.append("cause_on_battery_check")
        last = check.get("last_problem")
        if last and _seconds(last["at"]) > _seconds(last["cleared_at"]):
            issues.append("last_problem_order")
        battery_check = check["group"] in _BATTERY_GROUPS
        seen_ok = False
        for item in check.get("items", []):
            if private:
                if any(
                    f in item
                    for f in ("id", "name", "area", "integration", "since", "icon")
                ):
                    issues.append("private_item_fields")
                if "state" in item and item["state"] not in _STATES:
                    issues.append("private_item_state")
                if ("kind" in item and item["kind"] not in _KINDS) or (
                    "device_class" in item and item["device_class"] not in _CLASSES
                ):
                    issues.append("private_item_kind")
                if "pct" in (item.get("battery") or {}):
                    issues.append("private_battery_pct")
            elif not _cleaned(item.get("name", "")) and not _cleaned(
                item.get("id", "")
            ):
                issues.append("item_unnamed")
            if item["ok"]:
                seen_ok = True
            elif seen_ok:
                issues.append("item_order")
            if not battery_check:
                if "battery" in item:
                    issues.append("battery_outside_battery_check")
                continue
            if "battery" not in item:
                issues.append("battery_missing")
                continue
            if item["ok"] != (item["battery"]["level"] == "ok"):
                issues.append("battery_ok_mismatch")
            want = (
                ("critical",)
                if check["group"] == "batteries_critical"
                else ("low", "ok")
            )
            if item["battery"]["level"] not in want:
                issues.append("battery_wrong_check")
    return list(dict.fromkeys(issues))


def body_of(name: str) -> str:
    """A fixture body as a receiver gets it."""
    return (CONTRACT / "bodies" / name).read_bytes().decode()


def expected_of(name: str) -> dict[str, Any]:
    """A fixture's expected outputs."""
    stem = name.rsplit(".", 1)[0]
    return json.loads((CONTRACT / "expected" / f"{stem}.json").read_text())


def bodies() -> list[str]:
    """Every fixture body's file name."""
    return sorted(p.name for p in (CONTRACT / "bodies").iterdir())
