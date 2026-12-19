"""0.7: host resources (CPU, memory, disk, database) and the server's features.

The readings come from a fake psutil (Container, Core) or a fake Supervisor
(Home Assistant OS); the report carries ``host`` and the ``host_resources``
check only while WatchFor lists ``host_resources``, and why a check is
unknown only while it lists ``check_pending`` (contract v3.2, README §7.1).
"""

from __future__ import annotations

from collections import namedtuple
from collections.abc import Generator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import itertools
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import Home, WatchForClient, WatchForError
from custom_components.watchfor.const import CONF_HOME, CONF_PRESETS, CONF_WATCHES
from custom_components.watchfor.home import home_data
from custom_components.watchfor.home_report import (
    Check,
    HostLimits,
    HostReading,
    Source,
    build_home_report,
)
from custom_components.watchfor.host import (
    CONF_HOST,
    GIB,
    HostMonitor,
    apply_host_changes,
    cpu_busy_pct,
    gb_text,
    host_enabled,
    host_limits,
    minutes_text,
    pct_text,
)

from .conftest import (
    FREEZER_ENTITY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .home_contract import CONTRACT, sender_issues
from .test_home import (  # noqa: F401 - home_ping is a fixture
    HOME_ID,
    home_entry_data,
    home_ping,
    last_report,
    make_home,
    sent,
    settle,
    unregistered_data,
)

FEATURES = ["host_resources", "check_pending"]


CPU_TIMES = namedtuple("CPU_TIMES", "user system idle iowait guest guest_nice")


class FakePsutil:
    """psutil as the readers use it: CPU %, memory, a disk."""

    class AccessDenied(Exception):
        """psutil.AccessDenied."""

    def __init__(self) -> None:
        self.cpu = 12.4
        self.mem_total = 8 * GIB
        self.mem_available = int(4.7 * GIB)
        self.disk_total = 31 * GIB
        self.disk_free = int(11.4 * GIB)
        self.fail: Exception | None = None
        # CPU times: each read moves on 100 s, ``cpu`` % of them busy.
        self.times_calls = 0
        self._total = 0.0
        self._busy = 0.0

    def cpu_times(self) -> Any:
        if self.fail is not None:
            raise self.fail
        self.times_calls += 1
        self._total += 100.0
        self._busy += self.cpu
        return CPU_TIMES(
            user=self._busy,
            system=0.0,
            idle=self._total - self._busy,
            iowait=0.0,
            guest=0.0,
            guest_nice=0.0,
        )

    def virtual_memory(self) -> SimpleNamespace:
        return SimpleNamespace(total=self.mem_total, available=self.mem_available)

    def disk_usage(self, path: str) -> SimpleNamespace:
        used = self.disk_total - self.disk_free
        return SimpleNamespace(
            total=self.disk_total,
            free=self.disk_free,
            used=used,
            percent=round(used / self.disk_total * 100, 1),
        )


@pytest.fixture
def psutil() -> Generator[FakePsutil]:
    """A Container install: psutil there, no Supervisor."""
    fake = FakePsutil()
    with (
        patch("custom_components.watchfor.host._load_psutil", return_value=fake),
        # The first read's two samples, without the half second between them.
        patch("custom_components.watchfor.host.FIRST_CPU_SECONDS", 0),
        patch(
            "homeassistant.helpers.system_info.async_get_system_info",
            AsyncMock(return_value={"installation_type": "Home Assistant Container"}),
        ),
    ):
        yield fake


def _supervisor(info: dict[str, Any] | Exception) -> ModuleType:
    module = ModuleType("homeassistant.components.hassio")

    def get_host_info(_: HomeAssistant) -> dict[str, Any]:
        if isinstance(info, Exception):
            raise info
        return dict(info)

    module.get_host_info = get_host_info  # type: ignore[attr-defined]
    return module


def host_check(doc: dict[str, Any]) -> dict[str, Any]:
    return next(c for c in doc["checks"] if c["key"] == "host_resources")


def monitor(entry: MockConfigEntry) -> HostMonitor:
    host: HostMonitor = entry.runtime_data.heartbeats.host
    return host


async def home(
    hass: HomeAssistant,
    *,
    features: list[str] | None = FEATURES,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """A home in WatchFor whose answers (GET /homes/{id} too) list ``features``."""
    if features is not None:
        data = home_entry_data(features=features)
        answer = replace(make_home(), features=tuple(features))
    else:
        data, answer = home_entry_data(), make_home()
    # Every Home answer lists them: GET, and a re-POST (versions, private).
    for method in (WatchForClient.get_home, WatchForClient.create_home):
        assert isinstance(method, AsyncMock)
        method.side_effect = None
        method.return_value = answer
    return await setup_entry(hass, make_config_entry(data=data, options=options))


def _put_keys(mock_client: MockClient) -> list[str]:
    return [c["key"] for c in mock_client.put_home_checks.await_args.args[1]]


# ------------------------------------------------------------------ helpers


def test_limits_options_and_words() -> None:
    """Defaults per field; changes in GB and minutes; plain numbers."""
    assert host_limits({}) == HostLimits()
    assert host_enabled({}) is True
    assert host_enabled({CONF_HOST: {"enabled": False}}) is False
    assert host_limits({CONF_HOST: "junk"}) == HostLimits()
    custom = host_limits(
        {CONF_HOST: {"cpu_pct": 80, "mem_for_s": 60, "db_max_bytes": 5 * GIB}}
    )
    assert (custom.cpu_pct, custom.mem_for_s, custom.db_max_bytes) == (80, 60, 5 * GIB)
    assert host_limits({CONF_HOST: {"db_max_bytes": 0, "cpu_for_s": "x"}}) == (
        HostLimits()
    )
    changed = apply_host_changes(
        {CONF_HOST: {"db_max_bytes": GIB}},
        {
            "enabled": False,
            "cpu_pct": 85,
            "cpu_for_min": 5,
            "mem_for_min": 0,
            "disk_free_min_gb": 3,
            "db_max_gb": None,
        },
    )
    assert changed == {
        "enabled": False,
        "cpu_pct": 85,
        "cpu_for_s": 300,
        "mem_for_s": 0,
        "disk_free_min_bytes": 3 * GIB,
    }
    assert apply_host_changes({}, {"db_max_gb": 2}) == {"db_max_bytes": 2 * GIB}
    assert gb_text(2.4 * GIB) == "2.4 GB"
    assert gb_text(31 * GIB) == "31 GB"
    assert gb_text(2.4 * GIB, "de") == "2,4 GB"
    assert gb_text(230 * GIB) == "230 GB"
    assert pct_text(91.6) == "92 %"
    assert [minutes_text(s) for s in (0, 30, 900, 3600, 7200)] == [
        "",
        "1 min",
        "15 min",
        "1 h",
        "2 h",
    ]


def test_host_block_forms() -> None:
    """Minimal numbers; inconsistent readings are never sent."""
    at = datetime(2026, 12, 14, 18, 49, 58, tzinfo=UTC)
    reading = HostReading(
        cpu_pct=12.0,
        mem_pct=41.26,
        disk_pct=120,
        disk_free_bytes=11.4 * GIB,  # type: ignore[arg-type]
        disk_total_bytes=31 * GIB,
        mem_used_bytes=3,
        mem_total_bytes=8,
        source="psutil",
        sampled_at=at,
        db_bytes=5,
        limits=HostLimits(cpu_for_s=10**6, db_max_bytes=7),
    )
    block = reading.as_dict()
    assert block is not None
    assert block["cpu_pct"] == 12
    assert isinstance(block["cpu_pct"], int)
    assert block["mem_pct"] == 41.3
    assert block["disk_pct"] == 100
    assert block["disk_free_bytes"] == int(11.4 * GIB)
    assert block["limits"]["cpu_for_s"] == 86_400
    assert block["limits"]["db_max_bytes"] == 7
    assert replace(reading, mem_used_bytes=9).as_dict() is None
    assert replace(reading, source="glances").as_dict() is None
    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=int(at.timestamp() * 1000) + 2000,
        seq=1,
        boot="b" * 22,
        source=Source(name="Home", version="0.7.0", instance="a" * 64),
        checks=[],
        host=replace(reading, mem_used_bytes=9),
        host_unavailable="error",
    )
    # An inconsistent reading: why there is none instead.
    assert json.loads(body)["host_unavailable"] == "error"
    assert sender_issues(body) == []


@pytest.mark.parametrize(
    "case",
    json.loads((CONTRACT / "host-cases.json").read_text())["cases"],
    ids=lambda c: c["name"],
)
def test_host_cases_sender_issues(case: dict[str, Any]) -> None:
    """The Python sender rules give every host case the issues www gave it."""
    assert sorted(sender_issues(case["body"])) == sorted(case["sender_issues"])


def test_pending_needs_unknown_and_until_needs_starting() -> None:
    """Reasons only on unknown checks; a time only with "starting"."""
    until = datetime(2026, 12, 14, 19, 2, tzinfo=UTC)
    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1,
        seq=1,
        boot="b" * 22,
        source=Source(name="Home", version="0.7.0", instance="a" * 64),
        checks=[
            Check(
                "leak",
                "safety",
                "Leak",
                "unknown",
                pending="starting",
                pending_until=until,
            ),
            Check("backups", "system", "Backups", "ok", pending="schedule"),
            Check("zigbee", "devices_offline", "Z", "unknown", pending="bogus"),
            Check(
                "door_window",
                "safety",
                "D",
                "unknown",
                pending="first_check",
                pending_until=until,
            ),
        ],
    )
    doc = json.loads(body)
    by_key = {c["key"]: c for c in doc["checks"]}
    assert by_key["leak"]["pending"] == "starting"
    assert by_key["leak"]["pending_until"] == "2026-12-14T19:02:00Z"
    assert "pending" not in by_key["backups"]
    assert "pending" not in by_key["zigbee"]
    assert "pending_until" not in by_key["door_window"]
    assert sender_issues(body) == []


