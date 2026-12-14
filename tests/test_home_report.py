"""watchfor.report/v3 (0.6.0): the builder against the cross-repo contract.

Every conforming golden body, rebuilt from its checks by ``build_home_report``,
comes out the same (problems first, as the sender orders them); the 70 × 60
trimming golden comes out byte for byte; every built body passes the sender
rules (tests/home_contract.py, the twin of www's ``homeReportV3SenderIssues``).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
from typing import Any

import pytest

from custom_components.watchfor import home_report
from custom_components.watchfor.home_report import (
    GROUP_ORDER,
    MAX_BYTES,
    Battery,
    BatteryThresholds,
    Check,
    Item,
    LastProblem,
    Source,
    battery_level,
    battery_pct,
    build_home_report,
    clean_text,
    iso_time,
    summary_text,
)

from .home_contract import CONTRACT, bodies, body_of, expected_of, sender_issues

INSTANCE = "ba7cc1d6419181d5d8426780b4b32abe8d3cf574774a6817f2c9c136c50b8158"
SOURCE = Source(
    name="Home",
    version="0.6.0",
    instance=INSTANCE,
    platform_version="2026.12.1",
    time_zone="Europe/Vilnius",
    language="en",
)
SENDER_OK = [b for b in bodies() if expected_of(b)["sender"]["sender_ok"]]


def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def item_of(raw: dict[str, Any]) -> Item:
    battery = raw.get("battery")
    return Item(
        ok=raw["ok"],
        name=raw.get("name", ""),
        id=raw.get("id", ""),
        area=raw.get("area", ""),
        kind=raw.get("kind", ""),
        state=raw.get("state", ""),
        since=_time(raw.get("since")),
        icon=raw.get("icon", ""),
        device_class=raw.get("device_class", ""),
        integration=raw.get("integration", ""),
        battery=Battery(battery["pct"], battery["level"], battery["safety"])
        if battery
        else None,
    )


def check_of(raw: dict[str, Any]) -> Check:
    last = raw.get("last_problem")
    counts = raw.get("counts")
    return Check(
        key=raw["key"],
        group=raw["group"],
        name=raw["name"],
        status=raw["status"],
        origin=raw.get("origin", ""),
        since=_time(raw.get("since")),
        summary=raw.get("summary", ""),
        cause=raw.get("cause", ""),
        severity=raw.get("severity", ""),
        fix_url=raw.get("fix_url", ""),
        counts=(counts["problem"], counts["ok"]) if counts else None,
        last_problem=LastProblem(
            _time(last["at"]), _time(last["cleared_at"]), last.get("summary", "")
        )
        if last
        else None,
        items=tuple(item_of(i) for i in raw.get("items", [])),
        truncated=raw.get("truncated", False),
    )


def rebuild(doc: dict[str, Any]) -> str:
    source = doc["source"]
    return build_home_report(
        summary=doc["summary"],
        mode=doc["mode"],
        sent_at_ms=doc["sent_at"],
        source=Source(
            name=source["name"],
            version=source["version"],
            instance=source["instance"],
            platform_version=source.get("platform_version", ""),
            time_zone=source.get("time_zone", ""),
            language=source.get("language", ""),
        ),
        checks=[check_of(c) for c in doc["checks"]],
        priority=doc.get("priority") == "safety",
        interval=doc["interval"],
    )


def sender_order(doc: dict[str, Any]) -> dict[str, Any]:
    """The golden as Home Assistant orders it: problems first, then by group."""
    checks = sorted(
        doc["checks"],
        key=lambda c: (c["status"] != "problem", GROUP_ORDER.index(c["group"])),
    )
    text = json.dumps({**doc, "checks": checks}).replace("+00:00", "Z")
    return json.loads(text)


def test_sender_twin_agrees_with_the_goldens() -> None:
    """The Python rules give every golden body the issues www gave it."""
    for name in bodies():
        issues = sorted(sender_issues(body_of(name)))
        assert issues == expected_of(name)["sender"]["issues"], name


@pytest.mark.parametrize("name", [b for b in SENDER_OK if not b.startswith("12-")])
def test_rebuilt_goldens(name: str) -> None:
    """Every conforming golden, rebuilt from its checks, is the same report."""
    doc = json.loads(body_of(name))
    body = rebuild(doc)
    assert json.loads(body) == sender_order(doc)
    assert sender_issues(body) == []
    # Times go as `Z` (the golden writes `+00:00`): never longer.
    assert len(body.encode()) <= expected_of(name)["sender"]["bytes"]


def max_checks_input() -> list[Check]:
    """The 70 checks × 60 items behind 12-max-checks-trimmed.json."""
    presets = [
        ("leak", "safety", "Water leak", 0),
        ("smoke_gas_co", "safety", "Smoke, gas & CO", 0),
        ("door_window", "safety", "Doors & windows", 0),
        ("devices_offline", "devices_offline", "Devices offline", 3),
        ("zigbee", "devices_offline", "Zigbee", 0),
        ("batteries_critical", "batteries_critical", "Critical batteries", 0),
        ("batteries_low", "batteries_low", "Low batteries", 4),
        ("backups", "system", "Backups", 0),
        ("system_health", "system", "System health", 0),
    ]
    watches = [
        (
            "watch_" + format(0x100000000000 + (i - 1) * 7919, "x"),
            "watches",
            f"Watch {i:02d}",
            3 if (i - 1) % 13 == 0 else 0,
        )
        for i in range(1, 62)
    ]

    def items(key: str, name: str, group: str, problems: int) -> tuple[Item, ...]:
        if group == "batteries_critical":
            return ()
        return tuple(
            Item(
                ok=j >= problems,
                id=f"sensor.{key}_{j}",
                name=f"{name} item {j + 1}",
                kind="low_battery" if group == "batteries_low" else "",
                battery=Battery(12 + j, "ok" if j >= problems else "low", False)
                if group == "batteries_low"
                else None,
            )
            for j in range(60)
        )

    return [
        Check(
            key=key,
            group=group,
            name=name,
            status="problem" if problems else "ok",
            origin="watch" if key.startswith("watch_") else "preset",
            items=items(key, name, group, problems),
        )
        for key, group, name, problems in presets + watches
    ]


def test_trimmed_golden_byte_for_byte() -> None:
    """70 checks × 60 items: the first 64, OK items cut first, ≤ 9,800 bytes."""
    golden = body_of("12-max-checks-trimmed.json")
    doc = json.loads(golden)
    body = build_home_report(
        summary=doc["summary"],
        mode="refresh",
        sent_at_ms=doc["sent_at"],
        source=SOURCE,
        checks=max_checks_input(),
    )
    # Parsed JSON (README §1: key order differs between implementations),
    # and the very same size.
    assert json.loads(body) == doc
    assert len(body.encode()) == len(golden.encode())
    assert sender_issues(body) == []


def test_battery_levels_table() -> None:
    """Home Assistant's battery levels are the contract's table."""
    table = json.loads((CONTRACT / "battery-levels.json").read_text())
    limits = BatteryThresholds(**table["thresholds"])
    for case in table["cases"]:
        assert battery_level(case["pct"], case["safety"], limits) == case["level"]
    assert battery_pct(12.0) == 12
    assert battery_pct(5.55) == 5.5 or battery_pct(5.55) == 5.6
    assert battery_pct(-3) == 0
    assert battery_pct(140) == 100


def big_check(
    i: int, *, name: str = "", summary: str = "", extras: bool = True
) -> Check:
    return Check(
        key=f"watch_{i:012x}",
        group="watches",
        name=name or f"Watch {i}",
        status="problem" if i % 3 == 0 else "ok",
        origin="watch",
        since=datetime(2026, 12, 14, 18, 0, tzinfo=UTC) if extras else None,
        summary=summary,
        fix_url="https://my.home-assistant.io/redirect/repairs/" if extras else "",
        items=tuple(
            Item(ok=j % 2 == 0, id=f"sensor.w{i}_{j}", name=f"Sensor {j}")
            for j in range(60)
        ),
    )


def test_64_checks_of_50_items_fit_and_keep_every_verdict() -> None:
    """Acceptance: ≤ 9,800 B with 64 × 50 items; problems first."""
    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1,
        source=SOURCE,
        checks=[big_check(i, extras=False) for i in range(64)],
    )
    doc = json.loads(body)
    assert len(body.encode()) <= MAX_BYTES
    assert len(doc["checks"]) == 64
    assert sender_issues(body) == []
    statuses = [c["status"] for c in doc["checks"]]
    assert statuses.index("ok") > statuses.count("problem") - 1
    for check in doc["checks"]:
        assert check["truncated"] is True
        assert check["name"].startswith("Watch")


def test_long_names_then_texts_go_before_any_check() -> None:
    """Names go before summaries; with both gone every verdict still fits."""
    checks = [big_check(i, name="Ž" * 120, summary="S" * 1000) for i in range(64)]
    body = build_home_report(
        summary="Home", mode="change", sent_at_ms=1, source=SOURCE, checks=checks
    )
    doc = json.loads(body)
    assert len(body.encode()) <= MAX_BYTES
    assert len(doc["checks"]) == 64
    for check in doc["checks"]:
        assert not {"name", "summary", "since", "fix_url"} & set(check)
    # Only names: the summaries stay when they fit.
    checks = [big_check(i, name="Ž" * 120, summary="short") for i in range(40)]
    doc = json.loads(
        build_home_report(
            summary="Home", mode="change", sent_at_ms=1, source=SOURCE, checks=checks
        )
    )
    assert all("name" not in c for c in doc["checks"])
    assert all(c["summary"] == "short" for c in doc["checks"])


def test_last_resort_drops_the_least_urgent_checks() -> None:
    """A tiny limit: fewer checks, ``checks_truncated``, never over the limit."""
    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1,
        source=SOURCE,
        checks=[big_check(i) for i in range(10)],
        limit=900,
    )
    doc = json.loads(body)
    assert len(body.encode()) <= 900
    assert doc["checks_truncated"] is True
    assert 0 < len(doc["checks"]) < 10


def test_accounting_safety_net(monkeypatch: pytest.MonkeyPatch) -> None:
    """Even an over-eager fill never sends more than the limit."""

    def fill_everything(prepared: list[Any], used: int, limit: int) -> None:
        for check in prepared:
            check.kept = list(range(len(check.items)))

    monkeypatch.setattr(home_report, "_fill_items", fill_everything)
    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1,
        source=SOURCE,
        checks=[big_check(i) for i in range(20)],
    )
    assert len(body.encode()) <= MAX_BYTES


def test_envelope_details() -> None:
    """seq/boot, the summary in UTF-16 units, priority only on a change."""
    checks = [
        Check(key="leak", group="safety", name="Water leak", status="problem"),
        Check(key="leak", group="safety", name="Duplicate", status="ok"),
        Check(key="Bad Key", group="safety", name="x", status="ok"),
        Check(key="x", group="nope", name="x", status="ok"),
        Check(key="y", group="watches", name="y", status="sleeping"),
    ]
    doc = json.loads(
        build_home_report(
            summary="🔥" * 150,
            mode="refresh",
            sent_at_ms=5,
            source=SOURCE,
            checks=checks,
            priority=True,
            boot="b00t",
            seq=7,
        )
    )
    assert doc["boot"] == "b00t"
    assert doc["seq"] == 7
    assert "priority" not in doc
    assert len(doc["summary"].encode("utf-16-le")) <= 400
    assert [c["key"] for c in doc["checks"]] == ["leak"]
    assert doc["checks"][0]["name"] == "Water leak"
    doc = json.loads(
        build_home_report(
            summary="\x00 ",
            mode="change",
            sent_at_ms=5,
            source=Source(name="", version="0.6.0", instance=INSTANCE),
            checks=[],
            priority=True,
        )
    )
    assert doc["priority"] == "safety"
    assert doc["summary"] == "Home"
    assert doc["source"] == {
        "kind": "home-assistant",
        "name": "",
        "version": "0.6.0",
        "instance": INSTANCE,
    }


def test_check_and_item_fields() -> None:
    """Invalid optional fields are left out; cause never on a battery check."""
    at = datetime(2026, 12, 14, 18, 0, tzinfo=UTC)
    checks = [
        Check(
            key="batteries_low",
            group="batteries_low",
            name="Low batteries",
            status="problem",
            cause="sensors_gone",
            severity="loud",
            fix_url="https://example.com/x",
            counts=(-1, 3),
            items=(
                Item(ok=False, id="sensor.a", battery=Battery(8, "low", False)),
                Item(ok=True, name="  "),
            ),
        ),
        Check(
            key="leak",
            group="safety",
            name="Water leak",
            status="ok",
            cause="sensors_gone",
            last_problem=LastProblem(
                at, at + timedelta(minutes=2), "Wet\nkitchen", "sensors_gone"
            ),
            items=(
                Item(
                    ok=True,
                    id="binary_sensor.k",
                    name="Kitchen",
                    kind="Not A Word",
                    icon="http://evil",
                    device_class="moisture",
                    battery=Battery(50, "ok", True),
                    since=datetime(2026, 12, 14, 18, 0),
                ),
            ),
        ),
        Check(
            key="smoke_gas_co",
            group="safety",
            name="Smoke",
            status="ok",
            last_problem=LastProblem(at + timedelta(minutes=5), at),
        ),
    ]
    doc = json.loads(
        build_home_report(
            summary="Home", mode="change", sent_at_ms=1, source=SOURCE, checks=checks
        )
    )
    battery, leak, smoke = doc["checks"]
    assert "cause" not in battery
    assert "severity" not in battery
    assert "fix_url" not in battery
    assert battery["counts"] == {"problem": 0, "ok": 3}
    assert battery["items"] == [
        {
            "id": "sensor.a",
            "ok": False,
            "battery": {"pct": 8, "level": "low", "safety": False},
        }
    ]
    assert "cause" not in leak
    assert leak["last_problem"] == {
        "at": "2026-12-14T18:00:00Z",
        "cleared_at": "2026-12-14T18:02:00Z",
        "summary": "Wet kitchen",
        "cause": "sensors_gone",
    }
    assert leak["items"] == [
        {
            "id": "binary_sensor.k",
            "name": "Kitchen",
            "ok": True,
            "since": "2026-12-14T18:00:00Z",
            "device_class": "moisture",
        }
    ]
    assert "last_problem" not in smoke


def test_text_helpers() -> None:
    """Display text: no controls or lone surrogates; UTC times."""
    assert clean_text("a\u0000b\ud800 \t c\u200b", 10) == "ab c"
    assert clean_text("x" * 300, 200) == "x" * 200
    assert summary_text("🔥" * 300).count("🔥") == 100
    assert iso_time(datetime(2026, 1, 2, 3, 4, 5, 999)) == "2026-01-02T03:04:05Z"


def test_a_check_that_keeps_every_item_says_so() -> None:
    """Trimming elsewhere: a small check sends all its items, truncated false."""
    small = Check(
        key="leak",
        group="safety",
        name="Water leak",
        status="problem",
        items=(
            Item(ok=False, id="binary_sensor.a"),
            Item(ok=False, id="binary_sensor.b"),
        ),
    )
    checks = [small, *(big_check(i, extras=False) for i in range(30))]
    body = build_home_report(
        summary="Home", mode="change", sent_at_ms=1, source=SOURCE, checks=checks
    )
    doc = json.loads(body)
    assert doc["checks"][0]["truncated"] is False
    assert len(doc["checks"][0]["items"]) == 2
    # The accounting is exact: the body is filled to within one item.
    assert MAX_BYTES - 120 < len(body.encode()) <= MAX_BYTES
    assert sender_issues(body) == []
