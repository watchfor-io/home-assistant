"""0.7: Assist changes only what this home shows.

QA on stage: "Assist may make changes" acknowledged another home's critical
Water leak, and maintenance answered "started" over 0 monitors without
covering the home. The tools that change something act only on this home's
incidents and the monitors shown here, and never start over nothing.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.models import User
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import llm as watchfor_llm
from custom_components.watchfor.api import WatchForNotFoundError
from custom_components.watchfor.heartbeats import async_instance_tag

from .conftest import (
    HOME_MONITOR,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_llm import allow_changes, run
from .test_v070_other_homes import OPEN, start
from .test_v070_r35 import _v1_entry, _with_old_monitors


def acknowledge(**args: Any) -> dict[str, Any]:
    return {"confirmed": True, **args}


async def test_another_homes_incident_is_never_acknowledged(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_admin_user: User,
) -> None:
    """Another home's Water leak, by its id: answered, never sent to WatchFor."""
    entry = await start(hass, mock_client, freezer, OPEN)
    allow_changes(hass, entry)
    tool = watchfor_llm.AcknowledgeTool()
    data = entry.runtime_data.coordinator.data
    assert {i.id for i in data.other_incidents} == {202, 203}
    for other in (202, 203):
        result = await run(hass, tool, acknowledge(incident_id=other), hass_admin_user)
        assert result.error is True
        assert result.data == {"done": False, "error": watchfor_llm.NOT_THIS_HOME}
    # Without an id: only this home's and the shown monitors' incidents count.
    result = await run(hass, tool, acknowledge(), hass_admin_user)
    assert sorted(result.data["incident_ids"]) == [201, 204]
    mock_client.acknowledge_incident.assert_not_called()
    # This home's own incident is acknowledged.
    result = await run(hass, tool, acknowledge(incident_id=201), hass_admin_user)
    mock_client.acknowledge_incident.assert_awaited_once_with(201)


async def test_an_acknowledged_incident_is_said_so(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_admin_user: User,
) -> None:
    """This home's incident, already acknowledged: no call, an honest note."""
    acknowledged = [i for i in OPEN if i.id != 201]
    acknowledged.append(
        type(OPEN[0]).from_api(
            {
                "id": 205,
                "status": "acknowledged",
                "monitor": {"id": HOME_MONITOR, "name": "Maple Street"},
                "rule": {"name": "Smoke"},
            }
        )
    )
    entry = await start(hass, mock_client, freezer, acknowledged)
    allow_changes(hass, entry)
    result = await run(
        hass,
        watchfor_llm.AcknowledgeTool(),
        acknowledge(incident_id=205),
        hass_admin_user,
    )
    assert result.error is False
    assert result.data == {
        "done": False,
        "note": "Incident 205 is already acknowledged.",
    }
    mock_client.acknowledge_incident.assert_not_called()


async def test_an_old_monitors_incident_is_never_acknowledged(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_admin_user: User,
) -> None:
    """This install's old per-watch monitors: never acted on (WatchFor's own)."""
    tag = await async_instance_tag(hass)
    _with_old_monitors(mock_client, tag, "down", incident=True)
    entry = await setup_entry(hass, _v1_entry(entry_data()["home"]))
    allow_changes(hass, entry)
    coordinator = entry.runtime_data.coordinator
    assert [i.id for i in coordinator.legacy_incidents] == [202]
    result = await run(
        hass,
        watchfor_llm.AcknowledgeTool(),
        acknowledge(incident_id=202),
        hass_admin_user,
    )
    assert result.data == {"done": False, "error": watchfor_llm.NOT_THIS_HOME}
    mock_client.acknowledge_incident.assert_not_called()
    # Maintenance never covers them either.
    result = await run(
        hass,
        watchfor_llm.MaintenanceTool(),
        {"minutes": 10, "confirmed": True},
        hass_admin_user,
    )
    ids = mock_client.create_maintenance_window.await_args.kwargs["monitor_ids"]
    assert ids[0] == HOME_MONITOR
    assert not {"hb_alive", "hb_w"} & set(ids)
    assert result.data["started"][0]["home_covered"] is True


