"""0.7 QA batch 1: a home's incidents, old monitors from 0.5.2 never shown."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, async_capture_events

from custom_components.watchfor.api import (
    Incident,
    Monitor,
    WatchForAuthenticationError,
    WatchForServerError,
)
from custom_components.watchfor.const import CONF_HOME, DOMAIN, EVENT_INCIDENT
from custom_components.watchfor.heartbeats import async_instance_tag
from custom_components.watchfor.websocket import build_payload

from .conftest import (
    HOME_MONITOR,
    NOW,
    ORG_ID,
    MockClient,
    entry_data,
    entry_options,
    incident_payload,
    make_config_entry,
    make_home,
    make_incident,
    make_summary,
    monitor_payloads,
    setup_entry,
)
from .test_coordinator import poll

QUIET = entry_options(watches=[], presets={})
NO_INCIDENTS = {
    "firing": 0,
    "firing_critical": 0,
    "firing_warning": 0,
    "acknowledged": 0,
    "started_24h": 1,
}


def _leak(status: str = "firing", incident_id: int = 301) -> Incident:
    """This home's Water leak (its home monitor), as WatchFor lists it."""
    raw = incident_payload(incident_id, status, HOME_MONITOR, "Test Home")
    raw["rule"] = {"name": "Water leak"}
    return Incident.from_api(raw)


class Server:
    """Incidents as WatchFor lists them; the summary never counts the home's."""

    def __init__(self, mock_client: MockClient) -> None:
        self.listed: list[Incident] = [make_incident()]
        self.home_reads = 0
        mock_client.list_incidents.side_effect = self.list_incidents
        mock_client.get_summary.return_value = make_summary(
            incidents={**NO_INCIDENTS, "firing": 1, "firing_critical": 1}
        )

    async def list_incidents(self, **kwargs: Any) -> list[Incident]:
        if monitor_id := kwargs.get("monitor_id"):
            self.home_reads += 1
            # Newest first, resolved ones included.
            return [i for i in self.listed if i.monitor_id == monitor_id]
        return [i for i in self.listed if i.status == kwargs.get("status")]


async def _start(
    hass: HomeAssistant, mock_client: MockClient, freezer: FrozenDateTimeFactory
) -> tuple[MockConfigEntry, Server]:
    freezer.move_to(NOW)
    server = Server(mock_client)
    server.listed.append(_leak())
    entry = await setup_entry(hass, make_config_entry(options=QUIET))
    return entry, server


# ------------------------------------------------- a home's incidents (P1)


