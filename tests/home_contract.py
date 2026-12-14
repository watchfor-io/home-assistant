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
_SNIFF = re.compile(r'"schema"\s*:\s*"watchfor\.report/v3"')
_BATTERY_GROUPS = ("batteries_low", "batteries_critical")


def _seconds(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


# Pending contract revision (#549 round 2): ``seq`` and ``boot`` become
# required; until the new schema.json lands they are checked here instead.
PENDING_FIELDS = ("seq", "boot")


def sender_issues(body: str, *, pending: bool = False) -> list[str]:
    """Why ``body`` is not a conforming sender body (empty: it is).

    ``pending``: the body carries the fields of the coming revision.
    """
    issues: list[str] = []
    if body.startswith("﻿"):
        issues.append("bom")
    if len(body.encode()) > MAX_BYTES:
        issues.append("bytes")
    if not re.match(r'^\{\s*"summary"\s*:', body):
        issues.append("summary_not_first")
    if not _SNIFF.search(body):
        issues.append("schema_not_literal")
    try:
        doc = json.loads(body.removeprefix("﻿"))
    except ValueError:
        issues.append("not_json")
        return issues
    if pending:
        if not isinstance(doc.get("seq"), int) or not isinstance(doc.get("boot"), str):
            issues.append("pending_fields")
        for name in PENDING_FIELDS:
            doc.pop(name, None)
    if list(SCHEMA.iter_errors(doc)) or any(
        not _KEY.fullmatch(c.get("key", ""))
        for c in doc.get("checks", [])
        if isinstance(c, dict)
    ):
        issues.append("schema")
        return issues
    if doc.get("priority") and doc["mode"] != "change":
        issues.append("priority_on_refresh")
    keys: set[str] = set()
    for check in doc["checks"]:
        if check["key"] in keys:
            issues.append("duplicate_key")
        keys.add(check["key"])
        if check.get("cause") and check["status"] != "problem":
            issues.append("cause_without_problem")
        last = check.get("last_problem")
        if last and _seconds(last["at"]) > _seconds(last["cleared_at"]):
            issues.append("last_problem_order")
        battery_check = check["group"] in _BATTERY_GROUPS
        seen_ok = False
        for item in check.get("items", []):
            if not item.get("name", "").strip() and not item.get("id", "").strip():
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
