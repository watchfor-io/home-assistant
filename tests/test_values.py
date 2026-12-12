"""watchfor.report/v2 (sensor groups): items, order, chunks and the contract.

The contract fixtures in tests/fixtures/contract are a byte-identical copy of
the cross-repo contract (sensor-report-v2), pinned by MANIFEST.sha256.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from jsonschema import Draft202012Validator
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import values
from custom_components.watchfor.values import (
    MAX_CHUNK_BYTES,
    MAX_DELTA_ITEMS,
    MAX_PARTS,
    MAX_SNAPSHOT_ITEMS,
    Envelope,
    ValueItem,
    build_delta,
    build_item,
    build_snapshot,
    cap_items,
    clean_text,
    clip_utf16,
    delta_summary,
    device_key,
    home_name,
    json_number,
    opaque_key,
    order_items,
    render,
    sendable,
    snapshot_summary,
    units_system,
    utf16_len,
)

CONTRACT = Path(__file__).parent / "fixtures" / "contract"
REPORT = CONTRACT / "sensor-report-v2"
SCHEMA = Draft202012Validator(json.loads((REPORT / "schema.json").read_text()))
EXPECTED = json.loads((REPORT / "expected.schema.json").read_text())
SALT = "0123456789abcdef0123456789abcdef"
ENV = Envelope(home="Test Home", version="0.3.0", instance="1a2b3c4d", interval=300)


def body(name: str) -> bytes:
    return (REPORT / "bodies" / name).read_bytes()


def assert_sender_ok(text: str) -> dict[str, Any]:
    """What the contract asks of every body Home Assistant sends."""
    raw = text.encode()
    assert len(raw) <= MAX_CHUNK_BYTES
    assert not raw.startswith(b"\xef\xbb\xbf")
    data = json.loads(raw)
    errors = [e.message for e in SCHEMA.iter_errors(data)]
    assert not errors, errors
    assert next(iter(data)) == "summary"
    return data


# ------------------------------------------------------------------ contract


def test_contract_copy_is_pinned() -> None:
    """The copy is byte-identical to the contract (and nothing unpinned)."""
    pinned: dict[str, str] = {}
    for line in (CONTRACT / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split("  ", 1)
        pinned[name] = digest
    files = {
        str(path.relative_to(CONTRACT))
        for path in CONTRACT.rglob("*")
        if path.is_file() and path.name != "MANIFEST.sha256"
    }
    assert files == set(pinned)
    for name, digest in pinned.items():
        assert hashlib.sha256((CONTRACT / name).read_bytes()).hexdigest() == digest, (
            name
        )


def test_contract_schema_agrees_with_expected() -> None:
    """Our schema check says what expected.schema.json says, for every body."""
    assert EXPECTED["max_chunk_bytes"] == MAX_CHUNK_BYTES
    for name, case in EXPECTED["cases"].items():
        raw = body(name)
        try:
            ok = not list(SCHEMA.iter_errors(json.loads(raw.decode())))
        except ValueError:
            ok = False
        sender_ok = (
            ok and len(raw) <= MAX_CHUNK_BYTES and not raw.startswith(b"\xef\xbb\xbf")
        )
        assert (ok, sender_ok, len(raw)) == (
            case["schema_valid"],
            case["sender_ok"],
            case["bytes"],
        ), name


def conforming() -> list[str]:
    return sorted(n for n, c in EXPECTED["cases"].items() if c["sender_ok"])


@pytest.mark.parametrize("name", conforming())
def test_contract_frame_round_trip(name: str) -> None:
    """The envelope as the sender writes it: every conforming body, byte for byte."""
    raw = body(name).decode()
    data = json.loads(raw)
    source = data["source"]
    env = Envelope(
        home=source["name"],
        version=source["version"],
        instance=source["instance"],
        interval=data["interval"],
        units_system=data["units_system"],
    )
    again = render(
        env,
        mode=data["mode"],
        summary=data["summary"],
        sent_at=data["sent_at"],
        batch=data.get("batch"),
        dropped=data["dropped"],
        items=[values.dumps(item) for item in data["items"]],
    )
    assert again == raw


def item_from_contract(data: dict[str, Any]) -> ValueItem:
    return ValueItem(
        key=data["key"],
        key_from_entity_id=data.get("key_src") == "entity_id",
        entity_id=data.get("id", ""),
        name=data["name"],
        area=data.get("area"),
        domain=data["domain"],
        device_class=data.get("class"),
        device=data.get("device"),
        value=data.get("value"),
        state=data.get("state"),
        unit=data.get("unit"),
        available=data["available"],
        changed=data.get("changed"),
        reported=data.get("reported"),
        avail_changed=data.get("avail_changed"),
        scope=data["scope"],
    )


def test_contract_items_round_trip() -> None:
    """Items with every field the sender always writes encode byte for byte."""
    checked = 0
    for name in conforming():
        for item in json.loads(body(name))["items"]:
            if "available" in item and "scope" in item:
                assert item_from_contract(item).encode() == values.dumps(item), name
                checked += 1
    assert checked >= 10


def fixture_home(hass: HomeAssistant) -> dict[str, str]:
    """The four sensors of the design example (02), as Home Assistant has them."""
    hass.config.location_name = "Test Home"
    config = MockConfigEntry(domain="test")
    config.add_to_hass(hass)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    areas = ar.async_get(hass)
    keys: dict[str, str] = {}

    def add(
        object_id: str,
        domain: str,
        device_class: str,
        key: int,
        name: str,
        area: str | None = None,
    ) -> str:
        device = devices.async_get_or_create(
            config_entry_id=config.entry_id, identifiers={("test", object_id)}
        )
        entry = entities.async_get_or_create(
            domain,
            "test",
            object_id,
            suggested_object_id=object_id,
            original_device_class=device_class,
            original_name=name,
            device_id=device.id,
        )
        if area:
            entities.async_update_entity(
                entry.entity_id, area_id=areas.async_get_or_create(area).id
            )
        keys[entry.id] = f"{0x3F9A1C2E5B7D0000 + key:016x}"
        keys[f"device:{device.id}"] = f"{0xC91E000000000000 + key:016x}"
        return entry.entity_id

    leak = add(
        "kitchen_leak", "binary_sensor", "moisture", 1, "Kitchen leak", "Kitchen"
    )
    hass.states.async_set(
        leak, "off", {"friendly_name": "Kitchen leak"}, timestamp=1765501000
    )
    hass.states.async_set(
        leak, "off", {"friendly_name": "Kitchen leak"}, timestamp=1765533590
    )
    freezer = add(
        "garage_freezer_temperature",
        "sensor",
        "temperature",
        2,
        "Garage freezer",
        "Garage",
    )
    hass.states.async_set(
        freezer,
        "-17.5",
        {"friendly_name": "Garage freezer", "unit_of_measurement": "°C"},
        timestamp=1765533540,
    )
    battery = add(
        "front_door_lock_battery", "sensor", "battery", 3, "Front door lock battery"
    )
    attrs = {"friendly_name": "Front door lock battery", "unit_of_measurement": "%"}
    hass.states.async_set(battery, "14", attrs, timestamp=1765400000)
    hass.states.async_set(battery, "14", attrs, timestamp=1765530000)
    motion = add("hall_motion", "binary_sensor", "motion", 4, "Hall motion")
    hass.states.async_set(
        motion, "unavailable", {"friendly_name": "Hall motion"}, timestamp=1765531000
    )
    return keys


async def test_contract_bodies_from_home_assistant(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Home Assistant states → the contract's 01 and 02 bodies, byte for byte."""
    keys = fixture_home(hass)
    monkeypatch.setattr(values, "opaque_key", lambda salt, value: keys[value])
    env = Envelope(
        home=home_name(hass),
        version="0.3.0",
        instance="1a2b3c4d",
        interval=300,
        units_system=units_system(hass),
    )
    ids = [
        "binary_sensor.kitchen_leak",
        "sensor.garage_freezer_temperature",
        "sensor.front_door_lock_battery",
        "binary_sensor.hall_motion",
    ]
    items = [build_item(hass, i, SALT) for i in ids]
    assert all(items)
    snapshot = build_snapshot(
        env, [i for i in items if i], batch_id="b7f3", sent_at=1765533600123
    )
    assert snapshot.chunks == (body("02-design-example.json").decode(),)
    one = build_snapshot(env, [items[0]], batch_id="b0001", sent_at=1765533600123)  # type: ignore[list-item]
    assert one.chunks == (body("01-minimal-values.json").decode(),)
    # The sender's own order: leak, battery, offline, the rest.
    assert [i.entity_id for i in order_items(i for i in items if i)] == [
        ids[0],
        ids[2],
        ids[3],
        ids[1],
    ]