async def test_a_homes_incidents_reach_home_assistant(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The summary says 1 firing (not the home's); the list has the leak too.

    Listed always (never gated on the summary), counted, shown and acted on.
    """
    entry, _server = await _start(hass, mock_client, freezer)
    data = entry.runtime_data.coordinator.data
    assert set(data.incidents) == {101, 301}
    assert data.summary.incidents_firing == 2
    assert data.summary.incidents_firing_critical == 2
    assert data.summary.open_incidents == 2
    payload = build_payload(hass, entry.entry_id)["entries"][0]
    assert payload["open_incidents"] == 2
    assert 301 in {i["id"] for i in payload["incidents"]}


async def test_listed_even_when_the_summary_says_none(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Summary: 0 open. The incidents list is read anyway (stage: 0 vs 24)."""
    freezer.move_to(NOW)
    server = Server(mock_client)
    server.listed = [_leak()]
    mock_client.get_summary.return_value = make_summary(incidents=NO_INCIDENTS)
    entry = await setup_entry(hass, make_config_entry(options=QUIET))
    data = entry.runtime_data.coordinator.data
    assert set(data.incidents) == {301}
    assert data.summary.incidents_firing == 1
    assert data.summary.incidents_started_24h == 1


async def test_a_homes_incident_changes_between_full_reads(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Acknowledged, resolved, a new one: events within a poll (one request)."""
    entry, server = await _start(hass, mock_client, freezer)
    coordinator = entry.runtime_data.coordinator
    events = async_capture_events(hass, EVENT_INCIDENT)
    # Acknowledged in WatchFor (the summary doesn't change).
    server.listed = [make_incident(), _leak("acknowledged")]
    reads = server.home_reads
    await poll(hass, freezer)
    assert server.home_reads == reads + 1
    assert coordinator.data.incidents[301].status == "acknowledged"
    assert coordinator.data.summary.incidents_acknowledged == 1
    assert coordinator.data.summary.incidents_firing == 1
    assert [(e.data["incident_id"], e.data["type"]) for e in events] == [
        (301, "incident_acknowledged")
    ]
    # Unchanged: no event, the same data.
    events.clear()
    before = coordinator.data.incidents
    await poll(hass, freezer)
    assert coordinator.data.incidents is before
    assert events == []
    # Resolved (listed as resolved, newest first) and a new one firing.
    server.listed = [make_incident(), _leak("firing", 302), _leak("resolved")]
    await poll(hass, freezer)
    assert set(coordinator.data.incidents) == {101, 302}
    assert sorted((e.data["incident_id"], e.data["type"]) for e in events) == [
        (301, "incident_resolved"),
        (302, "incident_opened"),
    ]


async def test_a_home_read_that_fails_keeps_the_last(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Not readable now: the last known incidents; a revoked key: re-auth."""
    entry, _server = await _start(hass, mock_client, freezer)
    coordinator = entry.runtime_data.coordinator
    mock_client.list_incidents.side_effect = WatchForServerError("down", status=503)
    await poll(hass, freezer)
    assert set(coordinator.data.incidents) == {101, 301}
    assert coordinator.last_update_success
    mock_client.list_incidents.side_effect = WatchForAuthenticationError("revoked")
    await poll(hass, freezer)
    assert not coordinator.last_update_success
    assert any(entry.async_get_active_flows(hass, {"reauth"}))


async def test_no_home_no_extra_read(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without a home there is nothing of its own to read between full reads."""
    freezer.move_to(NOW)
    data = entry_data()
    data.pop(CONF_HOME)
    mock_client.create_home.side_effect = WatchForServerError("down", status=503)
    entry = await setup_entry(hass, make_config_entry(data=data, options=QUIET))
    assert entry.state is ConfigEntryState.LOADED
    mock_client.list_incidents.reset_mock()
    await poll(hass, freezer)
    for call in mock_client.list_incidents.await_args_list:
        assert "monitor_id" not in call.kwargs


# ----------------------------------- old monitors never devices (#2, #11)


def _registry_watch(hass: HomeAssistant) -> tuple[list[str], list[str]]:
    """Every device identifier and entity unique id ever created."""
    devices: list[str] = []
    entities: list[str] = []

    @callback
    def device_created(event: Event[Any]) -> None:
        if event.data["action"] == "create":
            device = dr.async_get(hass).async_get(event.data["device_id"])
            assert device is not None
            devices.extend(ident for _, ident in device.identifiers)

    @callback
    def entity_created(event: Event[Any]) -> None:
        if event.data["action"] == "create":
            entity = er.async_get(hass).async_get(event.data["entity_id"])
            assert entity is not None
            entities.append(entity.unique_id)

    hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, device_created)
    hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, entity_created)
    return devices, entities


def _old(tag: str, status: str, ids: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "id": monitor_id,
            "name": f"Home · {monitor_id}",
            "type": "heartbeat",
            "status": status,
            "tags": ["home-assistant", tag],
        }
        for monitor_id in ids
    ]


def _list(mock_client: MockClient, rows: list[dict[str, Any]]) -> None:
    async def monitors(**kwargs: Any) -> list[Monitor]:
        found = [Monitor.from_api(r) for r in rows]
        if status := kwargs.get("status"):
            found = [m for m in found if m.status == status]
        return found

    mock_client.list_monitors.side_effect = monitors


async def test_paused_old_monitors_have_no_switch(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Waiting for a slot: the paused old monitors are no device, no switch.

    Nothing in Home Assistant could resume them ("Monitoring" switch).
    """
    tag = await async_instance_tag(hass)
    ids = ["hb_alive", "hb_w"]
    _list(mock_client, monitor_payloads() + _old(tag, "paused", ids))
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        state="waiting_for_slot", legacy_paused=2, created=True
    )
    devices, entities = _registry_watch(hass)
    data = {**entry_data(), "heartbeats": {"alive": {"monitor_id": "hb_alive"}}}
    data.pop(CONF_HOME)
    entry = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            title="Acme Home",
            unique_id=ORG_ID,
            data=data,
            options=entry_options(),
            version=1,
            minor_version=1,
        ),
    )
    assert entry.state is ConfigEntryState.LOADED
    assert devices
    assert entities
    for old in ids:
        assert not [d for d in devices if old in d]
        assert not [u for u in entities if old in u]
    switches = [
        e.unique_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if e.domain == "switch"
    ]
    assert switches
    assert not [s for s in switches if f"_monitor_{ids[0]}_" in s]
    assert not [s for s in switches if f"_monitor_{ids[1]}_" in s]
    mock_client.resume_monitor.assert_not_called()


async def test_a_0_5_2_upgrade_never_makes_their_devices(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """#11: a 0.5.2 entry, its 7 monitors per watch still listed.

    The first refresh (before POST /homes) already knows them by this
    install's tag: no device and no entity of theirs, not even for a moment
    (0.7 builds before the review created 7 devices and 48 entities).
    """
    tag = await async_instance_tag(hass)
    keys = [
        "alive",
        "device_health",
        "system_health",
        "backups",
        "zigbee",
        "watch_a1",
        "watch_b2",
    ]
    ids = [f"hb_{key}" for key in keys]
    _list(mock_client, monitor_payloads() + _old(tag, "up", ids))
    mock_client.get_summary.return_value = make_summary(
        monitors={
            "total": 12,
            "up": 9,
            "degraded": 0,
            "down": 1,
            "paused": 1,
            "unknown": 1,
        }
    )
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(legacy_removed=7, created=True)
    devices, entities = _registry_watch(hass)
    data = {
        **entry_data(),
        "heartbeats": {
            key: {"monitor_id": f"hb_{key}", "ping_url": f"https://watchfor.io/p/{key}"}
            for key in keys
        },
        "sensor_key_salt": "0123456789abcdef",
    }
    data.pop(CONF_HOME)
    entry = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            title="Acme Home",
            unique_id=ORG_ID,
            data=data,
            options=entry_options(silence_minutes=5),
            version=1,
            minor_version=1,
        ),
    )
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data[CONF_HOME]["legacy_removed"] == 7
    assert devices
    assert entities
    for old in ids:
        assert not [d for d in devices if old in d], old
        assert not [u for u in entities if old in u], old
    coordinator = entry.runtime_data.coordinator
    assert {m.id for m in coordinator.legacy} == set(ids)
    assert coordinator.data.summary.monitors_total == 5
    # Nothing was ever sent to their tokens.
    sent = {c.args[1] for c in mock_send_ping.await_args_list}
    assert not [u for u in sent if "/p/" in u and "home-token" not in u]


