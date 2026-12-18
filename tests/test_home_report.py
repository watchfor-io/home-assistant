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

from custom_components.watchfor.home_report import (
    GROUP_ORDER,
    MAX_BYTES,
    Battery,
    BatteryThresholds,
    Check,
    HostLimits,
    HostReading,
    Item,
    LastProblem,
    Source,
    battery_level,
    battery_pct,
    binary_battery_level,
    build_home_report,
    clean_text,
    iso_time,
    summary_text,
    trim_home_report,
)

from .home_contract import CONTRACT, bodies, body_of, expected_of, sender_issues

BOOT = "4f1c9a7e2b6d8053"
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
        battery=Battery(battery.get("pct"), battery["level"], battery["safety"])
        if battery
        else None,
    )


def check_of(raw: dict[str, Any]) -> Check:
    last = raw.get("last_problem")
    counts = raw.get("counts")
    return Check(
        key=raw["key"],
        group=raw["group"],
        name=raw.get("name", ""),
        status=raw["status"],
        origin=raw.get("origin", ""),
        since=_time(raw.get("since")),
        summary=raw.get("summary", ""),
        cause=raw.get("cause", ""),
        severity=raw.get("severity", ""),
        fix_url=raw.get("fix_url", ""),
        counts=(counts["problem"], counts["ok"]) if counts else None,
        last_problem=LastProblem(
            _time(last["at"]),
            _time(last["cleared_at"]),
            last.get("summary", ""),
            last.get("cause", ""),
        )
        if last
        else None,
        items=tuple(item_of(i) for i in raw.get("items", [])),
        truncated=raw.get("truncated", False),
        pending=raw.get("pending", ""),
        pending_until=_time(raw.get("pending_until")),
    )


def host_of(raw: dict[str, Any] | None) -> HostReading | None:
    if raw is None:
        return None
    limits = raw.get("limits")
    return HostReading(
        cpu_pct=raw["cpu_pct"],
        mem_pct=raw["mem_pct"],
        disk_pct=raw["disk_pct"],
        disk_free_bytes=raw["disk_free_bytes"],
        disk_total_bytes=raw["disk_total_bytes"],
        mem_used_bytes=raw["mem_used_bytes"],
        mem_total_bytes=raw["mem_total_bytes"],
        source=raw["source"],
        sampled_at=_time(raw["sampled_at"]),  # type: ignore[arg-type]
        db_bytes=raw.get("db_bytes"),
        limits=HostLimits(**limits) if limits else None,
    )


def rebuild(doc: dict[str, Any]) -> str:
    source = doc["source"]
    return build_home_report(
        summary=doc["summary"],
        mode=doc["mode"],
        sent_at_ms=doc["sent_at"],
        seq=doc["seq"],
        boot=doc["boot"],
        source=Source(
            name=source["name"],
            version=source["version"],
            instance=source["instance"],
            platform_version=source.get("platform_version", ""),
            time_zone=source.get("time_zone", ""),
            language=source.get("language", ""),
            private=source.get("private") is True,
        ),
        checks=[check_of(c) for c in doc["checks"]],
        priority=doc.get("priority") == "safety",
        interval=doc["interval"],
        host=host_of(doc.get("host")),
        host_unavailable=doc.get("host_unavailable", ""),
    )


def sender_order(doc: dict[str, Any]) -> dict[str, Any]:
    """The golden as Home Assistant orders it: problems first, then by group."""
    checks = sorted(
        doc["checks"],
        key=lambda c: (c["status"] != "problem", GROUP_ORDER.index(c["group"])),
    )
    for check in checks:
        if until := check.get("pending_until"):
            # Times always go in UTC (v3.2 accepts an offset).
            check["pending_until"] = iso_time(_time(until))  # type: ignore[arg-type]
    text = json.dumps({**doc, "checks": checks}).replace("+00:00", "Z")
    return json.loads(text)


def test_sender_twin_agrees_with_the_goldens() -> None:
    """The Python rules give every golden body the issues www gave it."""
    for name in bodies():
        issues = sorted(sender_issues(body_of(name)))
        assert issues == sorted(expected_of(name)["sender"]["issues"]), name


@pytest.mark.parametrize("name", [b for b in SENDER_OK if not b.startswith("12-")])
def test_rebuilt_goldens(name: str) -> None:
    """Every conforming golden, rebuilt from its checks, is the same report."""
    doc = json.loads(body_of(name))
    body = rebuild(doc)
    assert json.loads(body) == sender_order(doc)
    assert sender_issues(body) == []
    # Times go as `Z` (the golden writes `+00:00`): never longer.
    assert len(body.encode()) <= expected_of(name)["sender"]["bytes"]


def trim_case(name: str, part: str) -> dict[str, Any]:
    return json.loads((CONTRACT / "trim" / f"{name}.{part}.json").read_text())