# ----------------------------------------------------------------- text etc.


def test_clean_text() -> None:
    assert clean_text("Kitchen leak") == "Kitchen leak"
    assert clean_text(None) is None
    assert clean_text(12) is None
    assert clean_text("   ") is None
    assert clean_text("\u200b\u200e") is None
    # Bidi and zero-width go, controls and line breaks become one space.
    assert clean_text("Kitchen\u202e leak\u200b \u0007bell\n\tnext") == (
        "Kitchen leak bell next"
    )
    assert clean_text("a\u2028b\u2029c�") == "a b c"
    # A ping path never leaves in a name.
    assert clean_text("Ping https://ping.watchfor.io/p/AbCdEfGhIjKlMnOp1234/fail") == (
        "Ping https://ping.watchfor.io/p/…/fail"
    )
    assert clean_text("see /p/short") == "see /p/short"
    # Clipped to 200 UTF-16 units, never splitting an emoji.
    assert clean_text("x" * 250) == "x" * 200
    assert clean_text("😀" * 150) == "😀" * 100
    assert clean_text("ab  ", 3) == "ab"


def test_utf16_helpers() -> None:
    assert utf16_len("a😀") == 3
    assert clip_utf16("abc", 2) == "ab"
    assert clip_utf16("a😀b", 2) == "a"
    assert clip_utf16("a😀b", 3) == "a😀"
    assert clip_utf16("a😀", 10) == "a😀"
    assert clip_utf16("ab", 3) == "ab"


