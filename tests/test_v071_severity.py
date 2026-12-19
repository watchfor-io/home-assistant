"""0.7.1: the card colours a watch by the urgency set in WatchFor (GET /alerting).

An urgency changed in WatchFor shows on the card at the next read (every few
minutes, or right after an incident event), never waiting for an incident.
WatchFor not answering keeps the last copy; never read, the groups' defaults.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.watchfor.api import (
    HomeAlerting,
    WatchForAuthenticationError,
    WatchForNotFoundError,
    WatchForServerError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    EVENT_INCIDENT,
    HOME_ALERTING_REFRESH,
    SIGNAL_STATUS_UPDATED,
)
from custom_components.watchfor.home import watchfor_severity
from custom_components.watchfor.other_homes import HOMES_REFUSED_RETRY
from custom_components.watchfor.watches import WatchSpec

from .conftest import (
    CUSTOM_WATCH,
    HOME_ID,
    HOME_MONITOR,
    NOW,
    WATCH_KEY,
    MockClient,
    entry_data,
    make_config_entry,
    make_incident,
    setup_entry,
)

# The card with nothing set in WatchFor: its default rows (test_v031).
DEFAULTS = {
    "alive": "critical",
    "backups": "warning",
    "device_health": "warning",
    "system_health": "warning",
    WATCH_KEY: "warning",
}


def severities(entry: MockConfigEntry) -> dict[str, str]:
    """Each watch's severity in the card's payload."""
    return {
        w["id"]: w["severity"] for w in entry.runtime_data.heartbeats.watches_payload()
    }


async def poll(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float = 61
) -> None:
    """Let time pass and the coordinator poll."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_an_urgency_changed_in_watchfor_colours_the_card(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Changed in WatchFor: the card follows at the next read, no incident needed."""
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())
    alerting = mock_client.get_home_alerting
    # Read at setup, for this home (one attempt: it runs beside the poll).
    alerting.assert_awaited_once_with(HOME_ID, retry=False)
    assert severities(entry) == DEFAULTS

    pushes: list[None] = []

    @callback
    def pushed() -> None:
        pushes.append(None)

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_STATUS_UPDATED, pushed))
    events = async_capture_events(hass, EVENT_INCIDENT)
    # Set in WatchFor: the Freezer critical, System a digest, the home itself
    # a warning, critical batteries critical.
    alerting.return_value = HomeAlerting(
        rows={
            "unreachable": "warning",
            "system": "digest",
            "watches": "warning",
            "batteries_critical": "critical",
        },
        checks={WATCH_KEY: "critical"},
    )
    # Not at every poll.
    await poll(hass, freezer)
    assert alerting.await_count == 1
    assert severities(entry) == DEFAULTS

    await poll(hass, freezer, HOME_ALERTING_REFRESH.total_seconds())
    assert alerting.await_count == 2
    assert severities(entry) == {
        "alive": "warning",
        "backups": "info",
        "device_health": "critical",
        "system_health": "info",
        WATCH_KEY: "critical",
    }
    # The card is told at once; no incident opened for any of it.
    assert pushes
    assert events == []

    # Read again, unchanged: the card isn't told again.
    pushes.clear()
    await poll(hass, freezer, HOME_ALERTING_REFRESH.total_seconds())
    assert alerting.await_count == 3
    assert pushes == []


async def test_an_incident_event_reads_it_at_once(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """An incident of this home opened: read right away (not minutes later)."""
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())
    alerting = mock_client.get_home_alerting
    alerting.return_value = HomeAlerting(checks={WATCH_KEY: "critical"})
    events = async_capture_events(hass, EVENT_INCIDENT)

    async def list_incidents(**kwargs: Any) -> list[Any]:
        if kwargs.get("monitor_id") == HOME_MONITOR and kwargs.get("status") in (
            None,
            "firing",
        ):
            return [make_incident(incident_id=102, monitor_id=HOME_MONITOR)]
        return []

    mock_client.list_incidents.side_effect = list_incidents
    await poll(hass, freezer)
    assert [e.data["type"] for e in events] == ["incident_opened"]
    assert alerting.await_count == 2
    assert severities(entry)[WATCH_KEY] == "critical"