# --------------------------------------------- re-review r35b (N1, L-a…L-e)


def _incidents(mock_client: MockClient, listed: list[Incident]) -> None:
    async def list_incidents(**kwargs: Any) -> list[Incident]:
        if monitor_id := kwargs.get("monitor_id"):
            return [i for i in listed if i.monitor_id == monitor_id]
        return [i for i in listed if i.status == kwargs.get("status")]

    mock_client.list_incidents.side_effect = list_incidents


def _named(incident_id: int, monitor_id: str, rule: str) -> Incident:
    raw = incident_payload(incident_id, monitor_id=monitor_id, monitor_name="Home")
    return Incident.from_api({**raw, "rule": {"name": rule}})


async def test_the_homes_own_tagged_heartbeat_is_not_old(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """N1: the home's monitor listed as a heartbeat with this install's tag.

    A 0.6 home waiting for a slot keeps it unconverted: its "offline"
    incidents are this home's, shown and fired.
    """
    freezer.move_to(NOW)
    tag = await async_instance_tag(hass)
    _list(
        mock_client,
        [
            *monitor_payloads(),
            {
                "id": HOME_MONITOR,
                "name": "Maple Street",
                "type": "heartbeat",
                "status": "down",
                "tags": ["home-assistant", tag],
            },
        ],
    )
    _incidents(mock_client, [_named(401, HOME_MONITOR, "Home Assistant unreachable")])
    entry = await setup_entry(hass, make_config_entry(options=QUIET))
    coordinator = entry.runtime_data.coordinator
    assert coordinator.legacy == ()
    assert 401 in coordinator.data.incidents
    assert HOME_MONITOR in coordinator.own_monitor_ids


async def test_a_deferred_claim_home_is_its_online_heartbeat(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """N1: 0.6.x deferred claim: the home's monitor IS the "alive" heartbeat."""
    tag = await async_instance_tag(hass)
    _list(mock_client, monitor_payloads() + _old(tag, "down", ["hb_alive", "hb_w"]))
    _incidents(mock_client, [_named(501, "hb_alive", "Missed Schedule")])
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        monitor_id="hb_alive",
        ping_url="https://watchfor.io/p/a",
        state="waiting_for_slot",
        legacy_paused=1,
    )
    home = {
        "mode": "legacy",
        "claim": "deferred",
        "id": "3c2b1a09-8f7e-4d6c-b5a4-938271605f4e",
        "monitor_id": "hb_alive",
        "ping_url": "https://watchfor.io/p/a",
        "state": "waiting_for_slot",
        "sent_facts": ["0.6.7", "x"],
        "registered": [],
    }
    data = {
        **entry_data(),
        "heartbeats": {
            "alive": {"monitor_id": "hb_alive", "ping_url": "https://watchfor.io/p/a"},
            "watch_w": {"monitor_id": "hb_w", "ping_url": "https://watchfor.io/p/w"},
        },
        CONF_HOME: home,
    }
    entry = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            title="Acme Home",
            unique_id=ORG_ID,
            data=data,
            options=entry_options(),
            version=1,
            minor_version=1,
        ),
    )
    coordinator = entry.runtime_data.coordinator
    assert [m.id for m in coordinator.legacy] == ["hb_w"]
    assert coordinator.legacy_ids == {"hb_w"}
    assert 501 in coordinator.data.incidents
    payload = build_payload(hass, entry.entry_id)["entries"][0]
    assert 501 in {i["id"] for i in payload["incidents"]}


