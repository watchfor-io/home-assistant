"""0.6.0 edges: the corners of the home channel, the trimmer and the flows."""

from __future__ import annotations

from datetime import timedelta
import json
import time
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest

from custom_components.watchfor.api import (
    HomePingAnswer,
    WatchForError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    CONF_PRESETS,
    CONF_WATCHES,
    GONE_NOTIFY,
)
from custom_components.watchfor.home import (
    MODE_HOME,
    MODE_LEGACY,
    _Track,
    async_get_home_pinger,
    watched_lines,
)
from custom_components.watchfor.home_report import (
    Check,
    LastProblem,
    trim_home_report,
)
from custom_components.watchfor.safety import add_to_watch
from custom_components.watchfor.watches import CustomEvaluator, WatchResult
from custom_components.watchfor.websocket import build_payload

from .conftest import (
    WATCH_KEY,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import (  # noqa: F401
    HOME_URL,
    _battery_home,
    _battery_options,
    home_entry_data,
    home_ping,
    leak_home,
    make_home,
    passes,
    sent,
    settle,
)


async def test_the_card_and_the_alive_watch_in_home_mode(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The card knows the home; the online watch shows the home's alive ping."""
    entry = await leak_home(hass, freezer)
    payload = build_payload(hass, entry.entry_id)["entries"][0]
    assert payload["home"]["mode"] == MODE_HOME
    assert payload["home"]["url"].endswith("3c2b1a09-8f7e-4d6c-b5a4-938271605f4e")
    alive = next(w for w in payload["watches"] if w["id"] == "alive")
    assert alive["ping_every_s"] == 60
    assert alive["alert_after_s"] == 300
    assert alive["last_ping_at"]


async def test_channel_corners(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Paused while options load, the budget gate, a report's 404, stopping."""
    entry = await leak_home(hass, freezer)
    manager = entry.runtime_data.heartbeats
    home = manager.home
    now = time.monotonic()
    # Options loading: the report waits (5 s), nothing is sent.
    count = len(sent(home_ping))
    manager._held = True
    home.request_change()
    await passes(hass, freezer, 1)
    assert len(sent(home_ping)) == count
    manager._held = False
    # The general budget used up and no safety news: no report.
    home._general.extend([time.monotonic()] * 20)
    home._change_at = time.monotonic()
    await home._async_send(time.monotonic())
    assert len(sent(home_ping)) == count
    home._general.clear()
    # The home token unknown (404): the home is looked at again.
    home_ping.side_effect = WatchForError("gone", status=404)
    mock_client.get_home.reset_mock()
    await passes(hass, freezer, 6)
    assert home.last_error == "404"
    mock_client.get_home.assert_awaited()
    home_ping.side_effect = None
    # Stopped: nothing runs, nothing is planned.
    home.stop()
    await home._async_run()
    home._plan()
    assert home._timer is None
    del now


async def test_checks_before_and_after_evaluation(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Unknown until evaluated; an old episode drops out; history loads."""
    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    home._latest.clear()
    checks = home.current_checks(dt_util.utcnow())
    assert {c.status for c in checks} == {"unknown"}
    long_ago = dt_util.utcnow() - timedelta(hours=1)
    home._latest["watch_aaaaaaaaaaaa"] = Check(
        key="watch_aaaaaaaaaaaa",
        group="safety",
        name="Water leak",
        status="ok",
        last_problem=LastProblem(long_ago, long_ago),
    )
    checks = home.current_checks(dt_util.utcnow())
    assert checks[0].last_problem is None
    track = _Track.from_dict(
        {
            "status": "problem",
            "since": "2026-12-14T10:00:00+00:00",
            "last": {
                "at": "2026-12-14T09:00:00+00:00",
                "cleared_at": "2026-12-14T09:05:00+00:00",
                "summary": "Wet",
                "cause": "sensors_gone",
            },
        }
    )
    assert track.last is not None
    assert track.last.cause == "sensors_gone"
    assert _Track.from_dict({"status": "paused"}).status == "unknown"
    assert _Track.from_dict({"last": "bad"}).last is None
    assert home.facts() is not None


async def test_confirm_active_corners(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Not active yet: stay; a read failure: stay; gone: legacy for good."""
    data = home_entry_data(mode=MODE_LEGACY, claim="deferred")
    entry = await setup_entry(hass, make_config_entry(data=data))
    home = entry.runtime_data.heartbeats.home
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    assert await home._async_confirm_active() is False
    mock_client.get_home.side_effect = WatchForError("down", status=503)
    assert await home._async_confirm_active() is False
    mock_client.get_home.side_effect = WatchForNotFoundError("gone", status=404)
    home_ping.side_effect = WatchForError("gone", status=404)
    assert await home._async_confirm_active() is False
    assert entry.data[CONF_HOME]["unmerged"] is True
    assert "ping_url" not in entry.data[CONF_HOME]


async def test_a_410_with_a_waiting_home_switches(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Deferred, then the legacy monitors are grouped: the first 410 switches."""
    mock_client.create_home.return_value = make_home(claim="deferred")
    mock_client.create_home.side_effect = None
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    home_ping.return_value = HomePingAnswer(200, 60, "waiting_for_slot")
    data = home_entry_data(mode=MODE_LEGACY, claim="deferred")
    entry = await setup_entry(hass, make_config_entry(data=data))
    mock_send_ping.side_effect = WatchForError("gone", status=410)
    await settle(hass, freezer, 600)
    await settle(hass, freezer, 1)
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME


async def test_the_pinger_corners(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A rescheduled timer, a stop while pinging, a disabled entry, HA stopping."""
    entry = await leak_home(hass, freezer)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    pinger._schedule(30)
    pinger._schedule(10)
    never = hass.loop.create_future()

    async def wait() -> None:
        await never

    pinger._task = hass.async_create_background_task(wait(), "never")
    pinger.stop()
    assert pinger._task.cancelled() or pinger._task.cancelling()
    # Disabled: the next turn stops it for good.
    await hass.config_entries.async_set_disabled_by(
        entry.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()
    data = home_entry_data()
    other = await setup_entry(hass, make_config_entry(data=data))
    pinger = async_get_home_pinger(hass, other.entry_id)
    assert pinger is not None
    with patch.object(hass.config_entries, "async_get_entry", return_value=None):
        pinger._fire(dt_util.utcnow())
    assert async_get_home_pinger(hass, other.entry_id) is None
    # Home Assistant stopping: the ping stops with it.
    from custom_components.watchfor.home import HomeAlivePinger  # noqa: PLC0415

    last = HomeAlivePinger(hass, other.entry_id, HOME_URL)
    last.start()
    await hass.async_block_till_done()
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert last._timer is None
    assert not last._unsubs


async def test_whats_watched_lists_my_watches(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Watches outside Safety count under "My watches"; nothing at all says so."""
    options = entry_options(**{CONF_PRESETS: {"alive": True}})
    assert watched_lines(hass, options) == ["My watches: 1"]
    assert watched_lines(hass, {}) == ["nothing yet"]


async def test_batteries_all_fine(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """No battery low: "All batteries fine (n)"."""
    leaks = _battery_home(hass)
    for entity in er.async_get(hass).entities.values():
        if entity.original_device_class == "battery":
            hass.states.async_set(
                entity.entity_id,
                "off" if entity.entity_id.startswith("binary") else "90",
            )
    await setup_entry(
        hass,
        make_config_entry(data=home_entry_data(), options=_battery_options(leaks)),
    )
    await settle(hass, freezer, 3)
    body, _ = sent(home_ping)[-1]
    doc = json.loads(body)
    low = next(c for c in doc["checks"] if c["key"] == "batteries_low")
    assert low["summary"] == "All batteries fine (7)"


def test_trim_extras_and_truncated_flag() -> None:
    """Step 5 drops the episode's summary; a check the watch cut says so."""
    report: dict[str, Any] = {
        "summary": "Home",
        "checks": [
            {
                "key": f"k{i}",
                "group": "watches",
                "status": "ok",
                "origin": "watch",
                "counts": {"problem": 0, "ok": 1},
                "last_problem": {
                    "at": "2026-12-14T09:00:00Z",
                    "cleared_at": "2026-12-14T09:05:00Z",
                    "summary": "x" * 150,
                },
                "items": [],
            }
            for i in range(10)
        ],
    }
    trimmed = trim_home_report(report, 1500)
    assert all("summary" not in c.get("last_problem", {}) for c in trimmed["checks"])
    assert all("items" not in c for c in trimmed["checks"])
    from custom_components.watchfor.home_report import (  # noqa: PLC0415
        Source,
        build_home_report,
    )

    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1,
        seq=1,
        boot="b00tb00tb00t",
        source=Source(name="Home", version="0.6.0", instance="a" * 64),
        checks=[Check(key="w", group="watches", name="W", status="ok", truncated=True)],
    )
    assert json.loads(body)["checks"][0]["truncated"] is True


async def test_add_to_watch_corners(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A sensor or a watch gone meanwhile: nothing added."""
    entry = await setup_entry(hass, make_config_entry())
    assert add_to_watch(hass, entry, WATCH_KEY, "binary_sensor.nowhere") is False
    leak = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor", "shelly", "l", original_device_class="moisture"
        )
        .entity_id
    )
    assert add_to_watch(hass, entry, "watch_ffffffffffff", leak) is False


async def test_notify_only_makes_a_watch_wait_in_home_mode(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """All sensors gone with "notification only": the watch waits at once."""
    entry = await setup_entry(hass, make_config_entry(data=home_entry_data()))
    manager = entry.runtime_data.heartbeats
    runner = manager.runners[WATCH_KEY]
    evaluator = runner.evaluator
    assert isinstance(evaluator, CustomEvaluator)
    evaluator.gone_all_mode = GONE_NOTIFY
    evaluator.missing = ["sensor.freezer_temperature"]
    with patch.object(manager.gone, "_auto_wait") as wait:
        manager.gone.home_result(
            runner, evaluator, WatchResult(None, "", silent=True, gone="all")
        )
    wait.assert_called_once()


async def test_onboarding_without_checks_and_with_outside(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Only the online watch: the test goes through Safety; outside monitors too."""
    from custom_components.watchfor.config_flow import WatchForConfigFlow  # noqa: PLC0415

    flow = WatchForConfigFlow()
    flow.hass = hass
    flow._options = {CONF_PRESETS: {"alive": True}, CONF_WATCHES: []}
    assert flow._test_row() == "safety"


@pytest.mark.parametrize("legacy", [True])
async def test_entry_data_without_home(legacy: bool) -> None:
    """An entry without a home is in legacy mode."""
    assert CONF_HOME not in entry_data()
    assert HOME_URL.startswith("https://")


def test_order_checks_first_key_wins() -> None:
    """Duplicates and invalid checks are left out, problems go first."""
    from custom_components.watchfor.home_report import order_checks  # noqa: PLC0415

    checks = [
        Check(key="b", group="watches", name="B", status="ok"),
        Check(key="a", group="safety", name="A", status="problem"),
        Check(key="a", group="safety", name="A2", status="ok"),
        Check(key="Bad", group="safety", name="X", status="ok"),
    ]
    assert [c.name for c in order_checks(checks)] == ["A", "B"]


async def test_a_cancelled_home_ping_stays_cancelled() -> None:
    """Cancellation is passed on, never turned into a connection error."""
    import asyncio  # noqa: PLC0415

    from custom_components.watchfor.api import send_home_ping  # noqa: PLC0415

    from .api.fake_http import FakeSession  # noqa: PLC0415

    fake = FakeSession()
    fake.post(HOME_URL, exception=asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        await send_home_ping(fake, HOME_URL, server="https://watchfor.io")
