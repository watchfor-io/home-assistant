"""The all-clear card's extras: coming up, recently, one tip (dismissed for good)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
import shutil
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import (
    MockConfigEntry,
    MockUser,
    async_fire_time_changed,
)
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import MaintenanceWindow, Monitor
from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.extras import (
    DashboardExtras,
    automation_usage,
    extras_key,
    upcoming_maintenance,
)
from custom_components.watchfor.websocket import build_entry_payload

from .conftest import (
    NOW,
    WATCH_KEY,
    MockClient,
    entry_options,
    iso,
    make_config_entry,
    make_incident,
    make_summary,
    setup_entry,
)

BLUEPRINTS = Path(__file__).parent.parent / "blueprints" / "automation" / "watchfor"


def _window(**over: Any) -> MaintenanceWindow:
    raw = {
        "id": "mw",
        "name": "Router firmware",
        "state": "upcoming",
        "starts_at": iso(NOW + timedelta(days=2)),
        "duration_minutes": 60,
        "recurrence": "once",
        "monitor_ids": ["mon_web"],
        **over,
    }
    return MaintenanceWindow.from_api(raw)


def test_upcoming_maintenance() -> None:
    """Soonest first, only for monitors shown, within two weeks, at most five."""
    windows = [
        _window(id="later", starts_at=iso(NOW + timedelta(days=5))),
        _window(id="soon"),
        _window(id="other", monitor_ids=["mon_x"]),
        _window(id="tagged", monitor_ids=[], monitor_tags=["home-assistant"]),
        _window(id="far", starts_at=iso(NOW + timedelta(days=30))),
        _window(id="now", state="active"),
        _window(
            id="weekly",
            recurrence="weekly",
            starts_at=iso(NOW - timedelta(days=6)),
        ),
    ]
    out = upcoming_maintenance(
        windows, {"mon_web"}, {"home-assistant"}, NOW, "https://x/maintenance"
    )
    assert [w["id"] for w in out] == ["weekly", "soon", "tagged", "later"]
    assert out[1] == {
        "id": "soon",
        "name": "Router firmware",
        "starts_at": (NOW + timedelta(days=2)).isoformat(),
        "duration_minutes": 60,
        "monitor_ids": ["mon_web"],
        "url": "https://x/maintenance",
    }
    assert out[2]["monitor_ids"] == []
    many = [_window(id=f"w{i}") for i in range(8)]
    assert len(upcoming_maintenance(many, {"mon_web"}, set(), NOW, None)) == 5


def _install_flash(hass: HomeAssistant) -> None:
    """The flash blueprint where Home Assistant looks for it."""
    target = Path(hass.config.path("blueprints", "automation", "watchfor"))
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(BLUEPRINTS / "flash_lights.yaml", target / "flash_lights.yaml")


async def test_automation_usage(hass: HomeAssistant) -> None:
    """WatchFor automations: any, one that flashes lights, one that speaks.

    0.7.3: read through the automation integration's public helpers, from
    real automations.
    """
    assert automation_usage(hass, set()) == {
        "automations": False,
        "flash": False,
        "announce": False,
    }
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "id": "doorbell",
                    "triggers": [{"trigger": "event", "event_type": "doorbell"}],
                    "actions": [
                        {
                            "action": "light.turn_on",
                            "target": {"entity_id": "light.porch"},
                        }
                    ],
                },
                {
                    "id": "device",
                    "triggers": [{"trigger": "event", "event_type": "alarm"}],
                    "actions": [
                        {"action": "notify.x", "target": {"device_id": "dev1"}}
                    ],
                },
                {
                    "id": "event_only",
                    "triggers": [
                        {"trigger": "event", "event_type": "watchfor_incident"}
                    ],
                    "actions": [
                        {"action": "light.turn_on", "target": {"area_id": "hall"}}
                    ],
                },
            ]
        },
    )
    await hass.async_block_till_done()
    # The device one; never the doorbell's light, nor (0.7.3) the event alone.
    assert automation_usage(hass, {"dev1"}) == {
        "automations": True,
        "flash": False,
        "announce": False,
    }
    assert automation_usage(hass, set())["automations"] is False


async def test_automation_usage_flash_and_speak(hass: HomeAssistant) -> None:
    """Our flash blueprint flashes; a WatchFor entity's automation that speaks."""
    _install_flash(hass)
    ours = er.async_get(hass).async_get_or_create(
        "binary_sensor", DOMAIN, "payments", suggested_object_id="payments_down"
    )
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "id": "flash",
                    "use_blueprint": {
                        "path": "watchfor/flash_lights.yaml",
                        "input": {"lights": ["light.kitchen"], "severity": "any"},
                    },
                },
                {
                    "id": "speak",
                    "triggers": [
                        {"trigger": "state", "entity_id": ours.entity_id, "to": "on"}
                    ],
                    "actions": [
                        {"action": "tts.speak", "target": {"entity_id": "tts.home"}}
                    ],
                },
            ]
        },
    )
    await hass.async_block_till_done()
    assert automation_usage(hass, set()) == {
        "automations": True,
        "flash": True,
        "announce": True,
    }