async def test_old_monitors_known_by_their_refs_when_hidden(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """L-a: monitors not read (hidden): 0.6's refs still name the old ones.

    Their incidents (also one left open after WatchFor deleted the monitor)
    are never shown, counted or fired.
    """
    freezer.move_to(NOW)
    listed: list[Incident] = []
    _incidents(mock_client, listed)
    mock_client.create_home.side_effect = WatchForServerError("down", status=503)
    data = {
        **entry_data(),
        "heartbeats": {
            "alive": {"monitor_id": "hb_alive", "ping_url": "https://watchfor.io/p/a"},
            "watch_w": {"monitor_id": "hb_w", "ping_url": "https://watchfor.io/p/w"},
        },
    }
    data.pop(CONF_HOME)
    entry = await setup_entry(
        hass,
        MockConfigEntry(
            domain=DOMAIN,
            title="Acme Home",
            unique_id=ORG_ID,
            data=data,
            options={**QUIET, "show_monitors": False},
            version=1,
            minor_version=2,
        ),
    )
    coordinator = entry.runtime_data.coordinator
    events = async_capture_events(hass, EVENT_INCIDENT)
    listed.append(_named(301, "hb_w", "Missed heartbeat"))
    mock_client.get_summary.return_value = make_summary(
        incidents={**NO_INCIDENTS, "firing": 2, "firing_critical": 2}
    )
    await poll(hass, freezer)
    assert coordinator.data.monitors == {}
    assert coordinator.legacy_ids == {"hb_alive", "hb_w"}
    assert 301 not in coordinator.data.incidents
    assert events == []
    assert coordinator.data.summary.incidents_firing == 1


async def test_other_homes_known_when_the_homes_list_is_refused(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """L-d: GET /homes refused from the start, monitors scoped by a tag.

    An incident's monitor that isn't listed: the organization's "home"
    monitors are read once, so another home's incidents never show.
    """
    freezer.move_to(NOW)
    listed = [
        _named(201, HOME_MONITOR, "Water leak"),
        _named(202, "mon_other", "Freezer too warm"),
        _named(204, "mon_api", "Status code"),
    ]
    _incidents(mock_client, listed)
    from custom_components.watchfor.api import WatchForForbiddenError  # noqa: PLC0415

    mock_client.list_homes.side_effect = WatchForForbiddenError("no", status=403)
    homes = [
        {"id": "mon_other", "name": "Test Home", "type": "home", "status": "down"},
        {"id": HOME_MONITOR, "name": "Maple Street", "type": "home", "status": "up"},
    ]

    async def monitors(**kwargs: Any) -> list[Monitor]:
        if kwargs.get("monitor_type") == "home":
            return [Monitor.from_api(r) for r in homes]
        rows = [r for r in monitor_payloads() if kwargs.get("tag") in r.get("tags", [])]
        return [Monitor.from_api(r) for r in rows]

    mock_client.list_monitors.side_effect = monitors
    events = async_capture_events(hass, EVENT_INCIDENT)
    entry = await setup_entry(
        hass, make_config_entry(options={**QUIET, "monitor_scope": "tags"})
    )
    coordinator = entry.runtime_data.coordinator
    assert set(coordinator.data.incidents) == {201, 204}
    assert [i.id for i in coordinator.data.other_incidents] == [202]
    # Read again at the next full read only while it is needed.
    listed.append(_named(205, "mon_other", "Smoke"))
    coordinator._last_full = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert 205 not in coordinator.data.incidents
    assert 205 not in {e.data["incident_id"] for e in events}
    # Not readable: as before (nothing known about other homes).
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = []
    original = monitors

    async def failing(**kwargs: Any) -> list[Monitor]:
        if kwargs.get("monitor_type") == "home":
            raise WatchForServerError("down", status=503)
        return await original(**kwargs)

    mock_client.list_monitors.side_effect = failing
    coordinator._last_full = None
    await coordinator.async_refresh()
    assert coordinator.last_update_success

    async def revoked(**kwargs: Any) -> list[Monitor]:
        if kwargs.get("monitor_type") == "home":
            raise WatchForAuthenticationError("revoked")
        return await original(**kwargs)

    mock_client.list_monitors.side_effect = revoked
    coordinator._last_full = None
    await coordinator.async_refresh()
    assert not coordinator.last_update_success


async def test_a_read_only_connection_never_reposts_the_versions(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """L-c: a read-only key with a home: no versions POST at all."""
    from .conftest import home_data, make_identity  # noqa: PLC0415

    mock_client.get_me.return_value = make_identity("read")
    entry = await setup_entry(
        hass,
        make_config_entry(data=entry_data(home=home_data(sent_facts=["0.6.7", "x"]))),
    )
    assert entry.state is ConfigEntryState.LOADED
    home = entry.runtime_data.heartbeats.home
    for _ in range(3):
        home.tick()
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_client.create_home.assert_not_awaited()


async def test_a_removed_home_drops_its_0_6_ref(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """L-e: 0.6's "alive" ref to the home's monitor/token goes with the home.

    After a downgrade 0.6.x would ping a dead token; other refs stay.
    """
    from .conftest import HOME_URL, home_data  # noqa: PLC0415

    data = {
        **entry_data(home=home_data()),
        "heartbeats": {
            "alive": {"monitor_id": HOME_MONITOR, "ping_url": HOME_URL},
            "backup": {"monitor_id": "hb_x", "ping_url": HOME_URL},
            "watch_w": {"monitor_id": "hb_w", "ping_url": "https://watchfor.io/p/w"},
            "odd": "not a ref",
        },
    }
    entry = await setup_entry(hass, make_config_entry(data=data))
    entry.runtime_data.heartbeats.home._home_gone()
    await hass.async_block_till_done()
    assert entry.data["heartbeats"] == {
        "watch_w": {"monitor_id": "hb_w", "ping_url": "https://watchfor.io/p/w"},
        "odd": "not a ref",
    }
    assert entry.data[CONF_HOME]["unmerged"] is True


# ------------------------------------------------ setup: homes, routes (P2)


async def test_homes_unavailable_is_said_before_the_questions(
    hass: HomeAssistant, mock_client: MockClient, auto_share_names: None
) -> None:
    """GET /homes 404 at the analysis: said first, in a new install's words.

    The questions follow; the entry says the same (never "stay on 0.6.x").
    """
    import json  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    from homeassistant.const import CONF_API_KEY  # noqa: PLC0415
    from homeassistant.data_entry_flow import FlowResultType  # noqa: PLC0415

    from custom_components.watchfor.api import WatchForNotFoundError  # noqa: PLC0415

    from .test_config_flow import _start  # noqa: PLC0415
    from .test_onboarding import PACKAGE  # noqa: PLC0415

    mock_client.list_homes.side_effect = WatchForNotFoundError("nf", status=404)
    mock_client.create_home.side_effect = WatchForNotFoundError("nf", status=404)
    with patch("custom_components.watchfor.async_setup_entry", return_value=True):
        result = await _start(hass, "api_key")
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_API_KEY: "wf_live_key_0123456789"}
        )
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "homes_unavailable"
        assert result["description_placeholders"] == {"organization": "Acme Home"}
        mock_client.list_homes.assert_awaited_once_with(max_items=1)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["step_id"] == "package"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], PACKAGE
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_no_home"
    assert result["data"][CONF_HOME]["unavailable"] is True
    folder = Path(__file__).parents[1] / "custom_components" / "watchfor"
    strings = json.loads((folder / "strings.json").read_text())
    for text in (
        strings["config"]["create_entry"]["created_no_home"],
        strings["config"]["step"]["homes_unavailable"]["description"],
        strings["issues"]["homes_unavailable_new"]["description"],
    ):
        assert "0.6" not in text
        assert "can't alert you" in text
    # The upgrade's own wording stays for an entry from 0.6.x.
    assert "0.6.x" in strings["issues"]["homes_unavailable"]["description"]


async def test_homes_list_not_readable_at_setup(
    hass: HomeAssistant, mock_client: MockClient, auto_share_names: None
) -> None:
    """GET /homes fails otherwise (an outage, a 403): the questions as usual."""
    from homeassistant.const import CONF_API_KEY  # noqa: PLC0415

    from custom_components.watchfor.api import WatchForForbiddenError  # noqa: PLC0415

    from .test_config_flow import _start  # noqa: PLC0415

    mock_client.list_homes.side_effect = WatchForForbiddenError("no", status=403)
    result = await _start(hass, "api_key")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wf_live_key_0123456789"}
    )
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["step_id"] == "package"


