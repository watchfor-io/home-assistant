"""Resource use with a large organization: 500 monitors + 50 hosts.

Opt-in (slow): RUN_PERF=1 pytest tests/perf -s
Prints entity counts, coordinator snapshot memory (tracemalloc) and API calls.
"""

from __future__ import annotations

import gc
import os
import time
import tracemalloc
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.watchfor.api import Host, Monitor, MonitorMetrics
from custom_components.watchfor.const import (
    CONF_MONITOR_SCOPE,
    MAX_HOST_DEVICES,
    MAX_MONITOR_DEVICES,
    SCOPE_ALL,
    SCOPE_TAGS,
)

from ..conftest import (
    MockClient,
    entry_options,
    make_config_entry,
    make_summary,
    setup_entry,
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("RUN_PERF"), reason="set RUN_PERF=1 to run load tests"
)

MONITORS = 500
HOSTS = 50
TAGGED = 20


def big_monitors(tag: str | None = None) -> list[Monitor]:
    rows = [
        Monitor.from_api(
            {
                "id": f"m{i:04d}",
                "name": f"Load monitor {i:03d}",
                "type": ("http", "ssl", "dns", "heartbeat")[i % 4],
                "target": f"https://site{i}.example.com",
                "status": "up",
                "status_reason": "ok",
                "active": True,
                "tags": ["home-assistant"] if i < TAGGED else ["load"],
                "interval_seconds": 60,
            }
        )
        for i in range(MONITORS)
    ]
    if tag:
        rows = [m for m in rows if tag in m.tags]
    return rows


def big_hosts() -> list[Host]:
    return [
        Host.from_api(
            {
                "id": f"h{i:03d}",
                "name": f"server-{i:02d}",
                "status": "online",
                "metrics": {"cpu_pct": 10, "memory_pct": 40, "disk_pct": 50},
            }
        )
        for i in range(HOSTS)
    ]


def configure(mock_client: MockClient) -> None:
    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        rows = big_monitors(kwargs.get("tag"))
        if status := kwargs.get("status"):
            rows = [m for m in rows if m.status == status]
        return rows[: kwargs.get("max_items", 1000)]

    mock_client.list_monitors.side_effect = list_monitors
    mock_client.list_hosts.return_value = big_hosts()
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": MONITORS, "up": MONITORS},
        hosts={"total": HOSTS, "online": HOSTS},
        incidents={"firing": 0, "acknowledged": 0},
    )
    mock_client.get_monitor_metrics.return_value = {
        f"m{i:04d}": MonitorMetrics(last_check_duration_ms=120, uptime_30d=99.9)
        for i in range(MONITORS)
    }


@pytest.mark.parametrize("scope", [SCOPE_TAGS, SCOPE_ALL])
async def test_large_org_resource_use(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: Any,
    entity_registry: er.EntityRegistry,
    scope: str,
) -> None:
    configure(mock_client)
    entry = make_config_entry(options=entry_options(**{CONF_MONITOR_SCOPE: scope}))
    gc.collect()
    tracemalloc.start()
    started = time.perf_counter()
    await setup_entry(hass, entry)
    setup_s = time.perf_counter() - started
    gc.collect()
    setup_bytes, _peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    entities = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    enabled = sum(1 for e in entities if e.disabled_by is None)
    disabled = len(entities) - enabled
    coordinator = entry.runtime_data.coordinator

    gc.collect()
    tracemalloc.start()
    before = tracemalloc.take_snapshot()
    started = time.perf_counter()
    coordinator._last_full = None  # force a full refresh (lists + metrics)
    coordinator._last_metrics = None
    await coordinator.async_refresh()
    refresh_s = time.perf_counter() - started
    gc.collect()
    after = tracemalloc.take_snapshot()
    tracemalloc.stop()
    grown = sum(stat.size_diff for stat in after.compare_to(before, "filename"))
    data = coordinator.data
    print(
        f"\n[{scope}] monitors in HA={len(data.monitors)} (cap {MAX_MONITOR_DEVICES})"
        f" hosts={len(data.hosts)} (cap {MAX_HOST_DEVICES})"
        f" entities enabled={enabled} disabled={disabled}"
        f" setup={setup_s:.2f}s full_refresh={refresh_s * 1000:.0f}ms"
        f" snapshot_memory_delta={grown / 1024:.0f}KiB"
        f" retained_after_setup={setup_bytes / 1024 / 1024:.1f}MiB"
    )
    assert len(data.monitors) <= MAX_MONITOR_DEVICES
    assert len(data.hosts) <= MAX_HOST_DEVICES
    if scope == SCOPE_TAGS:
        assert len(data.monitors) == TAGGED
    await hass.config_entries.async_unload(entry.entry_id)
