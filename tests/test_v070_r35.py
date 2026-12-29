"""0.7 review r35: rollback to 0.6.x, old monitors, removed home, retries."""

from __future__ import annotations

from datetime import UTC, datetime
import math
import sys
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_capture_events

from custom_components.watchfor.api import (
    Home,
    Incident,
    Monitor,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    WatchForServerError,
)
from custom_components.watchfor.api.client import _error_from_response
from custom_components.watchfor.const import (
    CONF_HOME,
    DOMAIN,
    EVENT_INCIDENT,
    LEGACY_DATA_KEYS,
    LEGACY_OPTION_KEYS,
    backoff,
)
from custom_components.watchfor.coordinator import without_monitors
from custom_components.watchfor.heartbeats import async_instance_tag
from custom_components.watchfor.home import (
    ISSUE_HOME_BLOCKED,
    ISSUE_UNMERGED,
    NOTICE_LEGACY,
    CheckDef,
    all_check_defs,
    install_facts,
)
from custom_components.watchfor.home_report import HostReading
from custom_components.watchfor.host import HostMonitor, HostReadError
from custom_components.watchfor.restarts import first_setup
from custom_components.watchfor.websocket import build_payload

from .conftest import (
    ORG_ID,
    MockClient,
    entry_data,
    entry_options,
    home_data,
    make_config_entry,
    make_home,
    make_incident,
    make_summary,
    monitor_payloads,
    setup_entry,
)

OLD_IDS = {"hb_alive", "hb_w"}
# 0.6.x's own entry data (sensor groups, the online monitor, a removed one).
LEGACY = {
    "heartbeats": {
        "alive": {"monitor_id": "hb_alive", "ping_url": "https://watchfor.io/p/a"},
        "watch_abc123": {"monitor_id": "hb_w", "ping_url": "https://watchfor.io/p/w"},
    },
    "removed_monitors": {"hb_old": {"standard": "Home · Old"}},
    "sensor_groups": {"hb_w": {"enabled": True}},
    "sensor_key_salt": "0123456789abcdef",
}
LEGACY_OPTIONS = {"silence_minutes": 10, "send_entity_ids": False}


def _old_monitors(tag: str, status: str) -> list[dict[str, Any]]:
    """This install's monitors per watch from 0.6 (its ``ha-…`` tag)."""
    return [
        {
            "id": "hb_alive",
            "name": "Home Assistant online",
            "type": "heartbeat",
            "status": status,
            "tags": ["home-assistant", tag],
        },
        {
            "id": "hb_w",
            "name": "Home · Freezer",
            "type": "heartbeat",
            "status": status,
            "tags": ["home-assistant", tag],
        },
    ]


def _with_old_monitors(
    mock_client: MockClient, tag: str, status: str, *, incident: bool = False
) -> None:
    """WatchFor still lists the old monitors (and maybe an incident of one)."""
    rows = monitor_payloads() + _old_monitors(tag, status)
    rows.append(
        # Another install's old monitor (another tag) is no concern of ours.
        {
            "id": "hb_other",
            "name": "Cabin online",
            "type": "heartbeat",
            "status": "up",
            "tags": ["home-assistant", "ha-0badc0de"],
        }
    )

    async def monitors(**kwargs: Any) -> list[Monitor]:
        found = [Monitor.from_api(r) for r in rows]
        if tag_wanted := kwargs.get("tag"):
            found = [m for m in found if tag_wanted in m.tags]
        if status_wanted := kwargs.get("status"):
            found = [m for m in found if m.status == status_wanted]
        return found

    mock_client.list_monitors.side_effect = monitors
    down = 3 if status == "down" else 1
    paused = 3 if status == "paused" else 1
    mock_client.get_summary.return_value = make_summary(
        monitors={
            "total": 8,
            "up": 3,
            "degraded": 0,
            "down": down,
            "paused": paused,
            "unknown": 1,
        },
        incidents={
            "firing": 2 if incident else 1,
            "firing_critical": 2 if incident else 1,
            "firing_warning": 0,
            "acknowledged": 0,
            "started_24h": 0,
        },
    )

    async def incidents(**kwargs: Any) -> list[Incident]:
        if kwargs.get("status") not in (None, "firing"):
            return []
        found = [make_incident()]
        if incident:
            found.append(
                make_incident(
                    incident_id=202, monitor_id="hb_w", monitor_name="Freezer"
                )
            )
        return found

    mock_client.list_incidents.side_effect = incidents


