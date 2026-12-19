"""0.7: other homes in the organization are not this one's.

An organization with several homes (an agency, a family, several houses):
this Home Assistant shows its own home and the organization's regular
monitors. Another home's monitors and incidents are left out of the card,
the sensors, Assist and the events (so the logbook too); one quiet line says
how many other homes have a problem.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor import llm as watchfor_llm
from custom_components.watchfor.api import (
    Home,
    Incident,
    Monitor,
    WatchForAuthenticationError,
    WatchForConnectionError,
    WatchForForbiddenError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import DOMAIN, EVENT_INCIDENT
from custom_components.watchfor.other_homes import (
    HOMES_REFUSED_RETRY,
    OtherHomes,
    is_other_home,
    other_homes_from,
    other_homes_line,
)
from custom_components.watchfor.websocket import home_health_only

from .conftest import (
    HOME_ID,
    HOME_MONITOR,
    MockClient,
    entry_data,
    entry_options,
    incident_payload,
    make_config_entry,
    make_monitors,
    make_summary,
    setup_entry,
)

# One mode: every install is a home (conftest's); the others are the organization's.
OWN = {"id": HOME_ID, "monitor_id": HOME_MONITOR}
QUIET = entry_options(
    presets={
        "alive": False,
        "backups": False,
        "device_health": False,
        "system_health": False,
    },
    watches=[],
)


def home(home_id: str, monitor_id: str, **extra: Any) -> Home:
    """A home as ``GET /homes`` lists it."""
    return Home.from_api(
        {"id": home_id, "monitor_id": monitor_id, "name": home_id, **extra}
    )


def incident(incident_id: int, monitor_id: str, name: str, rule: str, **extra: Any):
    """An open incident on a monitor."""
    raw = incident_payload(incident_id, monitor_id=monitor_id, monitor_name=name)
    return Incident.from_api({**raw, "rule": {"name": rule}, **extra})


HOMES = [
    home(HOME_ID, HOME_MONITOR, status="up", problems_count=1),
    # Another home with a check failing, one unreachable, one fine.
    home("home-2", "mon_other", status="up", problems_count=2),
    home("home-3", "mon_third", status="down", problems_count=0),
    home("home-4", "mon_fine", status="up", problems_count=0),
]
OPEN = [
    incident(201, HOME_MONITOR, "Maple Street", "Water leak"),
    incident(202, "mon_other", "Test Home", "Freezer too warm"),
    incident(203, "mon_other", "Test Home", "Water leak", status="acknowledged"),
    incident(204, "mon_api", "API", "Status code"),
]


async def poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Let one poll interval pass."""
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def start(
    hass: HomeAssistant,
    mock_client: MockClient,
    freezer: FrozenDateTimeFactory,
    incidents: list[Incident],
) -> MockConfigEntry:
    """Two homes (and more) in one organization; this entry is conftest's home.

    The clock stays real: the websocket client's token is from now.
    """
    listed = list(incidents)

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        if monitor_id := kwargs.get("monitor_id"):
            return [i for i in listed if i.monitor_id == monitor_id]
        return [i for i in listed if i.status == kwargs.get("status")]

    async def list_monitors(**_kwargs: Any) -> list[Monitor]:
        # A server that lists a home monitor: never another home's here.
        other = Monitor.from_api(
            {"id": "mon_fifth", "name": "Cabin", "type": "home", "status": "down"}
        )
        return [*make_monitors(), other]

    mock_client.list_incidents.side_effect = list_incidents
    mock_client.list_monitors.side_effect = list_monitors
    mock_client.list_homes.return_value = HOMES
    firing = sum(1 for i in listed if i.status == "firing")
    mock_client.get_summary.return_value = make_summary(
        incidents={
            "firing": firing,
            "firing_critical": firing,
            "acknowledged": len(listed) - firing,
            "started_24h": len(listed),
        }
    )
    entry = make_config_entry(data=entry_data(heartbeats={}, home=OWN), options=QUIET)
    return await setup_entry(hass, entry)