def test_numbers_and_keys() -> None:
    assert json_number(14.0) == 14
    assert isinstance(json_number(14.0), int)
    assert json_number(-17.5) == -17.5
    assert json_number(21.456789) == 21.4568
    assert json_number(-0.00001) == 0
    assert json_number(float("nan")) is None
    assert json_number(float("inf")) is None
    assert json_number(1e300) == 1e300
    assert opaque_key(SALT, "abc") == opaque_key(SALT, "abc")
    assert opaque_key(SALT, "abc") != opaque_key("other", "abc")
    assert len(opaque_key(SALT, "abc")) == 16
    assert device_key(SALT, "abc") != opaque_key(SALT, "abc")


def test_summaries() -> None:
    assert snapshot_summary("Test Home", 1, 0, 1) == "Test Home · 1 sensor · values"
    assert snapshot_summary("Test Home", 6, 0, 3) == (
        "Test Home · 6 sensors · values (1/3)"
    )
    assert delta_summary("Test Home", 1) == "Test Home · 1 change"
    assert delta_summary("Test Home", 4) == "Test Home · 4 changes"
    long = snapshot_summary("😀" * 120, 1000, 31, 32)
    assert utf16_len(long) <= 200
    assert long.endswith(" · 1000 sensors · values (32/32)")


# --------------------------------------------------------------------- items


async def test_build_item_scopes_and_privacy(hass: HomeAssistant) -> None:
    hass.config.location_name = ""
    assert home_name(hass) == "Home"
    hass.config.units = US_CUSTOMARY_SYSTEM
    assert units_system(hass) == "us_customary"
    entities = er.async_get(hass)
    hass.states.async_set("person.anna", "home")
    hass.states.async_set("device_tracker.phone", "home")
    hass.states.async_set("sensor.phone_geocoded_location", "Somewhere 1")
    hass.states.async_set("sensor.car", "5", {"latitude": 1, "longitude": 2})
    hass.states.async_set("light.kitchen", "on")
    for entity_id in (
        "person.anna",
        "device_tracker.phone",
        "sensor.phone_geocoded_location",
        "sensor.car",
        "light.kitchen",
    ):
        assert not sendable(hass, entity_id)
        assert build_item(hass, entity_id, SALT) is None

    # No registry entry: keyed by entity id; class from the state.
    hass.states.async_set(
        "binary_sensor.window",
        "on",
        {"device_class": "window", "friendly_name": "Bad\u202e window"},
    )
    window = build_item(hass, "binary_sensor.window", SALT)
    assert window is not None
    assert window.key_from_entity_id
    assert window.key == opaque_key(SALT, "binary_sensor.window")
    assert window.as_dict()["key_src"] == "entity_id"
    assert window.name == "Bad window"
    assert (window.scope, window.state, window.device_class) == ("full", "on", "window")
    assert window.priority == values.PRIORITY_OTHER

    # Motion: only whether it is online, never its state or times.
    hass.states.async_set("binary_sensor.motion", "on", {"device_class": "motion"})
    motion = build_item(hass, "binary_sensor.motion", SALT)
    assert motion is not None
    assert motion.as_dict() == {
        "key": motion.key,
        "key_src": "entity_id",
        "id": "binary_sensor.motion",
        "name": "binary_sensor.motion",
        "domain": "binary_sensor",
        "class": "motion",
        "available": True,
        "scope": "availability",
    }
    back = build_item(
        hass, "binary_sensor.motion", SALT, back_at={"binary_sensor.motion": 123}
    )
    assert back is not None
    assert back.avail_changed == 123
    # Energy is not sent; a class that is not a plain word counts as none.
    hass.states.async_set("sensor.energy", "12.5", {"device_class": "energy"})
    hass.states.async_set("sensor.odd", "1", {"device_class": "Weird Class"})
    for entity_id in ("sensor.energy", "sensor.odd"):
        item = build_item(hass, entity_id, SALT)
        assert item is not None
        assert item.scope == "availability"
        assert item.value is None
    assert build_item(hass, "sensor.odd", SALT).device_class is None  # type: ignore[union-attr]

    # Registered without a state yet: offline, no times.
    entry = entities.async_get_or_create(
        "binary_sensor", "test", "smoke1", original_device_class="smoke"
    )
    smoke = build_item(hass, entry.entity_id, SALT)
    assert smoke is not None
    assert smoke.key == opaque_key(SALT, entry.id)
    assert not smoke.available
    assert smoke.avail_changed is None
    assert smoke.priority == values.PRIORITY_ALARM
    assert smoke.safety
    assert smoke.device is None