# ------------------------------------------------------------- home reports


async def test_a_home_reports_its_host(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Readings, limits and the check; sensors; the card's payload."""
    entry = await home(hass)
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    host = doc["host"]
    assert host["source"] == "psutil"
    assert host["cpu_pct"] == 12.4
    assert host["disk_total_bytes"] == 31 * GIB
    assert host["limits"] == {
        "cpu_pct": 90,
        "cpu_for_s": 900,
        "mem_pct": 90,
        "mem_for_s": 900,
        "disk_pct": 90,
        "disk_free_min_bytes": 2 * GIB,
    }
    assert "db_bytes" not in host
    check = host_check(doc)
    assert check["status"] == "ok"
    assert check["name"] == "Home Assistant host resources"
    assert check["summary"] == "CPU, memory and disk within limits"
    assert [i["kind"] for i in check["items"]] == [
        "host_cpu",
        "host_memory",
        "host_disk",
    ]
    assert check["items"][0] == {
        "name": "CPU",
        "kind": "host_cpu",
        "ok": True,
        "state": "12 %",
    }
    assert check["counts"] == {"problem": 0, "ok": 3}
    assert "host_resources" in _put_keys(mock_client)
    # The first CPU reading takes two samples; the next ones count since the last.
    assert psutil.times_calls == 2
    # Sensors people can automate on.
    registry = er.async_get(hass)
    ids = {
        key: registry.async_get_entity_id("sensor", "watchfor", f"org_123_ha_{key}")
        for key in (
            "host_cpu",
            "host_memory",
            "host_disk",
            "host_disk_free",
            "host_database",
        )
    }
    org = entry.runtime_data.organization_id
    ids = {
        key: registry.async_get_entity_id("sensor", "watchfor", f"{org}_ha_{key}")
        for key in (
            "host_cpu",
            "host_memory",
            "host_disk",
            "host_disk_free",
            "host_database",
        )
    }
    assert all(ids.values())
    assert hass.states.get(ids["host_cpu"]).state == "12.4"
    memory = hass.states.get(ids["host_memory"])
    assert memory.attributes["total_bytes"] == 8 * GIB
    assert memory.attributes["state_class"] == "measurement"
    assert (
        hass.states.get(ids["host_disk_free"]).attributes["unit_of_measurement"]
        == "GiB"
    )
    assert hass.states.get(ids["host_disk"]).attributes["total_bytes"] == 31 * GIB
    assert hass.states.get(ids["host_cpu"]).attributes.get("total_bytes") is None
    # No recorder here: no database size.
    assert hass.states.get(ids["host_database"]).state == "unavailable"
    # The card.
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    card = (await client.receive_json())["result"]["entries"][0]["host"]
    assert card["source"] == "psutil"
    assert card["status"] == "ok"
    assert card["installation"] == "Home Assistant Container"
    assert card["hardware_page"] is None
    assert card["verdicts"] == {
        "host_cpu": "ok",
        "host_memory": "ok",
        "host_disk": "ok",
    }
    assert card["sensors"]["host_cpu"] == ids["host_cpu"]
    assert card["reading"]["mem_total_bytes"] == 8 * GIB
    # One of the home's checks in WatchFor: Home health counts it.
    assert card["check"] is True


async def test_limits_crossed(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """The disk at once; CPU only once held for its 15 minutes."""
    psutil.disk_free = int(2.4 * GIB)
    psutil.cpu = 95
    entry = await home(hass)
    await settle(hass, freezer, 3)
    check = host_check(last_report(home_ping))
    assert check["status"] == "problem"
    assert check["summary"] == "Disk 92 % full — over your 90 % limit (2.4 GB free)"
    assert check["items"][0]["kind"] == "host_disk"
    assert check["items"][0]["ok"] is False
    assert check["fix_url"] == "https://my.home-assistant.io/redirect/system_health/"
    assert monitor(entry).verdicts["host_cpu"] == "over"
    for _ in range(15):
        await settle(hass, freezer, 60)
    await settle(hass, freezer, 6)
    check = host_check(last_report(home_ping))
    assert monitor(entry).verdicts["host_cpu"] == "problem"
    assert check["summary"] == (
        "CPU at 90 % or more for 15 min · Disk 92 % full — over your 90 % limit (2.4 GB free)"
    )
    assert [i["ok"] for i in check["items"]] == [False, False, True]
    # Back below: OK at once.
    psutil.cpu = 20
    psutil.disk_free = 20 * GIB
    await settle(hass, freezer, 60)
    await settle(hass, freezer, 6)
    check = host_check(last_report(home_ping))
    assert check["status"] == "ok"
    assert "last_problem" in check


async def test_at_once_and_memory_limits(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """A limit "at once" (0 s); memory; no free-space limit."""
    psutil.mem_available = int(0.4 * GIB)
    options = entry_options(
        **{CONF_HOST: {"mem_for_s": 0, "disk_free_min_bytes": 0, "cpu_for_s": 0}}
    )
    await home(hass, options=options)
    await settle(hass, freezer, 3)
    check = host_check(last_report(home_ping))
    assert check["summary"] == "Memory at 90 % or more"


async def test_supervisor_disk_and_the_database(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Home Assistant OS: the disk as the Supervisor counts it; SQLite's size."""
    db = tmp_path / "home-assistant_v2.db"
    db.write_bytes(b"x" * 6000)
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.hassio",
        _supervisor({"disk_total": 31.0, "disk_used": 28.6, "disk_free": 2.4}),
    )
    hass.config.components.add("recorder")
    recorder = SimpleNamespace(db_url=f"sqlite:///{db}")
    with (
        patch("custom_components.watchfor.host.is_hassio", return_value=True),
        patch(
            "homeassistant.helpers.system_info.async_get_system_info",
            AsyncMock(return_value={"installation_type": "Home Assistant OS"}),
        ),
        patch("homeassistant.components.recorder.get_instance", return_value=recorder),
    ):
        entry = await home(
            hass, options=entry_options(**{CONF_HOST: {"db_max_bytes": 5000}})
        )
        await settle(hass, freezer, 3)
        doc = last_report(home_ping)
        assert doc["host"]["source"] == "supervisor"
        assert doc["host"]["disk_free_bytes"] == int(2.4 * GIB)
        assert doc["host"]["db_bytes"] == 6000
        assert doc["host"]["limits"]["db_max_bytes"] == 5000
        check = host_check(doc)
        assert check["summary"] == (
            "Disk 92 % full — over your 90 % limit (2.4 GB free) · Database 0 GB, over 0 GB"
        )
        assert monitor(entry).card()["hardware_page"] == "/config/hardware"
        org = entry.runtime_data.organization_id
        database = er.async_get(hass).async_get_entity_id(
            "sensor", "watchfor", f"{org}_ha_host_database"
        )
        assert hass.states.get(database).state == "0.0"
        # Not SQLite, in memory, or no recorder: no size, no database item.
        for url in ("postgresql://db/ha", "sqlite://"):
            recorder.db_url = url
            await settle(hass, freezer, 60)
            assert monitor(entry).reading.db_bytes is None
        recorder.db_url = f"sqlite:///{tmp_path / 'missing.db'}"
        await settle(hass, freezer, 60)
        assert monitor(entry).reading.db_bytes is None
        with patch(
            "homeassistant.components.recorder.get_instance",
            side_effect=KeyError("recorder"),
        ):
            await settle(hass, freezer, 60)
        assert monitor(entry).reading.db_bytes is None
        hass.config.components.remove("recorder")
        await settle(hass, freezer, 60)
        assert "host_database" not in monitor(entry).verdicts
        # The Supervisor not ready: unknown this time, and why.
        monkeypatch.setitem(
            sys.modules, "homeassistant.components.hassio", _supervisor(RuntimeError())
        )
        await settle(hass, freezer, 60)
        await settle(hass, freezer, 6)
        doc = last_report(home_ping)
        assert "host" not in doc
        assert doc["host_unavailable"] == "error"
        check = host_check(doc)
        assert check["status"] == "unknown"
        assert check["pending"] == "sensors_unavailable"
        assert check["summary"] == "Can't read CPU, memory and disk right now"
        monkeypatch.setitem(
            sys.modules,
            "homeassistant.components.hassio",
            _supervisor({"disk_total": 0, "disk_used": 0, "disk_free": 0}),
        )
        await settle(hass, freezer, 60)
        assert monitor(entry).unavailable == "error"


async def test_access_refused_and_failures(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """Refused: "permission"; anything else: "error"; then readings again."""
    psutil.fail = psutil.AccessDenied()
    entry = await home(hass)
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    assert doc["host_unavailable"] == "permission"
    assert host_check(doc)["summary"] == (
        "Home Assistant can't read CPU, memory and disk: access refused"
    )
    psutil.fail = OSError("boom")
    await settle(hass, freezer, 60)
    assert monitor(entry).unavailable == "error"
    psutil.fail = None
    await settle(hass, freezer, 60)
    assert monitor(entry).unavailable == ""
    assert monitor(entry).status == "ok"


async def test_no_source_then_psutil_found(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """No psutil: no check, "no_source"; System Monitor installs it: found."""
    entry = await home(hass)
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    assert doc["host_unavailable"] == "no_source"
    assert all(c["key"] != "host_resources" for c in doc["checks"])
    assert "host_resources" not in _put_keys(mock_client)
    assert monitor(entry).card()["unavailable"] == "no_source"
    assert monitor(entry).check("en") is None
    org = entry.runtime_data.organization_id
    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id("sensor", "watchfor", f"{org}_ha_host_cpu") is None
    )
    fake = FakePsutil()
    with patch("custom_components.watchfor.host._load_psutil", return_value=fake):
        for _ in range(31):
            await settle(hass, freezer, 60)
        await settle(hass, freezer, 6)
    assert monitor(entry).source == "psutil"
    assert registry.async_get_entity_id("sensor", "watchfor", f"{org}_ha_host_cpu")
    assert "host_resources" in _put_keys(mock_client)
    assert host_check(last_report(home_ping))["status"] == "ok"


async def test_switched_off_is_paused(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """Off in the options: the check stays, paused; no readings leave."""
    entry = await home(hass, options=entry_options(**{CONF_HOST: {"enabled": False}}))
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    assert "host" not in doc
    assert "host_unavailable" not in doc
    check = host_check(doc)
    assert check["status"] == "paused"
    assert check["summary"] == "Switched off in Home Assistant"
    put = mock_client.put_home_checks.await_args.args[1]
    assert next(c for c in put if c["key"] == "host_resources")["paused"] is True
    assert monitor(entry).card()["enabled"] is False
    # Off: local information only (Home health doesn't count it).
    assert entry.runtime_data.heartbeats.home.host_reported() is False


async def test_private_mode_keeps_the_host_block(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """Numbers about the machine stay; items lose their names."""
    psutil.disk_free = int(2.4 * GIB)
    options = entry_options(**{"private_mode": True, CONF_WATCHES: []})
    await home(hass, options=options)
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    assert doc["source"]["private"] is True
    assert doc["host"]["disk_free_bytes"] == int(2.4 * GIB)
    check = host_check(doc)
    assert "summary" not in check
    assert check["items"][0] == {"kind": "host_disk", "ok": False}


# ----------------------------------------------------------------- features


async def test_without_features_nothing_new_is_sent(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """An older server: no host, no check, no reasons; the card still works."""
    hass.states.async_set(FREEZER_ENTITY, "unavailable")
    entry = await home(hass, features=None)
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    assert "host" not in doc
    assert all(c["key"] != "host_resources" for c in doc["checks"])
    assert all("pending" not in c for c in doc["checks"])
    assert monitor(entry).card()["status"] == "ok"
    assert entry.runtime_data.heartbeats.home.host_reported() is False
    # A newer answer lists them: the check is registered, reasons go.
    mock_client.get_home.return_value = replace(make_home(), features=tuple(FEATURES))
    await settle(hass, freezer, 60)
    await settle(hass, freezer, 6)
    assert entry.data[CONF_HOME]["features"] == FEATURES
    assert entry.runtime_data.heartbeats.home.host_reported() is True
    assert "host_resources" in _put_keys(mock_client)
    doc = last_report(home_ping)
    assert host_check(doc)["status"] == "ok"
    # Only "check_pending" (a rolled-back server): reasons, no host.
    entry.runtime_data.heartbeats.home._heard(
        replace(make_home(), features=("check_pending", "something_new"))
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "host_resources" not in _put_keys(mock_client)
    home_channel = entry.runtime_data.heartbeats.home
    home_channel.request_refresh()
    await settle(hass, freezer, 6)
    doc = last_report(home_ping)
    assert "host" not in doc
    assert all(c["key"] != "host_resources" for c in doc["checks"])
    # The same answer again: nothing to store.
    before = dict(entry.data[CONF_HOME])
    home_channel._heard(
        replace(make_home(), features=("check_pending", "something_new"))
    )
    assert dict(entry.data[CONF_HOME]) == before
    # An answer without a list: nothing new is sent any more.
    home_channel._heard(make_home())
    assert "features" not in entry.data[CONF_HOME]
    assert home_channel.feature("check_pending") is False


async def test_every_home_answer_carries_features(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """POST /homes (versions, private), PATCH: the newest list is kept."""
    entry = await home(hass, features=None)
    with_features = replace(make_home(), features=tuple(FEATURES))
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = with_features
    mock_client.rename_home.return_value = replace(
        make_home(), features=("check_pending",)
    )
    data = {**entry.data[CONF_HOME], "sent_facts": ["0.0.1", "2020.1"]}
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HOME: data})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data[CONF_HOME]["features"] == FEATURES
    # Private mode switched: POST, then PATCH (its answer is the newest).
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "private_mode": True}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data[CONF_HOME]["features"] == ["check_pending"]
    mock_client.rename_home.side_effect = WatchForError("nope", status=500)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "private_mode": False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data[CONF_HOME]["features"] == FEATURES


def test_home_data_keeps_the_newest_list() -> None:
    """A list from the answer; none removes the one before."""
    with_list = replace(make_home(), features=("host_resources",))
    data = home_data(with_list, previous={})
    assert data["features"] == ["host_resources"]
    assert "features" not in home_data(make_home(), previous=data)
    # What 0.6 kept stays for a downgrade, its mode now "home".
    old = {"mode": "legacy", "claim": "deferred", "dropped": ["x"], "keep": 1}
    assert home_data(make_home(), previous=old)["keep"] == 1
    kept = home_data(make_home(), previous={**old, "unmerged": True})
    assert kept["mode"] == "home"
    assert kept["claim"] == "deferred"
    assert kept["dropped"] == ["x"]
    assert "unmerged" not in kept
    assert Home.from_api({"features": ["a", 3]}).features == ("a",)
    assert Home.from_api({"features": "a"}).features is None


async def test_pending_reasons_from_watches(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A watch whose sensor can't report says why; not judged yet: a first check."""
    hass.states.async_set(FREEZER_ENTITY, "unavailable")
    entry = await home(hass)
    await settle(hass, freezer, 3)
    doc = last_report(home_ping)
    reasons = {
        c["key"]: c.get("pending") for c in doc["checks"] if c["status"] == "unknown"
    }
    assert reasons
    assert all(reasons.values())
    channel = entry.runtime_data.heartbeats.home
    assert channel._not_judged_yet() == "first_check"
    entry.runtime_data.heartbeats.booted_at = datetime(2026, 1, 1, tzinfo=UTC)
    assert channel._not_judged_yet() == "starting"


async def test_a_stale_reading_is_never_sent(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """More than 10 minutes old (or from the future): left out."""
    entry = await home(hass)
    await settle(hass, freezer, 3)
    host = monitor(entry)
    now = host.reading.sampled_at
    assert host.fresh_reading(now + timedelta(seconds=600)) is not None
    assert host.fresh_reading(now + timedelta(seconds=601)) is None
    assert host.fresh_reading(now - timedelta(seconds=1)) is None
    channel = entry.runtime_data.heartbeats.home
    assert channel._host_fields(now + timedelta(hours=1)) == {}
    host.stop()
    host.stop()
    await host.async_sample()
    host.reading = None
    assert host.summary("en") == "Not read yet"
    assert host.check("en").pending == "first_check"


async def test_odd_corners(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """No install label; a database within its limit; after the unload."""
    with patch(
        "homeassistant.helpers.system_info.async_get_system_info",
        AsyncMock(side_effect=OSError("no /etc/os-release")),
    ):
        entry = await home(
            hass, options=entry_options(**{CONF_HOST: {"db_max_bytes": 10**12}})
        )
    host = monitor(entry)
    assert host.installation == ""
    host.reading = replace(host.reading, db_bytes=5)
    host._judge(host.reading, host.reading.sampled_at)
    assert host.verdicts["host_database"] == "ok"
    sensor = next(
        e
        for e in hass.data["entity_components"]["sensor"].entities
        if getattr(e, "monitor", None) is host
        and e.entity_description.key == "host_disk"
    )
    host.reading = None
    assert sensor.extra_state_attributes is None
    channel = entry.runtime_data.heartbeats.home
    await hass.config_entries.async_unload(entry.entry_id)
    before = dict(channel._latest)
    # Unloaded: a late reading changes nothing.
    channel.host_changed()
    assert channel._latest == before


async def test_unloaded_while_starting(hass: HomeAssistant) -> None:
    """Stopped before its first reading: no timer is left behind."""
    entry = make_config_entry()
    host = HostMonitor(hass, entry)
    host.stop()
    await host.async_start()
    assert host._unsub is None
    assert host.reading is None


async def test_no_home_reads_without_reporting(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """No home (Homes off for the organization): sensors and the card, nothing sent."""
    from custom_components.watchfor.api import WatchForNotFoundError  # noqa: PLC0415

    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    entry = await setup_entry(hass, make_config_entry(data=unregistered_data()))
    assert monitor(entry).status == "ok"
    assert entry.runtime_data.heartbeats.home._host_fields(datetime.now(UTC)) == {}
    assert entry.runtime_data.heartbeats.home.host_reported() is False


# ----------------------------------------------------------------- settings


async def test_settings_host_limits_and_undo(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    psutil: FakePsutil,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The card's Settings › Host: limits in %, min and GB; Undo puts back."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
        ),
    )
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/settings/get"})
    got = (await client.receive_json())["result"]["host"]
    assert got == {
        "enabled": True,
        "available": True,
        "unavailable": None,
        "cpu_pct": 90,
        "cpu_for_min": 15,
        "mem_pct": 90,
        "mem_for_min": 15,
        "disk_pct": 90,
        "disk_free_min_gb": 2,
        "db_max_gb": None,
        "db_bytes": None,
    }
    with patch.object(hass.config_entries, "async_schedule_reload"):
        await client.send_json_auto_id(
            {
                "type": "watchfor/settings/set",
                "changes": {CONF_HOST: {"cpu_pct": 80, "db_max_gb": 4}},
            }
        )
        result = (await client.receive_json())["result"]
    assert result["changed"] == [CONF_HOST]
    assert entry.options[CONF_HOST] == {"cpu_pct": 80, "db_max_bytes": 4 * GIB}
    undo = result["undo"]
    assert undo == {
        "restore_if": {
            CONF_HOST: {
                "expect": {"cpu_pct": 80, "db_max_bytes": 4 * GIB},
                "value": None,
            }
        }
    }
    assert monitor(entry).settings()["db_max_gb"] == 4
    with patch.object(hass.config_entries, "async_schedule_reload"):
        await client.send_json_auto_id(
            {"type": "watchfor/settings/set", "changes": undo}
        )
        result = (await client.receive_json())["result"]
    assert CONF_HOST not in entry.options
    assert result["skipped"] == []
    # Out of range: refused, nothing changed.
    await client.send_json_auto_id(
        {"type": "watchfor/settings/set", "changes": {CONF_HOST: {"disk_pct": 100}}}
    )
    assert (await client.receive_json())["error"]["code"] == "invalid_format"


async def test_low_free_space_names_its_minimum(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    psutil: FakePsutil,
) -> None:
    """QA 2: under the free-space minimum (below the % limit): says that limit."""
    psutil.disk_free = int(1.5 * GIB)
    entry = await home(
        hass,
        options={CONF_HOST: {"disk_pct": 99, "disk_free_min_bytes": 2 * GIB}},
    )
    await settle(hass, freezer, 3)
    assert monitor(entry).summary("en") == (
        "Disk 95 % full — under your 2 GB free minimum (1.5 GB free)"
    )


def test_cpu_from_one_sampler() -> None:
    """QA 2: busy % from the times kept between ticks; steady load, steady %."""
    times = [
        CPU_TIMES(
            user=37.0 * n, system=0, idle=63.0 * n, iowait=0, guest=0, guest_nice=0
        )
        for n in range(1, 6)
    ]
    assert {
        round(cpu_busy_pct(a, b) or 0.0, 6) for a, b in itertools.pairwise(times)
    } == {37.0}
    # Guest time is inside user already; waiting on the disk is idle.
    a = CPU_TIMES(user=10, system=0, idle=80, iowait=10, guest=5, guest_nice=0)
    b = CPU_TIMES(user=30, system=0, idle=150, iowait=20, guest=15, guest_nice=0)
    # Totals 100 → 200 (guest left out), busy 10 → 30: 20 %.
    assert cpu_busy_pct(a, b) == 20.0
    assert cpu_busy_pct(a, a) is None


def test_one_rounding_rule_with_watchfor() -> None:
    """QA 2: the value as sent (one decimal), halves up: as WatchFor shows it."""
    assert pct_text(64.46) == "65 %"  # sent 64.5, shown 65 (Math.round)
    assert pct_text(64.44) == "64 %"
    assert pct_text(0.5) == "1 %"
    assert pct_text(100.0) == "100 %"
