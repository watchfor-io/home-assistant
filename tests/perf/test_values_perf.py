"""Sensor values (watchfor.report/v2) for a large home: size, time, memory.

Opt-in (slow): RUN_PERF=1 pytest tests/perf/test_values_perf.py -s
Prints, for 100 / 500 / 1,000 sensors with realistic names: chunks, bytes,
the time to build one snapshot from Home Assistant's states and the memory
it holds. Design budget: a 1,000-sensor snapshot under 50 ms on a Raspberry
Pi (this measures the development machine; a Pi 4 is roughly 5x slower).
"""

from __future__ import annotations

import gc
import json
import os
import statistics
import time
import tracemalloc

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.watchfor.const import (
    VALUES_REPORTS_PER_MINUTE,
    VALUES_SAFETY_RESERVE,
)
from custom_components.watchfor.values import (
    MAX_CHUNK_BYTES,
    Envelope,
    build_delta,
    build_item,
    build_snapshot,
    cap_items,
    order_items,
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("RUN_PERF"), reason="set RUN_PERF=1 to run load tests"
)

SALT = "0123456789abcdef0123456789abcdef"
KINDS = (
    ("binary_sensor", "moisture", "off", None, "leak"),
    ("binary_sensor", "smoke", "off", None, "smoke detector"),
    ("sensor", "battery", "87", "%", "battery"),
    ("sensor", "temperature", "21.37", "°C", "temperature"),
    ("sensor", "humidity", "48.2", "%", "humidity"),
    ("binary_sensor", "door", "off", None, "door contact"),
    ("binary_sensor", "motion", "on", None, "motion"),
    ("sensor", "power", "12.4", "W", "plug power"),
)


def make_home(hass: HomeAssistant, count: int) -> list[str]:
    registry = er.async_get(hass)
    ids = []
    for n in range(count):
        domain, cls, state, unit, word = KINDS[n % len(KINDS)]
        entry = registry.async_get_or_create(
            domain,
            "zigbee2mqtt",
            f"0x00158d000{n:07x}_{word}",
            suggested_object_id=f"living_room_aqara_{word.replace(' ', '_')}_{n:04d}",
            original_device_class=cls,
        )
        attrs = {"friendly_name": f"Living room Aqara {word} {n:04d}"}
        if unit:
            attrs["unit_of_measurement"] = unit
        hass.states.async_set(entry.entity_id, state, attrs)
        ids.append(entry.entity_id)
    return ids


def batch_seconds(chunks: int) -> int:
    """1 s apart, at most 25 chunks in any 60 s (28 minus the safety reserve)."""
    room = VALUES_REPORTS_PER_MINUTE - VALUES_SAFETY_RESERVE
    if chunks <= room:
        return chunks - 1
    return 60 * ((chunks - 1) // room) + (chunks - 1) % room


@pytest.mark.parametrize("count", [100, 500, 1000])
async def test_snapshot_cost(hass: HomeAssistant, count: int) -> None:
    hass.config.location_name = "Holiday home"
    ids = make_home(hass, count)
    env = Envelope(
        home="Holiday home", version="0.4.0", instance="1a2b3c4d", interval=300
    )

    def snapshot() -> tuple[int, int, int]:
        items = [i for e in ids if (i := build_item(hass, e, SALT))]
        kept, dropped = cap_items(order_items(items), None)
        snap = build_snapshot(env, kept, batch_id="perf", sent_at=1, dropped=dropped)
        return len(snap.chunks), sum(len(c.encode()) for c in snap.chunks), snap.dropped

    snapshot()  # warm caches
    runs = []
    for _ in range(7):
        start = time.perf_counter()
        chunks, size, dropped = snapshot()
        runs.append((time.perf_counter() - start) * 1000)
    gc.collect()
    tracemalloc.start()
    snapshot()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    items = [i for e in ids if (i := build_item(hass, e, SALT))]
    changed = order_items(items[:64])
    start = time.perf_counter()
    body, sent, _ = build_delta(env, changed, sent_at=1)
    delta_ms = (time.perf_counter() - start) * 1000
    assert body is not None
    snap = build_snapshot(env, order_items(items), batch_id="perf", sent_at=1)
    for chunk in snap.chunks:
        assert len(chunk.encode()) <= MAX_CHUNK_BYTES
        json.loads(chunk)
    print(
        f"\n{count} sensors: {chunks} chunks, {size} B total, "
        f"largest {max(len(c.encode()) for c in snap.chunks)} B, "
        f"{size / count:.0f} B/item, dropped {dropped}; "
        f"snapshot median {statistics.median(runs):.1f} ms (max {max(runs):.1f}), "
        f"peak {peak / 1024:.0f} KiB; delta of {len(sent)} items {len(body.encode())} B "
        f"in {delta_ms:.2f} ms; the batch takes {batch_seconds(chunks)} s"
    )
    assert statistics.median(runs) < 50