def _v1_entry(home: dict[str, Any] | None) -> MockConfigEntry:
    """An entry as 0.6.7 left it (1.1)."""
    data = {**entry_data(), **LEGACY}
    if home is None:
        data.pop(CONF_HOME)
    else:
        data[CONF_HOME] = home
    return MockConfigEntry(
        domain=DOMAIN,
        title="Acme Home",
        unique_id=ORG_ID,
        data=data,
        options=entry_options(**LEGACY_OPTIONS),
        version=1,
        minor_version=1,
    )


def _devices(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    return {
        ident
        for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        for (_, ident) in d.identifiers
    }


def _assert_hidden(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """No device, entity, Monitors tile, count or incident of the old ones."""
    coordinator = entry.runtime_data.coordinator
    data = coordinator.data
    # Another install's leftover is a Home Assistant's too (QA batch 2 #7).
    assert {m.id for m in coordinator.legacy} == {*OLD_IDS, "hb_other"}
    assert coordinator.own_monitor_ids >= OLD_IDS
    assert not OLD_IDS & (set(data.monitors) | set(data.problem_monitors))
    assert "hb_other" not in data.monitors
    assert not any(OLD_IDS & {ident} for ident in _devices(hass, entry))
    assert any("mon_web" in ident for ident in _devices(hass, entry))
    org = entry.runtime_data.organization_id
    for ident in _devices(hass, entry):
        assert not ident.endswith(("hb_alive", "hb_w")), ident
    payload = build_payload(hass, entry.entry_id)["entries"][0]
    tiles = {m["id"] for m in payload["monitors"]}
    assert not OLD_IDS & tiles
    assert "mon_web" in tiles
    # The organization's counts without them (8 listed, 3 a Home Assistant's).
    assert data.summary.monitors_total == 5
    assert payload["monitors_total"] == 5
    assert data.monitors_in_scope_total == 5
    assert org


# ----------------------------------------------------------------- H1 rollback


async def test_the_entry_stays_loadable_by_0_6_7(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """0.6.7 → 0.7.0 → (Homes 404) → back to 0.6.7: everything 0.6.7 reads.

    The major stays 1 and nothing 0.6.7 keeps is removed or changed: its
    heartbeats, sensor groups and salt, the home's mode and claim, and its
    options. 0.7 reads none of them.
    """
    tag = await async_instance_tag(hass)
    _with_old_monitors(mock_client, tag, "down")
    mock_client.create_home.side_effect = WatchForNotFoundError("nf", status=404)
    home = {"mode": "legacy", "claim": "deferred", "registered": []}
    entry = await setup_entry(hass, _v1_entry(home))
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, 2)
    for key in LEGACY_DATA_KEYS:
        assert entry.data[key] == LEGACY[key]
    for key in LEGACY_OPTION_KEYS:
        assert entry.options[key] == LEGACY_OPTIONS[key]
    assert entry.data[CONF_HOME]["mode"] == "legacy"
    assert entry.data[CONF_HOME]["claim"] == "deferred"
    # 0.7 never pinged, paused or deleted an old monitor.
    assert {c.args[1] for c in mock_send_ping.await_args_list} <= {""}
    mock_client.delete_monitor.assert_not_called()
    mock_client.pause_monitor.assert_not_called()
    # 0.6.7's own loader (1.1, no async_migrate_entry): Home Assistant takes
    # a 1.2 entry as it is (the same major, config_entries.async_migrate).
    assert await hass.config_entries.async_unload(entry.entry_id)
    import custom_components.watchfor as integration  # noqa: PLC0415

    monkeypatch.delattr(integration, "async_migrate_entry")
    monkeypatch.setattr(
        "custom_components.watchfor.config_flow.WatchForConfigFlow.MINOR_VERSION", 1
    )
    assert await entry.async_migrate(hass) is True
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, 2)


async def test_diagnostics_hide_the_0_6_salt(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """The sensor groups' salt, kept for a downgrade, is never shown."""
    from custom_components.watchfor.diagnostics import (  # noqa: PLC0415
        async_get_config_entry_diagnostics,
    )

    entry = await setup_entry(hass, _v1_entry(home_data()))
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["entry"]["data"]["sensor_key_salt"] == "**REDACTED**"


# --------------------------------------------- H2 old monitors never shown


async def test_old_monitors_never_become_devices_on_404(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Homes not available (404): the 0.6 monitors stay in WatchFor, unseen."""
    tag = await async_instance_tag(hass)
    _with_old_monitors(mock_client, tag, "down", incident=True)
    created = async_capture_events(hass, dr.EVENT_DEVICE_REGISTRY_UPDATED)
    events = async_capture_events(hass, EVENT_INCIDENT)
    mock_client.create_home.side_effect = WatchForNotFoundError("nf", status=404)
    entry = await setup_entry(hass, _v1_entry(None))
    assert entry.runtime_data.heartbeats.home.unavailable
    _assert_hidden(hass, entry)
    # Never a device, not even for a moment before the first POST.
    registry = dr.async_get(hass)
    for event in created:
        device = registry.async_get(event.data["device_id"])
        if device is not None:
            assert not any(
                i[1].endswith(("hb_alive", "hb_w")) for i in device.identifiers
            )
    data = entry.runtime_data.coordinator.data
    # Down: neither in the counts nor an incident or an event.
    assert data.summary.monitors_down == 1
    assert data.summary.incidents_firing == 1
    assert data.summary.incidents_firing_critical == 1
    assert 202 not in data.incidents
    assert 101 in data.incidents
    # A new incident of an old monitor at the next full read: no event.
    coordinator = entry.runtime_data.coordinator
    coordinator._last_full = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert not [e for e in events if e.data["incident_id"] == 202]
    # Between full reads the counts stay without them.
    await coordinator.async_refresh()
    assert coordinator.data.summary.monitors_total == 5
    assert coordinator.data.summary.incidents_firing == 1


async def test_old_monitors_hidden_while_paused(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Waiting for a slot: WatchFor paused the old monitors; still unseen."""
    tag = await async_instance_tag(hass)
    _with_old_monitors(mock_client, tag, "paused")
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        state="waiting_for_slot", legacy_paused=2, created=True
    )
    entry = await setup_entry(hass, _v1_entry(None))
    _assert_hidden(hass, entry)
    assert entry.runtime_data.coordinator.data.summary.monitors_paused == 1


async def test_old_monitors_hidden_with_a_home(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """An active home, the old monitors not removed yet (still listed)."""
    tag = await async_instance_tag(hass)
    _with_old_monitors(mock_client, tag, "up")
    entry = await setup_entry(hass, _v1_entry(home_data()))
    _assert_hidden(hass, entry)
    assert entry.runtime_data.coordinator.data.summary.monitors_up == 0


async def test_without_monitors_counts() -> None:
    """Each status is taken from its own count, never below 0."""
    summary = make_summary()
    assert without_monitors(summary, ()) is summary
    rows = [
        {"id": f"m{n}", "type": "heartbeat", "status": status}
        for n, status in enumerate(("up", "degraded", "down", "paused", "unknown"))
    ]
    less = without_monitors(summary, [Monitor.from_api(r) for r in rows * 2])
    assert less.monitors_total == 0
    assert less.monitors_up == 0
    assert less.monitors_degraded == 0
    assert less.monitors_down == 0
    assert less.monitors_paused == 0
    assert less.monitors_unknown == 0


# --------------------------------------------------- M1 removed home, restart


async def test_removed_home_after_restart(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Removed in WatchFor, then a restart: Repairs still offers it, the card too."""
    data = entry_data()
    data[CONF_HOME] = {"removed": True, "registered": ["devices_offline"]}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Acme Home",
        unique_id=ORG_ID,
        data=data,
        options=entry_options(),
        version=1,
        minor_version=2,
    )
    await setup_entry(hass, entry)
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"{ISSUE_UNMERGED}_{entry.entry_id}"
    )
    assert issue is not None
    # Its words name the organization: never stored, never in diagnostics.
    assert not issue.is_persistent
    assert issue.is_fixable
    assert build_payload(hass, entry.entry_id)["entries"][0]["home_removed"] is True
    mock_client.create_home.assert_not_awaited()


async def test_removed_home_reads_as_gone_to_0_6(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """After a downgrade 0.6.x reads the removed home as its own "unmerged"."""
    entry = await setup_entry(hass, _v1_entry(home_data()))
    home = entry.runtime_data.heartbeats.home
    assert build_payload(hass, entry.entry_id)["entries"][0]["home_removed"] is False
    home._home_gone()
    await hass.async_block_till_done()
    kept = entry.data[CONF_HOME]
    assert kept["removed"] is True
    assert kept["unmerged"] is True
    assert kept["mode"] == "legacy"
    assert home.removed
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"{ISSUE_UNMERGED}_{entry.entry_id}"
    )
    assert issue is not None
    assert not issue.is_persistent


# ------------------------------------------------ M2 the upgrade re-POST


async def test_upgrade_repost_is_tried_again(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """0.6.7's home, the versions POST fails: again from the minute tick.

    1 minute, then doubling (up to 15), until it got through; never again
    after that.
    """
    home = {
        **home_data(state="waiting_for_slot"),
        "mode": "legacy",
        "claim": "deferred",
        "sent_facts": ["0.6.7", "2026.12.2"],
    }
    mock_client.create_home.side_effect = WatchForServerError("boom", status=503)
    clock = [1000.0]
    with patch(
        "custom_components.watchfor.home.time.monotonic", side_effect=lambda: clock[0]
    ):
        entry = await setup_entry(hass, _v1_entry(home))
        manager = entry.runtime_data.heartbeats
        assert mock_client.create_home.await_count == 1
        assert manager.home._facts_retry_at == 1060.0

        async def tick(at: float) -> None:
            clock[0] = at
            manager.home.tick()
            await hass.async_block_till_done(wait_background_tasks=True)

        await tick(1059.0)
        assert mock_client.create_home.await_count == 1
        await tick(1060.0)
        assert mock_client.create_home.await_count == 2
        assert manager.home._facts_retry_at == 1180.0
        mock_client.create_home.side_effect = None
        mock_client.create_home.return_value = make_home(state="waiting_for_slot")
        await tick(1180.0)
        assert mock_client.create_home.await_count == 3
        assert entry.data[CONF_HOME]["sent_facts"] == install_facts()
        assert manager.home._facts_retry_at is None
        await tick(5000.0)
        assert mock_client.create_home.await_count == 3


@pytest.mark.parametrize(
    ("error", "wait"),
    [
        (WatchForNotFoundError("no homes", status=404), 86400.0),
        (WatchForForbiddenError("not yours", status=403), 86400.0),
        (WatchForRateLimitError("busy", status=429, retry_after=120.0), 120.0),
        (WatchForRateLimitError("busy", status=429, retry_after=None), 60.0),
    ],
)
async def test_upgrade_repost_refused_follows_the_daily_rhythm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    error: Exception,
    wait: float,
) -> None:
    """A clear answer isn't hammered: 403/404 once a day, 429 when told."""
    home = {
        **home_data(state="active"),
        "mode": "home",
        "sent_facts": ["0.6.7", "2026.12.2"],
    }
    mock_client.create_home.side_effect = error
    with patch("custom_components.watchfor.home.time.monotonic", return_value=1000.0):
        entry = await setup_entry(hass, _v1_entry(home))
        manager = entry.runtime_data.heartbeats
        assert mock_client.create_home.await_count == 1
        assert manager.home._facts_retry_at == 1000.0 + wait
        assert manager.home._facts_backoff == 0.0


def test_backoff() -> None:
    """The first wait, then doubling up to the most."""
    assert backoff(0, 60, 900) == 60
    assert backoff(60, 60, 900) == 120
    assert backoff(600, 60, 900) == 900


# -------------------------------------------- M5 unexpected restarts, retry


async def test_unclean_stop_then_setup_retry_after_start(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_storage: dict[str, Any],
) -> None:
    """The last stop wasn't clean; setup runs once Home Assistant is running.

    A setup that retried (no internet yet after a power cut) is still the
    first one since the start: the restart counts.
    """
    entry = make_config_entry()
    key = f"watchfor.{entry.entry_id}.restarts"
    earlier = dt_util.utcnow().isoformat()
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"clean": False, "unclean": [earlier]},
    }
    await setup_entry(hass, entry)
    tracker = entry.runtime_data.heartbeats.restarts
    assert len(tracker.unclean) == 2


async def test_only_the_first_setup_counts(hass: HomeAssistant) -> None:
    """Per entry, in this process: a reload never counts."""
    assert first_setup(hass, "a") is True
    assert first_setup(hass, "a") is False
    assert first_setup(hass, "b") is True


# ------------------------------------------------------------ L1–L6


def test_a_403_page_is_never_the_reason() -> None:
    """Only WatchFor's own JSON message; an HTML page or proxy text is not."""
    page = _error_from_response(403, "<html><b>Access denied</b> by proxy</html>", None)
    assert isinstance(page, WatchForForbiddenError)
    assert page.message == "HTTP 403"
    empty = _error_from_response(403, "", None)
    assert empty.message == "HTTP 403"
    other = _error_from_response(403, '{"error": "nope"}', None)
    assert other.message == "HTTP 403"
    own = _error_from_response(
        403, '{"error": {"code": "forbidden", "message": "Homes are off"}}', None
    )
    assert own.message == "Homes are off"


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize(
    "field",
    [
        "cpu_pct",
        "mem_pct",
        "disk_pct",
        "disk_free_bytes",
        "disk_total_bytes",
        "mem_used_bytes",
        "mem_total_bytes",
        "db_bytes",
    ],
)
def test_a_reading_that_is_not_a_number_is_not_sent(field: str, bad: float) -> None:
    """NaN or infinity anywhere: no ``host`` (never invalid JSON)."""
    values: dict[str, Any] = {
        "cpu_pct": 10.0,
        "mem_pct": 20.0,
        "disk_pct": 30.0,
        "disk_free_bytes": 10,
        "disk_total_bytes": 100,
        "mem_used_bytes": 10,
        "mem_total_bytes": 100,
        "db_bytes": 5,
        "source": "psutil",
        "sampled_at": datetime(2026, 12, 19, tzinfo=UTC),
    }
    assert HostReading(**values).as_dict() is not None
    values[field] = bad
    assert HostReading(**values).as_dict() is None


@pytest.mark.parametrize("field", ["disk_total", "disk_used", "disk_free"])
async def test_supervisor_numbers_that_are_not_numbers(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    """The Supervisor's NaN or infinity: a failed read, never a reading."""
    from types import ModuleType  # noqa: PLC0415

    info: dict[str, Any] = {"disk_total": 31.0, "disk_used": 28.6, "disk_free": 2.4}
    info[field] = "nan" if field != "disk_free" else math.inf
    module = ModuleType("homeassistant.components.hassio")
    module.get_host_info = lambda _: info  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "homeassistant.components.hassio", module)
    host = HostMonitor(hass, MockConfigEntry(domain=DOMAIN))
    with pytest.raises(HostReadError):
        host._supervisor_disk()


async def test_removing_the_entry_clears_its_notes(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """The blocked note and the old-monitors notification go with the entry."""
    entry = await setup_entry(hass, make_config_entry())
    blocked = f"{ISSUE_HOME_BLOCKED}_{entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        blocked,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_HOME_BLOCKED,
    )
    notice = NOTICE_LEGACY.format(entry.entry_id)
    persistent_notification.async_create(hass, "Replaced", notification_id=notice)
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, blocked) is None
    assert notice not in persistent_notification._async_get_or_create_notifications(
        hass
    )


def test_features_and_counts_are_bounded() -> None:
    """Up to 32 well-formed feature names (once each) and counts to 10,000."""
    names = [f"feature_{n}" for n in range(40)]
    home = Home.from_api(
        {
            "id": "h",
            "features": [
                "Host-Resources",
                "x" * 41,
                "",
                7,
                "host_resources",
                "host_resources",
                *names,
            ],
            "legacy_removed": 10**9,
            "legacy_paused": -4,
        }
    )
    assert home.features is not None
    assert len(home.features) == 32
    assert home.features[0] == "host_resources"
    assert home.features[1:] == tuple(names[:31])
    assert home.legacy_removed == 10_000
    assert home.legacy_paused == 0


async def test_the_host_check_comes_after_the_watches(hass: HomeAssistant) -> None:
    """Over the 64-check limit a person's watch is never the one left out."""
    extra = [CheckDef("host_resources", "system", "Host", "preset")]
    defs = all_check_defs(hass, entry_options(), extra)
    assert defs[-1].key == "host_resources"
    keys = [d.key for d in defs]
    watches = [d for d in defs if d.origin == "watch"]
    assert watches
    assert all(keys.index(d.key) < len(keys) - 1 for d in watches)
