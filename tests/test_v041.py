"""0.4.1: the online watch works on every plan (#17)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
import pytest

from custom_components.watchfor.api import Plan, WatchForError
from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.heartbeats import (
    INTERVAL_FALLBACK_SECONDS,
    alive_detect_seconds,
    alive_grace,
    alive_period,
    async_create_heartbeat,
    interval_floor,
)

from .conftest import (
    HEARTBEATS,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    make_plan,
    setup_entry,
)

REFUSED = "Check interval must be at least 3 min for heartbeat monitors on your plan. Got 1 min."


def test_plan_heartbeat_minimum() -> None:
    """The heartbeat minimum: its own when given, else the plan's, else none."""
    assert (
        make_plan(
            min_interval_seconds_by_type={"heartbeat": 180, "http": 300},
            min_interval_seconds=300,
        ).heartbeat_min_seconds
        == 180
    )
    assert (
        make_plan(
            min_interval_seconds_by_type={"http": 300}, min_interval_seconds=180
        ).heartbeat_min_seconds
        == 180
    )
    assert make_plan().heartbeat_min_seconds is None
    assert make_plan(min_interval_seconds=True).heartbeat_min_seconds is None
    assert (
        make_plan(
            min_interval_seconds_by_type=[1], min_interval_seconds=0
        ).heartbeat_min_seconds
        is None
    )
    assert Plan.from_api({}).heartbeat_min_seconds is None


def test_period_grace_and_detection() -> None:
    """The silence you chose still holds; a long plan minimum lengthens it."""
    assert alive_period(None) == 60
    assert alive_period(30) == 60
    assert alive_period(180) == 180
    assert (alive_grace(5, 60), alive_detect_seconds(5, 60)) == (240, 300)
    assert (alive_grace(5, 180), alive_detect_seconds(5, 180)) == (120, 300)
    assert (alive_grace(2, 180), alive_detect_seconds(2, 180)) == (60, 240)
    assert (alive_grace(1, 300), alive_detect_seconds(1, 300)) == (60, 360)


@pytest.mark.parametrize(
    ("message", "status", "floor"),
    [
        (REFUSED, 400, 180),
        (
            "Check interval must be at least 1 h 30 min for heartbeat monitors.",
            422,
            5400,
        ),
        ("Check interval must be at least 1 min 30 s for heartbeat monitors.", 400, 90),
        ("The interval is too short for your plan.", 400, INTERVAL_FALLBACK_SECONDS),
        ("at least 0 s", 400, None),
        ("Name is required", 400, None),
        (REFUSED, 500, None),
        (REFUSED, None, None),
    ],
)
def test_interval_floor(message: str, status: int | None, floor: int | None) -> None:
    """The plan's minimum, read from WatchFor's refusal."""
    assert interval_floor(WatchForError(message, status=status)) == floor


def _created_periods(mock_client: MockClient) -> list[Any]:
    return [
        c.kwargs["period_seconds"] for c in mock_client.create_heartbeat.await_args_list
    ]