async def test_an_upgraded_install_is_told_to_stay_on_0_6(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Homes 404 for an entry from 0.6.x (its refs): the upgrade's wording."""
    from homeassistant.helpers import issue_registry as ir  # noqa: PLC0415

    from custom_components.watchfor.api import WatchForNotFoundError  # noqa: PLC0415

    mock_client.create_home.side_effect = WatchForNotFoundError("nf", status=404)
    data = {**entry_data(), "heartbeats": {}}
    data.pop(CONF_HOME)
    entry = await setup_entry(hass, make_config_entry(data=data))
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"homes_unavailable_{entry.entry_id}"
    )
    assert issue is not None
    assert issue.translation_key == "homes_unavailable"
    # The card hears it too (its Homes line keeps the upgrade's words).
    payload = build_payload(hass, entry.entry_id)["entries"][0]
    assert payload["upgraded"] is True
    assert payload["homes_unavailable"] is True


async def test_an_api_key_is_never_offered_email(
    hass: HomeAssistant, mock_client: MockClient, auto_share_names: None
) -> None:
    """Nobody told, an API key: Telegram or the app, never email."""
    from custom_components.watchfor.api import HomeAlertRoute  # noqa: PLC0415

    from .test_onboarding import _watched  # noqa: PLC0415

    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        created=True, features=("alert_route",)
    )
    mock_client.get_home_alert_route.side_effect = None
    mock_client.get_home_alert_route.return_value = HomeAlertRoute((), nobody_told=True)
    result = await _watched(hass, oauth=False)
    assert result["menu_options"] == ["finish", "test_alert", "telegram", "app"]
    recipient = result["description_placeholders"]["recipient"]
    assert "Telegram or the WatchFor app" in recipient
    assert "email" not in recipient.lower()