async def test_build_item_values(hass: HomeAssistant) -> None:
    hass.states.async_set(
        "sensor.t",
        "21.456789",
        {"device_class": "temperature", "unit_of_measurement": "°C"},
    )
    t = build_item(hass, "sensor.t", SALT)
    assert t is not None
    assert (t.value, t.state, t.unit) == (21.4568, None, "°C")
    # Not a number: its state (lower case) instead.
    hass.states.async_set("sensor.h", "Unknown", {"device_class": "humidity"})
    h = build_item(hass, "sensor.h", SALT)
    assert h is not None
    assert (h.value, h.state, h.unit) == (None, "unknown", None)
    hass.states.async_set("sensor.nan", "nan", {"device_class": "power"})
    assert build_item(hass, "sensor.nan", SALT).state == "nan"  # type: ignore[union-attr]
    # A unit too long to send is left out rather than cut short; states are clipped.
    hass.states.async_set(
        "sensor.p",
        "5",
        {"device_class": "power", "unit_of_measurement": "W" * 21},
    )
    assert build_item(hass, "sensor.p", SALT).unit is None  # type: ignore[union-attr]
    hass.states.async_set(
        "binary_sensor.problem", "x" * 60, {"device_class": "problem"}
    )
    assert build_item(hass, "binary_sensor.problem", SALT).state == "x" * 40  # type: ignore[union-attr]
    # Unavailable: offline since it went, nothing else.
    hass.states.async_set(
        "sensor.b", "unavailable", {"device_class": "battery"}, timestamp=1765531000
    )
    b = build_item(hass, "sensor.b", SALT)
    assert b is not None
    assert b.as_dict() == {
        "key": b.key,
        "key_src": "entity_id",
        "id": "sensor.b",
        "name": "sensor.b",
        "domain": "sensor",
        "class": "battery",
        "available": False,
        "avail_changed": 1765531000,
        "scope": "full",
    }
    assert b.priority == values.PRIORITY_BATTERY
    hass.states.async_set("sensor.x", "unavailable", {"device_class": "pm25"})
    x = build_item(hass, "sensor.x", SALT)
    assert x is not None
    assert x.priority == values.PRIORITY_OFFLINE
    assert x.fingerprint == (False, None, None)


# ---------------------------------------------------------- order, cap, chunk


def item(
    n: int,
    *,
    cls: str = "temperature",
    domain: str = "sensor",
    name: str = "",
    available: bool = True,
) -> ValueItem:
    return ValueItem(
        key=f"{n:016x}",
        domain=domain,
        name=name or f"Sensor {n:04d}",
        scope="full",
        available=available,
        entity_id=f"{domain}.s{n:04d}",
        device_class=cls,
        value=20.5 if domain == "sensor" else None,
        state="off" if domain == "binary_sensor" else None,
        unit="°C" if domain == "sensor" else None,
        changed=1765533000,
        reported=1765533500,
    )