def test_helpers() -> None:
    """One rule for monitors and incidents."""
    others = other_homes_from(HOMES, {"home": OWN})
    assert others == OtherHomes(
        monitor_ids=frozenset({"mon_other", "mon_third", "mon_fine"}), with_problems=2
    )
    # Before this install has a home, every home is another's.
    assert other_homes_from(HOMES, {}).with_problems == 3
    assert is_other_home(OPEN[1], others, HOME_MONITOR)
    assert not is_other_home(OPEN[0], others, HOME_MONITOR)
    assert not is_other_home(OPEN[3], others, HOME_MONITOR)
    assert not is_other_home(OPEN[3], None, HOME_MONITOR)
    home_monitor = Monitor.from_api({"id": "mon_x", "type": "home"})
    assert is_other_home(home_monitor, None, HOME_MONITOR)
    assert not is_other_home(
        Monitor.from_api({"id": HOME_MONITOR, "type": "home"}), None, HOME_MONITOR
    )
    nowhere = Incident.from_api({"id": 1})
    assert not is_other_home(nowhere, others, HOME_MONITOR)
    links = AsyncMock()
    links.dashboard_url = lambda path="": (
        f"https://watchfor.io/dashboard/organization{path}"
    )
    assert other_homes_line(None, links) is None


async def test_left_out_everywhere(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The card, the sensors and Assist agree: this home and the monitors only."""
    entry = await start(hass, mock_client, freezer, OPEN)
    data = entry.runtime_data.coordinator.data
    assert sorted(data.incidents) == [201, 204]
    assert [i.id for i in data.other_incidents] == [202, 203]
    assert "mon_fifth" not in data.monitors
    # Counts: 4 open in the organization, 2 of them this home's or a monitor's.
    assert data.summary.open_incidents == 2
    assert data.summary.incidents_firing == 2
    assert data.summary.incidents_acknowledged == 0
    assert hass.states.get("sensor.watchfor_acme_home_open_incidents").state == "2"

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    payload = (await client.receive_json())["result"]["entries"][0]
    assert sorted(i["id"] for i in payload["incidents"]) == [201, 204]
    # This home's own incident keeps its check's name (the card names the watch).
    own = next(i for i in payload["incidents"] if i["id"] == 201)
    assert (own["monitor_id"], own["rule_name"]) == (HOME_MONITOR, "Water leak")
    assert payload["open_incidents"] == 2
    assert "mon_fifth" not in {m["id"] for m in payload["monitors"]}
    # One quiet line: two other homes have a problem (one unreachable).
    assert payload["other_homes"] == {
        "problems": 2,
        "url": "https://watchfor.io/dashboard/organization/homes",
    }
    # Who may not see monitors doesn't see that either.
    assert home_health_only(payload)["other_homes"] is None

    # Assist: the same incidents, and only how many other homes have a problem.
    ctx = llm.LLMContext(
        platform="test", context=None, language="en", assistant=None, device_id=None
    )
    tools = watchfor_llm.async_get_tools(hass, ctx, llm.LLM_API_ASSIST)
    assert tools is not None
    tool = next(t for t in tools.tools if t.name == "watchfor__get_status")
    result = await tool.async_call(
        hass, llm.ToolInput(tool_name=tool.name, tool_args={}), ctx
    )
    org = result.data["organizations"][0]
    assert sorted(i["id"] for i in org["open_incidents"]) == [201, 204]
    assert org["other_homes_with_problems"] == 2


async def test_no_events_for_another_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Another home's incidents never fire this Home Assistant's events."""
    entry = await start(hass, mock_client, freezer, [OPEN[0]])
    events = async_capture_events(hass, EVENT_INCIDENT)
    listed = [OPEN[0], OPEN[1], incident(205, "mon_api", "API", "Status code")]

    async def list_incidents(**kwargs: Any) -> list[Incident]:
        if monitor_id := kwargs.get("monitor_id"):
            return [i for i in listed if i.monitor_id == monitor_id]
        return [i for i in listed if i.status == kwargs.get("status")]

    mock_client.list_incidents.side_effect = list_incidents
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 3, "firing_critical": 3, "started_24h": 3}
    )
    await poll(hass, freezer)
    assert [e.data["incident_id"] for e in events] == [205]
    data = entry.runtime_data.coordinator.data
    assert data.summary.open_incidents == 2

    # A poll that reads only the summary keeps the counts this home's.
    events.clear()
    await poll(hass, freezer)
    assert entry.runtime_data.coordinator.data.summary.open_incidents == 2
    assert events == []