async def test_maintenance_covers_this_home_never_another(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_admin_user: User,
) -> None:
    """The home's monitor, its outside checks and the shown monitors only."""
    entry = await start(hass, mock_client, freezer, OPEN)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "outside_monitors": ["mon_outside"]}
    )
    allow_changes(hass, entry)
    tool = watchfor_llm.MaintenanceTool()
    result = await run(hass, tool, {"minutes": 15, "confirmed": True}, hass_admin_user)
    ids = mock_client.create_maintenance_window.await_args.kwargs["monitor_ids"]
    assert ids[:2] == [HOME_MONITOR, "mon_outside"]
    assert "mon_api" in ids
    # Another home's monitors (listed by the server or not) are never in it.
    assert not {"mon_other", "mon_third", "mon_fine", "mon_fifth"} & set(ids)
    assert len(ids) == len(set(ids))
    assert result.data["started"][0]["monitors"] == len(ids)
    assert result.data["started"][0]["home_covered"] is True

    # A "this home only" connection: the home alone (WatchFor refuses others).
    entry.runtime_data.heartbeats.home_only = True
    await run(hass, tool, {"minutes": 15, "confirmed": True}, hass_admin_user)
    assert mock_client.create_maintenance_window.await_args.kwargs["monitor_ids"] == [
        HOME_MONITOR
    ]


async def test_maintenance_over_nothing_is_never_started(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_admin_user: User,
) -> None:
    """No home in WatchFor and no monitors shown: said so, nothing asked or sent."""
    mock_client.create_home.side_effect = WatchForNotFoundError("nf", status=404)
    data = entry_data()
    data.pop("home")
    entry = await setup_entry(
        hass,
        make_config_entry(data=data, options=entry_options(show_monitors=False)),
    )
    allow_changes(hass, entry)
    for confirmed in (False, True):
        result = await run(
            hass,
            watchfor_llm.MaintenanceTool(),
            {"minutes": 30, "confirmed": confirmed},
            hass_admin_user,
        )
        assert result.error is True
        assert result.data == {"done": False, "error": watchfor_llm.NOTHING_TO_SILENCE}
    mock_client.create_maintenance_window.assert_not_called()


async def test_maintenance_without_a_registered_home_says_so(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_admin_user: User,
    init_integration: MockConfigEntry,
) -> None:
    """Monitors shown but no home yet: started, and it says the home isn't in it."""
    allow_changes(hass, init_integration)
    init_integration.runtime_data.heartbeats.home._set_data(monitor_id="")
    result = await run(
        hass,
        watchfor_llm.MaintenanceTool(),
        {"minutes": 30, "confirmed": True},
        hass_admin_user,
    )
    assert result.data["started"][0]["home_covered"] is False
    assert (
        HOME_MONITOR
        not in (mock_client.create_maintenance_window.await_args.kwargs["monitor_ids"])
    )


async def test_a_just_opened_incident_is_read_once_before_refusing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_admin_user: User,
) -> None:
    """Not in the last poll: one fresh read of this home's incidents.

    Found there (opened a moment ago): acknowledged. Still not there:
    refused, never sent to WatchFor.
    """
    from custom_components.watchfor.api import Incident  # noqa: PLC0415

    from .conftest import incident_payload  # noqa: PLC0415

    entry = await start(hass, mock_client, freezer, [OPEN[0]])
    allow_changes(hass, entry)
    tool = watchfor_llm.AcknowledgeTool()
    fresh = Incident.from_api(
        {**incident_payload(209, monitor_id=HOME_MONITOR), "rule": {"name": "Smoke"}}
    )
    seen = Incident.from_api(
        {
            **incident_payload(210, "acknowledged", HOME_MONITOR),
            "rule": {"name": "Gas"},
        }
    )
    reads: list[dict[str, Any]] = []

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        reads.append(kwargs)
        if kwargs.get("monitor_id") == HOME_MONITOR:
            return [i for i in (OPEN[0], fresh, seen) if i.status == kwargs["status"]]
        return [OPEN[0]]

    mock_client.list_incidents.side_effect = list_incidents
    result = await run(
        hass, tool, acknowledge(incident_id=209, confirmed=True), hass_admin_user
    )
    assert result.error is not True
    assert reads[0] == {
        "monitor_id": HOME_MONITOR,
        "status": "firing",
        "max_items": 1000,
    }
    mock_client.acknowledge_incident.assert_awaited_once_with(209)
    # Acknowledged a moment ago in WatchFor: said so, no call.
    result = await run(hass, tool, acknowledge(incident_id=210), hass_admin_user)
    assert result.data == {
        "done": False,
        "note": "Incident 210 is already acknowledged.",
    }
    # Still absent after the fresh read: refused.
    reads.clear()
    result = await run(hass, tool, acknowledge(incident_id=999), hass_admin_user)
    assert result.error is True
    assert result.data == {"done": False, "error": watchfor_llm.NOT_THIS_HOME}
    assert reads[0] == {
        "monitor_id": HOME_MONITOR,
        "status": "firing",
        "max_items": 1000,
    }
    mock_client.acknowledge_incident.assert_awaited_once_with(209)