def test_order_and_cap() -> None:
    leak = item(5, cls="moisture", domain="binary_sensor")
    co = item(6, cls="carbon_monoxide")
    battery = item(7, cls="battery")
    offline = item(8, available=False)
    other = [item(n) for n in range(10, 14)]
    ordered = order_items([*other, offline, battery, co, leak])
    assert ordered[:4] == [leak, co, battery, offline]
    kept, dropped = cap_items(ordered, 3)
    assert kept == [leak, co, battery]
    assert dropped == len(ordered) - 3
    # Safety is never paywalled, whatever the cap.
    kept, dropped = cap_items(ordered, 0)
    assert kept == [leak, co]
    assert cap_items(ordered, None) == (ordered, 0)
    many = [item(n) for n in range(MAX_SNAPSHOT_ITEMS + 5)]
    kept, dropped = cap_items(many, None)
    assert (len(kept), dropped) == (MAX_SNAPSHOT_ITEMS, 5)


def test_snapshot_chunks_large_home() -> None:
    """1,000 sensors: every chunk ≤ 9,800 B, valid, one batch, offsets add up."""
    items = order_items(
        [
            item(n, name=f"Living room multisensor {n:04d} temperature")
            for n in range(1000)
        ]
    )
    snap = build_snapshot(ENV, items, batch_id="big1", sent_at=1765533600123)
    assert 1 < len(snap.chunks) <= MAX_PARTS
    offset = 0
    keys: list[str] = []
    for part, chunk in enumerate(snap.chunks):
        data = assert_sender_ok(chunk)
        assert data["batch"] == {
            "id": "big1",
            "part": part,
            "parts": len(snap.chunks),
            "total": len(snap.items),
            "offset": offset,
        }
        assert data["summary"].endswith(f"({part + 1}/{len(snap.chunks)})")
        offset += len(data["items"])
        keys += [i["key"] for i in data["items"]]
    assert keys == [i.key for i in snap.items]
    assert offset == len(snap.items) == 1000 - snap.dropped


def test_snapshot_more_than_32_chunks_drops_the_rest() -> None:
    fat = [item(n, name="ž" * 200) for n in range(MAX_SNAPSHOT_ITEMS)]
    snap = build_snapshot(ENV, fat, batch_id="fat", sent_at=1)
    assert len(snap.chunks) == MAX_PARTS
    assert snap.dropped == MAX_SNAPSHOT_ITEMS - len(snap.items) > 0
    for chunk in snap.chunks:
        assert assert_sender_ok(chunk)["dropped"] == snap.dropped


def test_snapshot_empty_and_too_big() -> None:
    empty = build_snapshot(ENV, [], batch_id="e", sent_at=1)
    data = assert_sender_ok(empty.chunks[0])
    assert data["items"] == []
    assert data["batch"]["total"] == 0
    huge = ValueItem(
        key="0" * 16, domain="sensor", name="x" * 20_000, scope="full", available=True
    )
    snap = build_snapshot(ENV, [huge, item(1)], batch_id="h", sent_at=1, dropped=2)
    assert snap.dropped == 3
    assert len(snap.items) == 1
    # Exactly 500 small items per chunk at most.
    tiny = [
        ValueItem(
            key=f"{n:016x}", domain="sensor", name="t", scope="full", available=True
        )
        for n in range(501)
    ]
    many = build_snapshot(ENV, tiny, batch_id="t", sent_at=1)
    assert max(len(json.loads(c)["items"]) for c in many.chunks) <= 500


def test_delta() -> None:
    changed = [item(n, cls="moisture", domain="binary_sensor") for n in range(100)]
    text, sent, too_big = build_delta(ENV, changed, sent_at=1765533600123)
    assert text is not None
    data = assert_sender_ok(text)
    assert data["mode"] == "delta"
    assert "batch" not in data
    assert len(sent) == len(data["items"]) <= MAX_DELTA_ITEMS
    assert data["summary"] == f"Test Home · {len(sent)} changes"
    assert too_big == []
    # Bytes, not count, can be the limit too.
    wide = [item(n, name="ž" * 200) for n in range(40)]
    text, sent, _ = build_delta(ENV, wide, sent_at=1)
    assert text is not None
    assert len(sent) < 40
    assert_sender_ok(text)
    tiny = [
        ValueItem(
            key=f"{n:016x}", domain="sensor", name="t", scope="full", available=True
        )
        for n in range(100)
    ]
    text, sent, _ = build_delta(ENV, tiny, sent_at=1)
    assert len(sent) == MAX_DELTA_ITEMS
    assert_sender_ok(text or "")
    huge = ValueItem(
        key="0" * 16, domain="sensor", name="x" * 20_000, scope="full", available=True
    )
    assert build_delta(ENV, [huge], sent_at=1) == (None, [], [huge])
    assert build_delta(ENV, [], sent_at=1) == (None, [], [])