async def test_homes_not_readable(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A hiccup keeps the last known; a refusal is asked again an hour later.

    Homes once known stay other homes: their incidents never become this
    one's (no news about them either way).
    """
    mock_client.list_homes.side_effect = WatchForConnectionError("down")
    entry = await start(hass, mock_client, freezer, OPEN)
    data = entry.runtime_data.coordinator.data
    # Not known yet: only the "home" monitor the server lists is another's
    # (its type says so); no line.
    assert data.other_homes == OtherHomes(monitor_ids=frozenset({"mon_fifth"}))
    assert sorted(data.incidents) == [201, 202, 203, 204]

    mock_client.list_homes.side_effect = None
    mock_client.list_homes.return_value = HOMES
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 3, "acknowledged": 1, "started_24h": 5}
    )
    await poll(hass, freezer)
    data = entry.runtime_data.coordinator.data
    assert sorted(data.incidents) == [201, 204]

    # Then not readable for a moment: the last known still applies.
    mock_client.list_homes.side_effect = WatchForConnectionError("down")
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 3, "acknowledged": 1, "started_24h": 4}
    )
    await poll(hass, freezer)
    data = entry.runtime_data.coordinator.data
    assert data.other_homes is not None
    assert sorted(data.incidents) == [201, 204]

    # A key that may not list homes (any more): the homes known stay others,
    # without a problem count that can't be kept current (no line).
    events = async_capture_events(hass, EVENT_INCIDENT)
    mock_client.list_homes.side_effect = WatchForForbiddenError("no", status=403)
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 3, "acknowledged": 1, "started_24h": 3}
    )
    await poll(hass, freezer)
    data = entry.runtime_data.coordinator.data
    assert data.other_homes is not None
    assert data.other_homes.with_problems == 0
    assert "mon_other" in data.other_homes.monitor_ids
    assert sorted(data.incidents) == [201, 204]
    assert events == []
    # Not asked again every poll: an hour later.
    asked = mock_client.list_homes.call_count
    for n in range(3):
        mock_client.get_summary.return_value = make_summary(
            incidents={"firing": 3, "acknowledged": 1, "started_24h": 10 + n}
        )
        await poll(hass, freezer)
    assert mock_client.list_homes.call_count == asked
    assert sorted(entry.runtime_data.coordinator.data.incidents) == [201, 204]
    mock_client.list_homes.side_effect = None
    mock_client.list_homes.return_value = HOMES
    freezer.tick(HOMES_REFUSED_RETRY)
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 3, "acknowledged": 1, "started_24h": 20}
    )
    await poll(hass, freezer)
    assert mock_client.list_homes.call_count == asked + 1
    data = entry.runtime_data.coordinator.data
    assert data.other_homes is not None
    assert data.other_homes.with_problems == 2
    assert events == []


async def test_refused_before_any_home_is_known(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A server without the list (404): only "home" monitors it lists are others."""
    mock_client.list_homes.side_effect = WatchForNotFoundError("no", status=404)
    entry = await start(hass, mock_client, freezer, OPEN)
    data = entry.runtime_data.coordinator.data
    assert data.other_homes == OtherHomes(monitor_ids=frozenset({"mon_fifth"}))
    assert sorted(data.incidents) == [201, 202, 203, 204]


async def test_a_key_that_lost_its_access(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Signed out while reading homes: Home Assistant asks to sign in again."""
    entry = await start(hass, mock_client, freezer, OPEN)
    mock_client.list_homes.side_effect = WatchForAuthenticationError("gone", status=401)
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 1, "started_24h": 1}
    )
    await poll(hass, freezer)
    assert any(
        flow["context"]["source"] == "reauth"
        for flow in hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    )
    assert entry.state.name == "LOADED"