async def test_free_plan_creates_the_online_monitor(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Free (heartbeats every 3 min at most): created with 180 s, grace keeps 5 min."""
    mock_client.get_plan.return_value = make_plan(min_interval_seconds=180)
    heartbeats = {k: v for k, v in HEARTBEATS.items() if k != "alive"}
    entry = make_config_entry(
        data=entry_data(heartbeats=heartbeats), options=entry_options()
    )
    entry.add_to_hass(hass)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"heartbeat_failed_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="heartbeat_failed",
        translation_placeholders={"organization": "x", "error": REFUSED},
    )
    await setup_entry(hass, entry)
    call = next(
        c
        for c in mock_client.create_heartbeat.await_args_list
        if c.kwargs["period_seconds"]
    )
    assert (call.kwargs["period_seconds"], call.kwargs["grace_seconds"]) == (180, 120)
    assert entry.data["heartbeats"]["alive"]["period"] == "180"
    # Fixed: the repair goes away.
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, f"heartbeat_failed_{entry.entry_id}")
        is None
    )
    # The card and Configure show the real detection time: 3 min + 2 min.
    watch = next(
        w for w in entry.runtime_data.heartbeats.watches_payload() if w["id"] == "alive"
    )
    assert watch["alert_after_s"] == 300
    # Already right for this plan: no write.
    mock_client.update_monitor.reset_mock()
    entry.runtime_data.heartbeats._plan_changed()
    await hass.async_block_till_done()
    mock_client.update_monitor.assert_not_awaited()


async def test_refusal_is_retried_once_with_the_plans_minimum(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Without the plan's minimum, WatchFor's refusal says it; one retry, never a loop."""
    created: list[int] = []

    async def create(name: str, **kwargs: Any) -> Any:
        created.append(kwargs["period_seconds"])
        if kwargs["period_seconds"] < 180:
            raise WatchForError(REFUSED, status=400)
        return await mock_client.create_monitor({"name": name, "type": "heartbeat"})

    mock_client.create_heartbeat.side_effect = create
    ref = await async_create_heartbeat(hass, mock_client, entry_options(), key="alive")  # type: ignore[arg-type]
    assert created == [60, 180]
    assert ref["period"] == "180"

    # The minimum unknown: 300 s; still refused: given up (no loop).
    created.clear()

    async def vague(name: str, **kwargs: Any) -> Any:
        created.append(kwargs["period_seconds"])
        raise WatchForError("The interval is too short.", status=400)

    mock_client.create_heartbeat.side_effect = vague
    with pytest.raises(WatchForError):
        await async_create_heartbeat(hass, mock_client, entry_options(), key="alive")  # type: ignore[arg-type]
    assert created == [60, 300]
    # Other refusals, and other watches, are not retried.
    created.clear()
    with pytest.raises(WatchForError):
        await async_create_heartbeat(hass, mock_client, entry_options(), key="backups")  # type: ignore[arg-type]
    assert created == [600]


async def test_plan_changes_refit_the_online_monitor(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Upgrade back to 60 s, downgrade up to the minimum: one write when it differs."""
    heartbeats = {k: dict(v) for k, v in HEARTBEATS.items()}
    heartbeats["alive"]["period"] = "180"
    mock_client.get_plan.return_value = make_plan(min_interval_seconds=60)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=heartbeats), options=entry_options()
        ),
    )
    await hass.async_block_till_done()
    # Upgraded (Free → Pro): back to a minute, grace keeps 5 min.
    body = mock_client.update_monitor.await_args.args[1]
    assert mock_client.update_monitor.await_args.args[0] == "hb_alive"
    assert (body["config"]["periodSeconds"], body["config"]["graceSeconds"]) == (
        60,
        240,
    )
    assert entry.data["heartbeats"]["alive"]["period"] == "60"
    manager = entry.runtime_data.heartbeats
    assert manager.alive_period_now() == 60
    hass.config_entries.async_update_entry(
        entry,
        data={
            **entry.data,
            "heartbeats": {
                **entry.data["heartbeats"],
                "alive": {**entry.data["heartbeats"]["alive"], "period": "x"},
            },
        },
    )
    assert manager.alive_period_now() == 60

    # Downgraded (Pro → Free), read at the next plan refresh: up to 3 min.
    mock_client.update_monitor.reset_mock()
    entry.runtime_data.coordinator.plan = make_plan(min_interval_seconds=180)
    manager._plan_changed()
    await hass.async_block_till_done()
    body = mock_client.update_monitor.await_args.args[1]
    assert body["config"]["periodSeconds"] == 180
    assert entry.data["heartbeats"]["alive"]["period"] == "180"

    # A failed write is not retried on every poll.
    mock_client.update_monitor.reset_mock()
    mock_client.update_monitor.side_effect = WatchForError("down", status=503)
    entry.runtime_data.coordinator.plan = make_plan(min_interval_seconds=60)
    manager._plan_changed()
    await hass.async_block_till_done()
    manager._plan_changed()
    await hass.async_block_till_done()
    assert mock_client.update_monitor.await_count == 1
    assert entry.data["heartbeats"]["alive"]["period"] == "180"

    # The plan says a minute, WatchFor still wants 3 min: kept, and not asked
    # again on every poll.
    manager._reconcile_failed = None
    calls: list[int] = []

    async def strict(monitor_id: str, body: dict[str, Any]) -> Any:
        calls.append(body["config"]["periodSeconds"])
        if body["config"]["periodSeconds"] < 180:
            raise WatchForError(REFUSED, status=400)
        return await mock_client.get_monitor(monitor_id)

    mock_client.update_monitor.side_effect = strict
    manager._plan_changed()
    await hass.async_block_till_done()
    manager._plan_changed()
    await hass.async_block_till_done()
    assert calls == [60, 180]
    assert entry.data["heartbeats"]["alive"]["period"] == "180"

    # Without a plan (no access) nothing is guessed.
    mock_client.update_monitor.reset_mock()
    manager._reconcile_failed = None
    entry.runtime_data.coordinator.plan = None
    manager._plan_changed()
    await hass.async_block_till_done()
    mock_client.update_monitor.assert_not_awaited()


async def test_configure_shows_the_detection_time(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Advanced settings say after how long WatchFor alerts."""
    heartbeats = {k: dict(v) for k, v in HEARTBEATS.items()}
    heartbeats["alive"]["period"] = "180"
    mock_client.get_plan.return_value = make_plan(min_interval_seconds=180)
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats=heartbeats),
            options=entry_options(silence_minutes=2),
        ),
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "advanced"}
    )
    assert result["description_placeholders"] == {"alive_detect": "4", "home_note": ""}
