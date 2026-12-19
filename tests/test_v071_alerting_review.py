"""0.7.1 review: the home's urgencies (GET /alerting) read beside the poll.

P2-1: a slow or failing read never holds the poll (it held it through the
client's retries for minutes, just when an incident opened); one read at a
time, one attempt, at most ``HOME_ALERTING_TIMEOUT``; a new copy reaches the
card once it arrives. Only this home's incident events read it at once, at
most once a minute. A quiet reload keeps the copy; 403/404 drop it (the
groups' defaults). Device health's severity and "Alerts off" follow its
failing checks. Assist hears both.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor import llm as watchfor_llm
from custom_components.watchfor.api import (
    HomeAlerting,
    WatchForForbiddenError,
    WatchForServerError,
)
from custom_components.watchfor.const import (
    HOME_ALERTING_FORCE_GAP,
    HOME_ALERTING_REFRESH,
    HOME_ALERTING_TIMEOUT,
    SIGNAL_STATUS_UPDATED,
)
from custom_components.watchfor.coordinator import DATA_ALERTING_CARRY
from custom_components.watchfor.home import (
    device_health_failing,
    watchfor_alerts_off,
    watchfor_severity,
)
from custom_components.watchfor.other_homes import HOMES_REFUSED_RETRY
from custom_components.watchfor.quiet import QUIET_HOLD, async_quiet_reload
from custom_components.watchfor.watches import DeviceSplit, WatchResult

from .conftest import (
    HOME_ID,
    HOME_MONITOR,
    NOW,
    WATCH_KEY,
    MockClient,
    make_config_entry,
    make_incident,
    make_summary,
    setup_entry,
)
from .test_llm import run

DEFAULTS = {
    "alive": "critical",
    "backups": "warning",
    "device_health": "warning",
    "system_health": "warning",
    WATCH_KEY: "warning",
}
CRITICAL = HomeAlerting(checks={WATCH_KEY: "critical"})
DEVICE_CHECKS = ("devices_offline", "batteries_low", "batteries_critical")
# Loop turns a poll may take with every request answered at once.
POLL_TURNS = 100


def severities(entry: MockConfigEntry) -> dict[str, str]:
    """Each watch's severity in the card's payload."""
    return {
        w["id"]: w["severity"] for w in entry.runtime_data.heartbeats.watches_payload()
    }


def pushes(hass: HomeAssistant, entry: MockConfigEntry) -> list[None]:
    """Every push to the card from now on."""
    seen: list[None] = []

    @callback
    def pushed() -> None:
        seen.append(None)

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_STATUS_UPDATED, pushed))
    return seen


class Gate:
    """A /alerting read that waits until opened (or forever)."""

    def __init__(self, answer: HomeAlerting) -> None:
        self.answer = answer
        self.calls: list[dict[str, Any]] = []
        self.entered = asyncio.Event()
        self.opened = asyncio.Event()

    async def read(self, home_id: str, **kwargs: Any) -> HomeAlerting:
        """The read (an AsyncMock awaits a coroutine function's answer)."""
        self.calls.append({"home_id": home_id, **kwargs})
        self.entered.set()
        await self.opened.wait()
        return self.answer


async def refresh(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    after: timedelta,
) -> None:
    """A poll ``after`` the last one, done without the read beside it.

    A poll that waited for a hanging read would never end: it must be over
    within a few turns of the loop (a failure here, never a hung test).
    """
    freezer.tick(after)
    poll = asyncio.ensure_future(entry.runtime_data.coordinator.async_refresh())
    for _ in range(POLL_TURNS):
        if poll.done():
            break
        await asyncio.sleep(0)
    assert poll.done(), "the poll waited for the /alerting read"
    await poll
    await hass.async_block_till_done()


async def test_a_slow_read_never_holds_the_poll(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A read hanging past the timeout: the poll is done meanwhile; the copy stays."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.return_value = CRITICAL
    entry = await setup_entry(hass, make_config_entry())
    coordinator = entry.runtime_data.coordinator
    # One attempt, never the client's retries.
    mock_client.get_home_alerting.assert_awaited_once_with(HOME_ID, retry=False)

    gate = Gate(HomeAlerting())
    mock_client.get_home_alerting.side_effect = gate.read
    summaries = mock_client.get_summary.await_count
    await refresh(hass, entry, freezer, HOME_ALERTING_REFRESH)
    # The poll is over while the read still waits.
    assert gate.entered.is_set()
    assert mock_client.get_summary.await_count == summaries + 1
    assert coordinator.last_update_success
    task = coordinator._alerting_task
    assert task is not None
    assert not task.done()
    assert severities(entry)[WATCH_KEY] == "critical"

    # One read at a time: an incident of this home meanwhile asks nothing more.
    mock_client.list_incidents.side_effect = _home_incidents(make_home_incident())
    await refresh(hass, entry, freezer, HOME_ALERTING_FORCE_GAP)
    assert len(gate.calls) == 1

    # No answer in time: given up, the last copy kept.
    freezer.tick(HOME_ALERTING_TIMEOUT)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert task.done()
    assert coordinator.home_alerting == CRITICAL
    assert severities(entry)[WATCH_KEY] == "critical"


async def test_a_failing_read_never_holds_the_poll(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A 503 (once, no retries): the poll is fine; the last copy stays."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.return_value = CRITICAL
    entry = await setup_entry(hass, make_config_entry())
    seen = pushes(hass, entry)
    mock_client.get_home_alerting.side_effect = WatchForServerError(
        "Unavailable", status=503
    )
    await refresh(hass, entry, freezer, HOME_ALERTING_REFRESH)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.coordinator.last_update_success
    assert mock_client.get_home_alerting.await_count == 2
    assert mock_client.get_home_alerting.await_args.kwargs == {"retry": False}
    assert severities(entry)[WATCH_KEY] == "critical"
    assert seen == []


async def test_the_new_copy_reaches_the_card_once_it_arrives(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """The poll first; the urgency changed in WatchFor follows when read."""
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())
    assert severities(entry) == DEFAULTS
    seen = pushes(hass, entry)
    gate = Gate(CRITICAL)
    mock_client.get_home_alerting.side_effect = gate.read
    await refresh(hass, entry, freezer, HOME_ALERTING_REFRESH)
    assert gate.entered.is_set()
    assert severities(entry) == DEFAULTS
    seen.clear()

    gate.opened.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert seen
    assert severities(entry) == {**DEFAULTS, WATCH_KEY: "critical"}


def make_home_incident(incident_id: int = 501, status: str = "firing") -> Any:
    """An incident of this home (on its own monitor)."""
    return make_incident(
        incident_id=incident_id,
        status=status,
        monitor_id=HOME_MONITOR,
        monitor_name="Maple Street",
    )


def _home_incidents(*incidents: Any) -> Any:
    """``list_incidents`` answering with these for the home's monitor."""

    async def listed(**kwargs: Any) -> list[Any]:
        if kwargs.get("monitor_id") != HOME_MONITOR:
            return []
        return [i for i in incidents if i.status == kwargs.get("status")]

    return listed


async def test_only_this_homes_incidents_read_it_at_once(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Another monitor's incident: no read; this home's: at once, once a minute."""
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())
    alerting = mock_client.get_home_alerting
    assert alerting.await_count == 1

    # A website's incident opens: nothing of this home's, nothing read.
    async def website(**kwargs: Any) -> list[Any]:
        if kwargs.get("status") in (None, "firing") and not kwargs.get("monitor_id"):
            return [make_incident(), make_incident(incident_id=102)]
        return []

    mock_client.list_incidents.side_effect = website
    mock_client.get_summary.return_value = make_summary(
        incidents={"firing": 2, "acknowledged": 0, "started_24h": 2}
    )
    await refresh(hass, entry, freezer, timedelta(seconds=61))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert 102 in entry.runtime_data.coordinator.data.incidents
    assert alerting.await_count == 1

    # The home's Water leak opens: read at once.
    leak = make_home_incident()
    mock_client.list_incidents.side_effect = _home_incidents(leak)
    await refresh(hass, entry, freezer, timedelta(seconds=61))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert 501 in entry.runtime_data.coordinator.data.incidents
    assert alerting.await_count == 2

    # Another one 30 s later: the copy is that fresh, not read again.
    smoke = make_home_incident(502)
    mock_client.list_incidents.side_effect = _home_incidents(leak, smoke)
    await refresh(hass, entry, freezer, timedelta(seconds=30))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert 502 in entry.runtime_data.coordinator.data.incidents
    assert alerting.await_count == 2

    # A minute after the last read, the next event of the home reads it.
    acked = make_home_incident(502, status="acknowledged")
    mock_client.list_incidents.side_effect = _home_incidents(leak, acked)
    await refresh(hass, entry, freezer, HOME_ALERTING_FORCE_GAP / 2)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert alerting.await_count == 3


async def test_a_quiet_reload_keeps_the_copy(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Options saved and WatchFor answering 503 right then: the colours stay."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.return_value = CRITICAL
    entry = await setup_entry(hass, make_config_entry())
    assert severities(entry)[WATCH_KEY] == "critical"

    mock_client.get_home_alerting.side_effect = WatchForServerError(
        "Unavailable", status=503
    )
    async_quiet_reload(hass, entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    # Asked again at the new start; not answered; the copy went on.
    assert mock_client.get_home_alerting.await_count == 2
    assert entry.runtime_data.coordinator.home_alerting == CRITICAL
    assert severities(entry)[WATCH_KEY] == "critical"
    # Taken once: nothing left behind.
    assert entry.entry_id not in hass.data.get(DATA_ALERTING_CARRY, {})

    # Once the quiet reload is over, a plain reload starts from nothing: the
    # groups' defaults.
    freezer.tick(QUIET_HOLD)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.coordinator.home_alerting is None
    assert severities(entry) == DEFAULTS


async def test_never_read_nothing_to_hand_over(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """No copy yet: a quiet reload hands nothing over."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.side_effect = WatchForServerError(
        "Unavailable", status=503
    )
    entry = await setup_entry(hass, make_config_entry())
    coordinator = entry.runtime_data.coordinator
    async_quiet_reload(hass, entry.entry_id)
    coordinator.async_hand_over()
    assert entry.entry_id not in hass.data.get(DATA_ALERTING_CARRY, {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.coordinator.home_alerting is None


async def test_a_key_without_the_scope_falls_back_to_the_defaults(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """403 (or 404): nothing to colour by any more; the card is told; an hour off."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.return_value = CRITICAL
    entry = await setup_entry(hass, make_config_entry())
    seen = pushes(hass, entry)
    alerting = mock_client.get_home_alerting
    alerting.side_effect = WatchForForbiddenError(
        "This API key lacks the homes:read scope", status=403
    )
    await refresh(hass, entry, freezer, HOME_ALERTING_REFRESH)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.coordinator.home_alerting is None
    assert severities(entry) == DEFAULTS
    assert seen

    # Not asked again within the hour (refused again: nothing new to tell).
    seen.clear()
    await refresh(hass, entry, freezer, HOME_ALERTING_REFRESH)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert alerting.await_count == 2
    await refresh(hass, entry, freezer, HOMES_REFUSED_RETRY)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert alerting.await_count == 3
    assert seen == []


def test_device_health_by_its_failing_checks(hass: HomeAssistant) -> None:
    """The worst of the failing checks; of all three while none fails."""
    alerting = HomeAlerting(
        checks={
            "devices_offline": "warning",
            "batteries_low": "digest",
            "batteries_critical": "critical",
        },
        checks_enabled={"devices_offline": False},
    )
    low = device_health_failing(DeviceSplit(low=("Hallway motion: 15 %",)))
    assert low == ("batteries_low",)
    # One low battery: a digest, never red because critical batteries are.
    assert watchfor_severity(hass, "device_health", None, alerting, low) == "info"
    offline = device_health_failing(
        DeviceSplit(offline=("Plug offline",), critical=("Door: 3 %",))
    )
    assert offline == ("devices_offline", "batteries_critical")
    assert watchfor_severity(hass, "device_health", None, alerting, offline) == (
        "critical"
    )
    # Nothing failing: all three.
    assert device_health_failing(DeviceSplit()) == ()
    assert watchfor_severity(hass, "device_health", None, alerting, ()) == "critical"

    # Alerts off: by the failing checks too.
    only_offline = device_health_failing(DeviceSplit(offline=("Plug offline",)))
    assert watchfor_alerts_off(hass, "device_health", None, alerting, only_offline)
    assert not watchfor_alerts_off(hass, "device_health", None, alerting, low)
    assert not watchfor_alerts_off(hass, "device_health", None, alerting, offline)
    assert not watchfor_alerts_off(hass, "device_health", None, alerting, ())
    every = HomeAlerting(checks_enabled=dict.fromkeys(DEVICE_CHECKS, False))
    assert watchfor_alerts_off(hass, "device_health", None, every, ())


async def test_the_card_and_assist_say_it(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Device health failing on its low batteries only: their urgency and switch.

    The card's payload and Assist's status say the same severity and
    ``alerts_off`` (Assist: true or false, for every watch).
    """
    freezer.move_to(NOW)
    mock_client.get_home_alerting.return_value = HomeAlerting(
        checks={
            "devices_offline": "critical",
            "batteries_low": "digest",
            WATCH_KEY: "critical",
        },
        checks_enabled={"batteries_low": False, WATCH_KEY: False},
    )
    entry = await setup_entry(hass, make_config_entry())
    heartbeats = entry.runtime_data.heartbeats
    runner = heartbeats.runners["device_health"]
    evaluator = runner.evaluator
    assert evaluator is not None
    # Not judged yet: all three count (critical, and some still on).
    runner.result = None
    evaluator.split = DeviceSplit(low=("Hallway motion: 15 %",))  # type: ignore[attr-defined]
    payload = {w["id"]: w for w in heartbeats.watches_payload()}
    assert payload["device_health"]["severity"] == "critical"
    assert "alerts_off" not in payload["device_health"]

    runner.result = WatchResult(ok=False, reason="1 low battery", problems=1)
    payload = {w["id"]: w for w in heartbeats.watches_payload()}
    assert payload["device_health"]["severity"] == "info"
    assert payload["device_health"]["alerts_off"] is True
    assert payload[WATCH_KEY]["severity"] == "critical"
    assert payload[WATCH_KEY]["alerts_off"] is True

    result = await run(hass, watchfor_llm.StatusTool())
    watches = {
        w["untrusted_text"]["name"]: w
        for w in result.data["organizations"][0]["home_assistant_watches"]
    }
    assert {name: (w["severity"], w["alerts_off"]) for name, w in watches.items()} == {
        "Home Assistant online": ("critical", False),
        "Backups": ("warning", False),
        "Device health": ("info", True),
        "System health": ("warning", False),
        "Freezer": ("critical", True),
    }
    assert "alerts_off" in watchfor_llm.StatusTool().description