@pytest.mark.parametrize(
    "name",
    sorted(
        p.name.removesuffix(".input.json")
        for p in (CONTRACT / "trim").glob("*.input.json")
    ),
)
def test_trim_goldens_byte_for_byte(name: str) -> None:
    """``trim_home_report`` is ``trimHomeReportV3``: the same bytes."""
    expected = trim_case(name, "output")
    got = trim_home_report(trim_case(name, "input"))
    assert got == expected
    encode = lambda d: json.dumps(d, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    assert encode(got) == encode(expected)
    assert len(encode(got).encode()) <= MAX_BYTES


@pytest.mark.parametrize(("body", "limit"), [("12", 9_800), ("13", 10_200)])
def test_bodies_12_and_13_are_trim_outputs(body: str, limit: int) -> None:
    """The big home trimmed to the sender budget, and to 10,200 bytes."""
    name = next(b for b in bodies() if b.startswith(f"{body}-"))
    got = trim_home_report(trim_case("01-big-home", "input"), limit)
    assert json.dumps(got, ensure_ascii=False, separators=(",", ":")) == body_of(name)


def test_battery_levels_table() -> None:
    """Home Assistant's battery levels are the contract's table."""
    table = json.loads((CONTRACT / "battery-levels.json").read_text())
    limits = BatteryThresholds(**table["thresholds"])
    for case in table["cases"]:
        assert battery_level(case["pct"], case["safety"], limits) == case["level"]
    for case in table["binary_cases"]:
        assert binary_battery_level(case["low"], safety=case["safety"]) == case["level"]
    assert battery_pct(12.0) == 12
    assert battery_pct(5.55) == 5.5 or battery_pct(5.55) == 5.6
    assert battery_pct(-3) == 0
    assert battery_pct(140) == 100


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
            boot="b00tb00t",
            seq=7,
        )
    )
    assert doc["boot"] == "b00tb00t"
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
            seq=1,
            boot=BOOT,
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
            summary="Home",
            mode="change",
            sent_at_ms=1,
            seq=1,
            boot=BOOT,
            source=SOURCE,
            checks=checks,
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
    assert clean_text("a\u0000b\ud800 \t c\u200b\u00ad", 10) == "a b c"
    assert clean_text("x" * 300, 200) == "x" * 200
    assert summary_text("🔥" * 300).count("🔥") == 100
    assert iso_time(datetime(2026, 1, 2, 3, 4, 5, 999)) == "2026-01-02T03:04:05Z"


def test_a_big_home_fits_and_keeps_every_verdict() -> None:
    """Acceptance: 64 checks × 50 items within 9,800 bytes, problems first."""
    checks = [
        Check(
            key=f"watch_{i:012x}",
            group="watches",
            name=f"Watch {i}",
            status="problem" if i % 3 == 0 else "ok",
            origin="watch",
            fix_url="https://my.home-assistant.io/redirect/repairs/",
            items=tuple(
                Item(ok=j % 2 == 0, id=f"sensor.w{i}_{j}", name=f"Sensor {j}")
                for j in range(60)
            ),
        )
        for i in range(70)
    ]
    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1,
        seq=3,
        boot=BOOT,
        source=SOURCE,
        checks=checks,
    )
    doc = json.loads(body)
    assert len(body.encode()) <= MAX_BYTES
    assert len(doc["checks"]) == 64
    assert doc["checks_truncated"] is True
    assert sender_issues(body) == []
    statuses = [c["status"] for c in doc["checks"]]
    assert statuses.index("ok") == statuses.count("problem")


def test_client_budget_is_the_contracts() -> None:
    """Debounce, gap, refresh, budgets and the first report as defaults.json says."""
    from custom_components.watchfor import home  # noqa: PLC0415

    budget = json.loads((CONTRACT / "defaults.json").read_text())["ingest"][
        "client_budget"
    ]
    assert budget["generalReportsPerMinute"] == home.GENERAL_PER_MINUTE
    assert budget["safetyReportsPerMinute"] == home.SAFETY_PER_MINUTE
    assert budget["minChangeGapSeconds"] == home.MIN_GAP_SECONDS
    assert budget["refreshSeconds"] == home.REFRESH_SECONDS
    assert budget["firstReportAfterLoadSeconds"] == (
        home.FIRST_REPORT_AFTER_LOAD_SECONDS
    )
    # The 3 s change debounce is the watch's own (it evaluates 3 s after a
    # change); the report adds only a short gathering pause.
    from custom_components.watchfor.const import (  # noqa: PLC0415
        EVALUATION_DEBOUNCE_SECONDS,
    )

    assert budget["changeDebounceSeconds"] == EVALUATION_DEBOUNCE_SECONDS


def test_private_mode_drops_a_watch_name() -> None:
    """Private: a watch named anything but "Watch <n>" goes nameless."""
    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1_765_000_000_000,
        seq=1,
        boot="b" * 22,
        source=Source(name="Home", version="0.6.0", instance="a" * 64, private=True),
        checks=[
            Check(key="watch_1", group="watches", name="Mum's freezer", status="ok"),
            Check(key="watch_2", group="watches", name="Watch 2", status="ok"),
        ],
    )
    doc = json.loads(body)
    assert "name" not in doc["checks"][0]
    assert doc["checks"][1]["name"] == "Watch 2"