async def test_each_route_says_its_own_failure(
    hass: HomeAssistant, mock_client: MockClient, auto_share_names: None
) -> None:
    """Email, Telegram, the app: their own words and WatchFor's reason."""
    from custom_components.watchfor.api import WatchForError  # noqa: PLC0415

    from .test_onboarding import _choose, _watched  # noqa: PLC0415

    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        created=True, features=("alert_route",)
    )
    result = await _watched(hass)
    for step, said in (
        ("email", "Email alerts aren't set up: "),
        ("telegram", "Telegram isn't set up: "),
        ("app", "The WatchFor app isn't set up: "),
    ):
        mock_client.start_home_alert_route.side_effect = WatchForError(
            f"no {step} *here*", status=409
        )
        result = await _choose(hass, result, step)
        assert result["step_id"] == "watched"
        assert result["description_placeholders"]["result"] == (
            f"> {said}no {step} \\*here\\*"
        )
    # No words from WatchFor: its status.
    mock_client.start_home_alert_route.side_effect = WatchForError("", status=502)
    result = await _choose(hass, result, "email")
    assert result["description_placeholders"]["result"].endswith("HTTP 502")


async def test_an_unreadable_qr_code_is_left_out(
    hass: HomeAssistant, mock_client: MockClient, auto_share_names: None
) -> None:
    """The QR code not readable: the install link alone (never a broken image)."""
    from custom_components.watchfor.api import WatchForError  # noqa: PLC0415

    from .conftest import HOME_ID  # noqa: PLC0415
    from .test_onboarding import PLAY, _choose, _watched  # noqa: PLC0415

    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        created=True, features=("alert_route",)
    )
    mock_client.get_home_app_qr.side_effect = WatchForError("not a PNG")
    result = await _watched(hass)
    mock_client.start_home_alert_route.return_value = {
        "play_url": PLAY,
        "qr_url": f"https://watchfor.io/api/v1/homes/{HOME_ID}/alert-route/app-qr.png",
    }
    result = await _choose(hass, result, "app")
    assert result["step_id"] == "app"
    assert result["description_placeholders"]["qr"] == ""
    assert result["description_placeholders"]["play_url"] == PLAY


async def test_the_telegram_wait_ends_when_home_assistant_stops(
    hass: HomeAssistant, mock_client: MockClient, auto_share_names: None
) -> None:
    """Never held open: Home Assistant stopping, or the setup closed."""
    from homeassistant.const import EVENT_HOMEASSISTANT_STOP  # noqa: PLC0415

    from .test_onboarding import _choose, _watched  # noqa: PLC0415

    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        created=True, features=("alert_route",)
    )
    mock_client.start_home_alert_route.return_value = {
        "link": "https://t.me/WatchForAlertsBot?start=abc123"
    }
    result = await _watched(hass)
    result = await _choose(hass, result, "telegram")
    flow = hass.config_entries.flow._progress[result["flow_id"]]
    task = flow._telegram_task
    assert task is not None
    assert not task.done()
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert task.cancelled()
    hass.config_entries.flow.async_abort(result["flow_id"])
    # Closed while it waits: the wait ends too.
    result = await _watched(hass)
    result = await _choose(hass, result, "telegram")
    task = hass.config_entries.flow._progress[result["flow_id"]]._telegram_task
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    assert task.cancelled()