async def test_errors_keep_the_last_copy(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Not readable: the last copy stays; 403/404 aren't asked again for an hour."""
    freezer.move_to(NOW)
    alerting = mock_client.get_home_alerting
    alerting.return_value = HomeAlerting(checks={WATCH_KEY: "critical"})
    entry = await setup_entry(hass, make_config_entry())
    coordinator = entry.runtime_data.coordinator
    assert severities(entry)[WATCH_KEY] == "critical"

    for error in (
        WatchForServerError("Server error", status=503),
        WatchForAuthenticationError("Unauthorized", status=401),
    ):
        alerting.side_effect = error
        await poll(hass, freezer, HOME_ALERTING_REFRESH.total_seconds())
        # The poll itself is fine; the card keeps the last copy.
        assert coordinator.last_update_success
        assert severities(entry)[WATCH_KEY] == "critical"
    assert alerting.await_count == 3

    # 0.7.1 review: 404 (the home gone, a key without the scope: 403) leaves
    # nothing to colour by: the defaults, and not asked for an hour.
    alerting.side_effect = WatchForNotFoundError("Not found", status=404)
    await poll(hass, freezer, HOME_ALERTING_REFRESH.total_seconds())
    assert alerting.await_count == 4
    await poll(hass, freezer, HOME_ALERTING_REFRESH.total_seconds())
    assert alerting.await_count == 4
    assert severities(entry) == DEFAULTS

    # An hour later it's asked again; WatchFor now sets nothing: the defaults.
    alerting.side_effect = None
    alerting.return_value = HomeAlerting()
    await poll(hass, freezer, HOMES_REFUSED_RETRY.total_seconds())
    assert alerting.await_count == 5
    assert severities(entry) == DEFAULTS


async def test_never_read_the_groups_defaults(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Never read (WatchFor down since the start): the groups' defaults."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.side_effect = WatchForServerError(
        "Server error", status=502
    )
    entry = await setup_entry(hass, make_config_entry())
    assert entry.runtime_data.coordinator.home_alerting is None
    assert severities(entry) == DEFAULTS


async def test_no_home_nothing_to_read(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Before the home is registered there is nothing to ask."""
    freezer.move_to(NOW)
    data = entry_data()
    data[CONF_HOME] = {}
    mock_client.create_home.side_effect = WatchForServerError("Down", status=503)
    entry = await setup_entry(hass, make_config_entry(data=data))
    await poll(hass, freezer, HOME_ALERTING_REFRESH.total_seconds())
    mock_client.get_home_alerting.assert_not_awaited()
    assert severities(entry) == DEFAULTS


async def test_which_urgency_a_watch_takes(hass: HomeAssistant) -> None:
    """The check's own (override, else its row's), else its row, else the default.

    The home itself is the "unreachable" row (no check of its own); Device
    health is the worst of its three checks; a preset by its check key.
    """
    spec = WatchSpec.from_dict(CUSTOM_WATCH)
    rows = HomeAlerting(
        rows={
            "watches": "digest",
            "unreachable": "warning",
            "batteries_low": "critical",
        }
    )
    assert watchfor_severity(hass, spec.key, spec, rows) == "info"
    assert watchfor_severity(hass, "alive", None, rows) == "warning"
    assert watchfor_severity(hass, "device_health", None, rows) == "critical"
    # A watch WatchFor doesn't list yet: its row's.
    own = HomeAlerting(rows={"watches": "digest"}, checks={WATCH_KEY: "critical"})
    assert watchfor_severity(hass, spec.key, spec, own) == "critical"
    # "alive" is no check: a check of that name never changes the home itself.
    assert (
        watchfor_severity(hass, "alive", None, HomeAlerting(checks={"alive": "digest"}))
        == "critical"
    )
    system = HomeAlerting(rows={"system": "critical"})
    assert watchfor_severity(hass, "backups", None, system) == "critical"
    backups = HomeAlerting(rows={"system": "critical"}, checks={"backups": "digest"})
    assert watchfor_severity(hass, "backups", None, backups) == "info"
    assert (
        watchfor_severity(
            hass, "zigbee", None, HomeAlerting(checks={"zigbee": "critical"})
        )
        == "critical"
    )
    quiet = HomeAlerting(
        checks=dict.fromkeys(
            ("devices_offline", "batteries_low", "batteries_critical"), "digest"
        )
    )
    assert watchfor_severity(hass, "device_health", None, quiet) == "info"
    # Nothing read: the defaults.
    assert watchfor_severity(hass, spec.key, spec, None) == "warning"
    assert watchfor_severity(hass, "alive", None, HomeAlerting()) == "critical"