async def test_memory_dismiss_resolved_usage(hass: HomeAssistant) -> None:
    """Tips stay dismissed and the last resolved incident is kept; usage is cached."""
    extras = DashboardExtras(hass, "e1")
    await extras.async_load()
    assert extras.dismissed == []
    assert extras.last_resolved is None
    assert extras.dismiss("flash_lights") is True
    assert extras.dismiss("flash_lights") is False
    extras.data["dismissed_tips"].append("made_up")
    assert extras.dismissed == ["flash_lights"]
    incident = make_incident()
    extras.resolved(incident, "https://x/incidents/101")
    last = extras.last_resolved
    assert last is not None
    assert last["id"] == 101
    assert last["title"] == incident.title
    assert last["url"] == "https://x/incidents/101"
    assert last["resolved_at"] is not None
    assert extras.usage(set())["automations"] is False
    _install_flash(hass)
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "id": "flash",
                "use_blueprint": {
                    "path": "watchfor/flash_lights.yaml",
                    "input": {"lights": ["light.kitchen"], "severity": "any"},
                },
            }
        },
    )
    await hass.async_block_till_done()
    # Cached for a minute.
    assert extras.usage(set())["automations"] is False
    extras._usage_at -= 61
    assert extras.usage(set())["automations"] is True
    # A damaged file reads as nothing.
    await extras._store.async_save([])  # type: ignore[arg-type]
    again = DashboardExtras(hass, "e1")
    await again.async_load()
    assert again.data == {}
    assert extras_key("e1") == "watchfor.e1.dashboard"


async def test_payload_extras_and_dismiss(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """The payload carries the extras; ✕ closes a tip for everyone (admins)."""
    client = await hass_ws_client(hass)
    watch = {
        "id": WATCH_KEY.removeprefix("watch_"),
        "name": "Water leak",
        "target": {"entity_id": ["binary_sensor.leak"]},
        "condition": "state_is",
        "value": "on",
    }
    hass.states.async_set("binary_sensor.leak", "off")
    entry = await setup_entry(
        hass, make_config_entry(options=entry_options(watches=[watch]))
    )
    runtime = entry.runtime_data
    payload = build_entry_payload(hass, entry)
    extras = payload["extras"]
    assert extras["last_resolved"] is None
    assert extras["tips_dismissed"] == []
    assert extras["usage"] == {"automations": False, "flash": False, "announce": False}
    # 0.7: sensor groups are gone (they needed a monitor per watch).
    assert "sensor_groups_offer" not in extras
    assert isinstance(extras["maintenance"], list)

    # An incident resolves: remembered (and kept across restarts).
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.return_value = []
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [
        Monitor.from_api({"id": "mon_web", "name": "Website", "status": "up"})
    ]
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 1, "up": 1}, incidents={}
    )
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    last = build_entry_payload(hass, entry)["extras"]["last_resolved"]
    assert last is not None
    assert last["id"] == 101
    assert last["url"].endswith("/incidents/101")

    await client.send_json_auto_id(
        {"type": "watchfor/tips/dismiss", "tip": "battery_watch"}
    )
    response = await client.receive_json()
    assert response["success"] is True
    assert build_entry_payload(hass, entry)["extras"]["tips_dismissed"] == [
        "battery_watch"
    ]
    # Again: nothing changes.
    await client.send_json_auto_id(
        {"type": "watchfor/tips/dismiss", "tip": "battery_watch"}
    )
    assert (await client.receive_json())["success"] is True
    await client.send_json_auto_id({"type": "watchfor/tips/dismiss", "tip": "nope"})
    assert (await client.receive_json())["success"] is False
    await client.send_json_auto_id(
        {"type": "watchfor/tips/dismiss", "tip": "announce", "entry_id": "nope"}
    )
    response = await client.receive_json()
    assert response["error"]["code"] == "not_found"
    # Not for people who aren't administrators.
    hass_admin_user.groups = []
    await client.send_json_auto_id({"type": "watchfor/tips/dismiss", "tip": "announce"})
    response = await client.receive_json()
    assert response["error"]["code"] == "unauthorized"

    # The entry goes: so does what it remembered.
    runtime.extras._store.async_delay_save(lambda: {"x": 1}, 0)  # type: ignore[union-attr]
    await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    fresh = DashboardExtras(hass, entry.entry_id)
    await fresh.async_load()
    assert fresh.data == {}


async def test_backups_last_success(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Backups OK: the card can say when the last backup was."""
    entry: MockConfigEntry = await setup_entry(hass, make_config_entry())
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["backups"]
    from custom_components.watchfor.watches import (  # noqa: PLC0415
        KIND_BACKUP,
        ReportItem,
        WatchResult,
    )

    runner.result = WatchResult(
        True,
        "Last successful backup 4 h ago",
        0,
        (ReportItem(kind=KIND_BACKUP, ok=True, name="Backups", since=NOW),),
    )
    runner.evaluator.last_success = NOW
    backups = next(w for w in manager.watches_payload() if w["id"] == "backups")
    assert backups["last_success_at"] == NOW.isoformat()
    # 0.7.2 QA: failed later: failing since it failed, the last success kept.
    failed = NOW + timedelta(hours=1)
    runner.result = WatchResult(
        False,
        "Automatic backup failed",
        1,
        (ReportItem(kind=KIND_BACKUP, ok=False, name="Backups", since=failed),),
    )
    backups = next(w for w in manager.watches_payload() if w["id"] == "backups")
    assert backups["last_success_at"] == NOW.isoformat()


async def test_card_follows_the_incident(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A failed check nobody confirmed isn't "down" on the dashboard either."""
    entry = await setup_entry(hass, make_config_entry())
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [
        Monitor.from_api(
            {
                "id": "mon_web",
                "name": "Website",
                "status": "down",
                "current_incident": None,
            }
        ),
        Monitor.from_api({"id": "mon_old", "name": "Old server", "status": "down"}),
    ]
    mock_client.get_summary.return_value = make_summary(
        monitors={"total": 2, "down": 2}, incidents={}
    )
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    monitors = {m["id"]: m for m in build_entry_payload(hass, entry)["monitors"]}
    assert monitors["mon_web"]["status"] == "up"
    assert monitors["mon_web"]["last_check_failed"] is True
    # A server that doesn't say: the last check, as before.
    assert monitors["mon_old"]["status"] == "down"
    assert monitors["mon_old"]["last_check_failed"] is False