async def test_reconnect_with_a_sign_in_goes_to_sign_in(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """From Repairs, a sign-in entry: its reason, then the sign-in again."""
    from custom_components.watchfor.const import (  # noqa: PLC0415
        AUTH_OAUTH,
        CONF_AUTH_TYPE,
        REAUTH_HOME,
    )

    from .conftest import home_data  # noqa: PLC0415

    entry = make_config_entry(
        data=entry_data(
            **{CONF_AUTH_TYPE: AUTH_OAUTH},
            home={**home_data(), "blocked": True},
        )
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.watchfor.config_flow.WatchForConfigFlow.async_step_oauth",
        return_value={
            "type": FlowResultType.ABORT,
            "reason": "signed_in",
            "flow_id": "x",
            "handler": DOMAIN,
            "description_placeholders": None,
        },
    ) as oauth:
        result = await entry.start_reauth_flow(
            hass, data={**entry.data, REAUTH_HOME: True}
        )
        assert result["step_id"] == "reauth_home"
        assert result["description_placeholders"]["reason"] == "HTTP 403"
        await hass.config_entries.flow.async_configure(result["flow_id"], {})
    oauth.assert_awaited_once()


# ------------------------------------------------------- QA batch 2 (7–9)


async def test_every_home_assistants_heartbeat_is_left_out(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """#7: other installs' leftovers too (tagged ``ha-…``), never the person's.

    A heartbeat the person tagged ``home-assistant`` themselves (no ``ha-``
    tag) stays theirs.
    """
    freezer.move_to(NOW)
    rows = [
        *monitor_payloads(),
        *_old("ha-0badc0de", "paused", ["hb_cabin_1", "hb_cabin_2"]),
        *_old("ha-12ab34cd", "down", ["hb_flat"]),
        {
            "id": "hb_mine",
            "name": "Nightly backup",
            "type": "heartbeat",
            "status": "up",
            "tags": ["home-assistant", "backups"],
        },
    ]
    _list(mock_client, rows)
    mock_client.get_summary.return_value = make_summary(
        monitors={
            "total": 9,
            "up": 3,
            "degraded": 0,
            "down": 2,
            "paused": 3,
            "unknown": 1,
        }
    )
    _incidents(
        mock_client,
        [make_incident(), _named(601, "hb_flat", "Missed heartbeat")],
    )
    devices, entities = _registry_watch(hass)
    events = async_capture_events(hass, EVENT_INCIDENT)
    entry = await setup_entry(hass, make_config_entry(options=QUIET))
    coordinator = entry.runtime_data.coordinator
    data = coordinator.data
    leftovers = {"hb_cabin_1", "hb_cabin_2", "hb_flat"}
    assert {m.id for m in coordinator.legacy} == leftovers
    assert not leftovers & set(data.monitors)
    assert "hb_mine" in data.monitors
    assert data.summary.monitors_total == 6
    assert data.summary.monitors_paused == 1
    assert data.summary.monitors_down == 1
    assert 601 not in data.incidents
    for old in leftovers:
        assert not [d for d in devices if old in d]
        assert not [u for u in entities if old in u]
    assert [d for d in devices if "hb_mine" in d]
    payload = build_payload(hass, entry.entry_id)["entries"][0]
    assert not leftovers & {m["id"] for m in payload["monitors"]}
    coordinator._last_full = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert 601 not in {e.data["incident_id"] for e in events}


async def test_a_removed_home_is_told_at_the_first_refused_ping(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """#8: a regular look at the home never holds the forced one back.

    Removed minutes after a regular look: the first 404 ping looks at once,
    so the panel never keeps "checked from outside" for a removed home.
    """
    from custom_components.watchfor.api import (  # noqa: PLC0415
        WatchForError,
        WatchForNotFoundError,
    )

    entry = await setup_entry(hass, make_config_entry())
    home = entry.runtime_data.heartbeats.home
    await home._async_verify()
    assert home.active
    mock_client.get_home.side_effect = WatchForNotFoundError("gone", status=404)
    mock_send_ping.side_effect = WatchForError("gone", status=404)
    home._state_heard("gone")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert home.removed
    alive = next(
        w
        for w in build_payload(hass, entry.entry_id)["entries"][0]["watches"]
        if w["id"] == "alive"
    )
    assert alive["pending"] == "no_home"
    assert build_payload(hass, entry.entry_id)["entries"][0]["home_removed"] is True


async def test_a_granted_home_is_followed_until_active(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """#9: after its first report, pings every 15 s while it still waits.

    WatchFor's minute sweep makes it active; the next quick ping tells it.
    At most 3 minutes, and never once it is active.
    """
    from custom_components.watchfor.api import HomePingAnswer  # noqa: PLC0415
    from custom_components.watchfor.home import (  # noqa: PLC0415
        FIRST_REPORT_FOLLOW_SECONDS,
        HomeAlivePinger,
        async_get_home_pinger,
    )

    entry = await setup_entry(hass, make_config_entry(options=QUIET))
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    waits: list[float] = []
    clock = [1000.0]
    with (
        patch.object(HomeAlivePinger, "_schedule", side_effect=waits.append),
        patch(
            "custom_components.watchfor.home.time.monotonic",
            side_effect=lambda: clock[0],
        ),
    ):
        mock_send_ping.return_value = HomePingAnswer(200, 60, "waiting_first_report")
        pinger.follow(5.0)
        assert waits == [5.0]
        await pinger._run()
        assert waits[-1] == 15.0
        # Three minutes on: its own period again.
        clock[0] = 1000.0 + FIRST_REPORT_FOLLOW_SECONDS + 1
        await pinger._run()
        assert waits[-1] == 60.0
        # Active: the period at once.
        clock[0] = 1000.0
        pinger.follow(5.0)
        mock_send_ping.return_value = HomePingAnswer(200, 60, "active")
        await pinger._run()
        assert waits[-1] == 60.0


async def test_another_installs_monitors_never_reach_this_one(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Two installs, one still on 0.6.x: B's monitors are never A's.

    No device, entity or "Monitoring" switch (nobody pauses B's monitors from
    A), no event; devices an earlier build made for them go. A's own outside
    check stays.
    """
    freezer.move_to(NOW)
    tag = await async_instance_tag(hass)
    b_ids = ["hb_b_leak", "hb_b_zigbee"]
    rows = [
        *monitor_payloads(),
        *_old("ha-a71df321", "down", b_ids),
        {
            "id": "out_b",
            "name": "Cabin · https",
            "type": "http",
            "status": "up",
            "tags": ["home-assistant", "ha-a71df321"],
        },
        {
            "id": "out_a",
            "name": "Home · https",
            "type": "http",
            "status": "up",
            "tags": ["home-assistant", tag],
        },
    ]
    _list(mock_client, rows)
    _incidents(
        mock_client,
        [make_incident(), _named(701, "hb_b_zigbee", "Zigbee coordinator")],
    )
    entry = make_config_entry(
        data=entry_data(outside_monitors=["out_a"]), options=QUIET
    )
    entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    stale = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "monitor_hb_b_leak")},
        name="Test Home · Water leak",
    )
    devices, entities = _registry_watch(hass)
    events = async_capture_events(hass, EVENT_INCIDENT)
    hass.states.async_set("sensor.freezer_temperature", "-18")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data.coordinator
    assert registry.async_get(stale.id) is None
    for old in [*b_ids, "out_b"]:
        assert not [d for d in devices if old in d]
        assert not [u for u in entities if old in u]
        assert old not in coordinator.data.monitors
    assert "out_a" in coordinator.data.monitors
    switches = [
        e.unique_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if e.domain == "switch"
    ]
    assert not [s for s in switches if "hb_b_" in s or "out_b" in s]
    assert 701 not in coordinator.data.incidents
    coordinator._last_full = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert 701 not in {e.data["incident_id"] for e in events}


async def test_a_home_incident_names_its_check(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """QA batch 3: the event says which check (Home Assistant's own name).

    Found by the rule WatchFor named after the check as registered (also
    "<name>: sensors gone", and "Watch 1" of private mode); never for
    another monitor's incident or a rule no check has.
    """
    from custom_components.watchfor.const import CONF_PRIVATE_MODE  # noqa: PLC0415

    freezer.move_to(NOW)
    listed: list[Incident] = []
    _incidents(mock_client, listed)
    entry = await setup_entry(hass, make_config_entry())
    coordinator = entry.runtime_data.coordinator
    events = async_capture_events(hass, EVENT_INCIDENT)
    listed += [
        _named(801, HOME_MONITOR, "Freezer"),
        _named(802, HOME_MONITOR, "Freezer: sensors gone"),
        _named(803, HOME_MONITOR, "Devices offline"),
        _named(804, HOME_MONITOR, "Something WatchFor made up"),
        _named(805, "mon_api", "Freezer"),
    ]
    coordinator._last_full = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    said = {e.data["incident_id"]: e.data for e in events}
    assert (said[801]["check_key"], said[801]["check"]) == ("watch_abc123", "Freezer")
    assert said[802]["check"] == "Freezer"
    assert said[802]["cause"] == "sensors_gone"
    assert (said[803]["check_key"], said[803]["check"]) == (
        "devices_offline",
        "Devices offline",
    )
    assert "check" not in said[804]
    assert "check" not in said[805]
    # Private mode: WatchFor knows it as "Watch 1"; Home Assistant says its name.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRIVATE_MODE: True}
    )
    home = entry.runtime_data.heartbeats.home
    assert home.check_for_rule("Watch 1") == ("watch_abc123", "Freezer")
    assert home.check_for_rule(None) is None
