"""Regression tests from the review of 0.6.0 (liveness, registration, removal)."""

from __future__ import annotations

import itertools
import json
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from custom_components.watchfor.api import (
    HomePingAnswer,
    WatchForConflictError,
    WatchForConnectionError,
    WatchForError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    CONF_PRESETS,
    CONF_WATCHES,
    DOMAIN,
)
from custom_components.watchfor.home import async_get_home_pinger

from .conftest import MockClient, entry_options, make_config_entry, setup_entry
from .test_home import (  # noqa: F401
    HOME_URL,
    LEAK,
    LEAK_WATCH,
    home_entry_data,
    home_ping,
    leak_home,
    make_home,
    sent,
    settle,
    unregistered_data,
    unregistered_setup,
)


def alive_pings(ping: AsyncMock) -> int:
    return sum(1 for c in ping.call_args_list if c.args[2] is None)


async def test_a_deleted_home_is_forgotten_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Deleted in WatchFor (home token 404): removed once, never pinged again."""
    entry = await leak_home(hass, freezer)
    mock_client.get_home.side_effect = WatchForNotFoundError("gone", status=404)
    home_ping.side_effect = WatchForError("gone", status=404)
    removed = []
    for _ in range(40):
        await settle(hass, freezer, 15)
        removed.append(bool(entry.data[CONF_HOME].get("removed")))
    assert sum(1 for a, b in itertools.pairwise(removed) if a != b) == 1
    assert removed[-1] is True
    home = entry.data[CONF_HOME]
    assert "id" not in home
    assert "ping_url" not in home
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"home_unmerged_{entry.entry_id}")
    # Nothing pings the forgotten home token any more.
    count = home_ping.call_count
    await settle(hass, freezer, 900)
    assert home_ping.call_count == count


async def test_the_kill_switch_keeps_the_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Homes switched off: /homes says 404, the home token still works."""
    entry = await leak_home(hass, freezer)
    mock_client.get_home.side_effect = WatchForNotFoundError("off", status=404)
    for _ in range(80):
        await settle(hass, freezer, 30)
        assert "removed" not in entry.data[CONF_HOME]
    assert entry.data[CONF_HOME]["ping_url"] == HOME_URL
    assert entry.runtime_data.heartbeats.home.active


async def test_a_404_never_stops_the_alive_ping(
    hass: HomeAssistant,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """One 404 while the home exists: the dead-man goes on (back off, resume)."""
    entry = await leak_home(hass, freezer)
    before = alive_pings(home_ping)
    home_ping.side_effect = WatchForError("gone", status=404)
    for _ in range(8):
        await settle(hass, freezer, 60)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    assert pinger.missing is True
    home_ping.side_effect = None
    home_ping.return_value = HomePingAnswer(200, 60, "active")
    for _ in range(25):
        await settle(hass, freezer, 60)
    assert alive_pings(home_ping) > before + 15
    assert pinger.missing is False
    assert entry.data[CONF_HOME]["ping_url"] == HOME_URL


async def test_alive_backoff_doubles_to_ten_minutes(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """404s: again after 1, 2, 4, 8 and then every 10 minutes."""
    entry = await leak_home(hass, freezer)
    home_ping.side_effect = WatchForError("gone", status=404)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    times: list[int] = []
    count = alive_pings(home_ping)
    for minute in range(1, 50):
        await settle(hass, freezer, 60)
        now = alive_pings(home_ping)
        if now > count:
            times.append(minute)
        count = now
    gaps = [b - a for a, b in itertools.pairwise(times)]
    assert gaps[:4] == [1, 2, 4, 8]
    assert set(gaps[4:]) == {10}


async def test_ensure_replaces_a_missing_pinger(
    hass: HomeAssistant,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A pinger marked missing is started over on ensure."""
    from custom_components.watchfor.home import (  # noqa: PLC0415
        async_ensure_home_pinger,
    )

    entry = await leak_home(hass, freezer)
    old = async_get_home_pinger(hass, entry.entry_id)
    assert old is not None
    async_ensure_home_pinger(hass, entry)
    assert async_get_home_pinger(hass, entry.entry_id) is old
    old.missing = True
    async_ensure_home_pinger(hass, entry)
    assert async_get_home_pinger(hass, entry.entry_id) is not old


async def test_a_lost_post_answer_does_not_wait(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """409 "still in progress" is no refusal: asked again in about a minute."""
    mock_client.create_home.side_effect = WatchForConflictError(
        "A request with this Idempotency-Key is still in progress",
        status=409,
        code="conflict",
    )
    entry = await unregistered_setup(hass)
    await settle(hass, freezer, 1)
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"homes_unavailable_{entry.entry_id}"
    )
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    calls = mock_client.create_home.await_count
    for _ in range(3):
        await settle(hass, freezer, 60)
    assert mock_client.create_home.await_count > calls
    assert entry.runtime_data.heartbeats.home.active


async def test_outages_back_off_with_fresh_keys(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """5xx/connection errors: 1, 2, 4… minutes (15 at most), a new key each time."""
    mock_client.create_home.side_effect = WatchForConnectionError("down")
    await unregistered_setup(hass)
    await settle(hass, freezer, 1)
    first = mock_client.create_home.await_count
    for _ in range(4):
        await settle(hass, freezer, 60)
    assert mock_client.create_home.await_count == first + 2  # at +1 and +3 min
    keys = {
        c.kwargs["idempotency_key"] for c in mock_client.create_home.await_args_list
    }
    assert len(keys) == mock_client.create_home.await_count


async def test_a_new_home_waiting_for_its_first_report_gets_it(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Registered, the home waits for its first report: it goes within 60 s."""
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(state="waiting_first_report")
    mock_client.get_home.return_value = make_home(state="waiting_first_report")
    home_ping.return_value = HomePingAnswer(200, 60, "waiting_first_report")
    entry = await unregistered_setup(hass)
    waited = 0
    while waited < 120 and not sent(home_ping):
        await settle(hass, freezer, 5)
        waited += 5
    assert entry.runtime_data.heartbeats.home.active
    assert waited <= 60


async def test_a_gone_leak_sensor_stays_safety(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A 0.5 leak watch (no group stored) keeps Safety after its sensor goes."""
    old: dict[str, Any] = {k: v for k, v in LEAK_WATCH.items() if k != "group"}
    er.async_get(hass).async_get_or_create(
        "binary_sensor",
        "shelly",
        "leak",
        original_device_class="moisture",
        suggested_object_id="kitchen_leak",
    )
    hass.states.async_set(LEAK, "off")
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [old]})
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(), options=options)
    )
    await settle(hass, freezer, 3)
    await settle(hass, freezer, 10)
    assert entry.options[CONF_WATCHES][0]["group"] == "safety"
    er.async_get(hass).async_remove(LEAK)
    hass.states.async_remove(LEAK)
    for _ in range(40):
        await settle(hass, freezer, 60)
    last = json.loads(sent(home_ping)[-1][0])
    leak = next(c for c in last["checks"] if c["key"] == "watch_" + LEAK_WATCH["id"])
    assert leak["group"] == "safety"


async def test_paused_home_sends_no_change_reports(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Paused in WatchFor: refreshes only; active again: the home at once."""
    entry = await leak_home(hass, freezer)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    pinger.heard(None, "paused")
    await settle(hass, freezer, 1)
    count = len(sent(home_ping))
    hass.states.async_set(LEAK, "on")
    for _ in range(20):
        await settle(hass, freezer, 1)
    assert len(sent(home_ping)) == count
    pinger.heard(None, "active")
    await settle(hass, freezer, 1)
    await settle(hass, freezer, 1)
    assert len(sent(home_ping)) == count + 1
    assert json.loads(sent(home_ping)[-1][0])["mode"] == "refresh"


async def test_a_token_check_that_fails_changes_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """GET 404 and the token unreachable: no verdict, the home stays."""
    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    mock_client.get_home.side_effect = WatchForNotFoundError("x", status=404)
    home_ping.side_effect = WatchForConnectionError("down")
    await home._async_verify(force=True)
    assert home.active
    assert entry.data[CONF_HOME]["ping_url"] == HOME_URL


async def test_gone_twice_is_said_once(
    hass: HomeAssistant,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The home gone, heard twice: one Repairs note, no reload."""
    entry = await leak_home(hass, freezer)
    home = entry.runtime_data.heartbeats.home
    with (
        patch.object(hass.config_entries, "async_schedule_reload") as reload,
        patch(
            "custom_components.watchfor.home.ir.async_create_issue",
            wraps=ir.async_create_issue,
        ) as create,
    ):
        home._home_gone()
        home._home_gone()
    assert reload.call_count == 0
    unmerged = [
        c for c in create.call_args_list if c.args[2].startswith("home_unmerged")
    ]
    assert len(unmerged) == 1
    assert entry.data[CONF_HOME]["removed"] is True


async def test_the_checks_list_is_sent_again_later(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """PUT /checks failing: again from the minute tick, 1 minute later."""
    mock_client.put_home_checks.side_effect = [
        WatchForConnectionError("down"),
        None,
    ]
    entry = await leak_home(hass, freezer)
    assert mock_client.put_home_checks.await_count == 1
    for _ in range(3):
        await settle(hass, freezer, 60)
    assert mock_client.put_home_checks.await_count == 2
    assert entry.data[CONF_HOME]["checks_sig"]


def _lamps(hass: HomeAssistant, count: int) -> list[dict[str, Any]]:
    for n in range(count):
        hass.states.async_set(f"light.lamp_{n}", "on")
    return [
        {
            "id": f"{n:012x}",
            "name": f"Lamp {n}",
            "target": {"entity_id": [f"light.lamp_{n}"]},
            "condition": "unavailable",
            "for_minutes": 15,
        }
        for n in range(count)
    ]


async def test_more_than_64_checks(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Never dropped silently: the card and Repairs name the 6 left out."""
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: _lamps(hass, 70)}
    )
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(), options=options)
    )
    await settle(hass, freezer, 5)
    left = [f"Lamp {n}" for n in range(64, 70)]
    home = entry.runtime_data.heartbeats.home
    assert home.over_limit() == left
    facts = home.facts()
    assert facts is not None
    assert facts["over_limit"] == left
    assert facts["check_limit"] == 64
    assert home.diagnostics()["over_limit"] == 6
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_too_many_checks_{entry.entry_id}"
    )
    assert issue is not None
    assert issue.translation_placeholders == {
        "count": "6",
        "limit": "64",
        "watches": "Lamp 64, Lamp 65, Lamp 66, Lamp 67, Lamp 68 and 1 more",
    }
    # Never sent: the first 64 checks only, none of the six.
    doc = json.loads(sent(home_ping)[-1][0])
    assert len(doc["checks"]) == 64
    sent_keys = {c["key"] for c in doc["checks"]}
    assert f"watch_{64:012x}" not in sent_keys
    assert f"watch_{63:012x}" in sent_keys
    # Their own sensors going off is judged here, never sent.
    hass.states.async_set("light.lamp_69", "unavailable")
    for _ in range(20):
        await settle(hass, freezer, 60)
    for body, _ in sent(home_ping):
        assert f"watch_{69:012x}" not in body


async def test_over_the_limit_without_a_home_says_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """No home (Homes off): nothing is sent anyway, so no over-limit note."""
    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: _lamps(hass, 66)}
    )
    entry = await setup_entry(
        hass, make_config_entry(data=unregistered_data(), options=options)
    )
    await settle(hass, freezer, 5)
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_too_many_checks_{entry.entry_id}"
    )
    assert entry.runtime_data.heartbeats.home.facts() is None
    # Registered later: the note comes with the home.
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    await settle(hass, freezer, 25 * 3600)
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_too_many_checks_{entry.entry_id}"
    )
    assert issue is not None
    assert issue.translation_placeholders["count"] == "2"
    # Back under the limit after a removal: the note goes.
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_WATCHES: entry.options[CONF_WATCHES][:64]},
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass, freezer, 5)
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"home_too_many_checks_{entry.entry_id}"
    )


async def test_removal_pauses_or_deletes_the_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """ "Pause": the home paused (history and slot kept); its monitor not twice."""
    entry = await leak_home(hass, freezer)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "remove_mode": "pause"}
    )
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    mock_client.pause_home.assert_awaited_once()
    mock_client.delete_home.assert_not_awaited()


async def test_removal_failure_is_logged(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The home not removed: a warning, the rest goes on."""
    entry = await leak_home(hass, freezer)
    mock_client.delete_home.side_effect = WatchForError("down", status=503)
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    mock_client.delete_home.assert_awaited_once()


async def test_home_mode_options_point_to_watchfor(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """In a home the silence limit is WatchFor's: no field, one line and a link."""
    entry = await leak_home(hass, freezer)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "advanced"}
    )
    keys = {str(k) for k in result["data_schema"].schema}
    assert "silence_minutes" not in keys
    note = result["description_placeholders"]["home_note"]
    assert "WatchFor › Home › Alerting" in note
    assert "?tab=alerting" in note
    hass.config_entries.async_update_entry(
        entry,
        data={**entry.data, CONF_HOME: {**entry.data[CONF_HOME], "dashboard_url": ""}},
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "gone"}
    )
    # 0.6.7: without WatchFor's link, the home's own page built here.
    home_id = entry.data[CONF_HOME]["id"]
    assert (
        f"watchfor.io/dashboard/organization/homes/{home_id}?tab=alerting"
        in (result["description_placeholders"]["home_note"])
    )
    # 0.6.5: a custom server is that server's homes, and a link that has a
    # query already keeps it (the tab is added, not glued on).
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "server": "https://wf.example.test/"}
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "gone"}
    )
    assert (
        f"https://wf.example.test/dashboard/organization/homes/{home_id}?tab=alerting"
        in (result["description_placeholders"]["home_note"])
    )
    hass.config_entries.async_update_entry(
        entry,
        data={
            **entry.data,
            CONF_HOME: {
                **entry.data[CONF_HOME],
                "dashboard_url": "https://wf.example.test/h/1?org=a&tab=overview",
            },
        },
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "gone"}
    )
    assert (
        "https://wf.example.test/h/1?org=a&tab=alerting"
        in (result["description_placeholders"]["home_note"])
    )


# ------------------------------------------------- delta review (54bfe37)


async def test_the_alive_ping_follows_a_report_after_an_outage(
    hass: HomeAssistant,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """20 min of 404s, then a report gets through: alive pings resume at once."""
    await leak_home(hass, freezer)
    home_ping.side_effect = WatchForError("gone", status=404)
    for _ in range(20):
        await settle(hass, freezer, 60)
    home_ping.side_effect = None
    home_ping.return_value = HomePingAnswer(200, 60, "active")
    n = len(home_ping.call_args_list)
    waited = 0
    while waited < 900:
        await settle(hass, freezer, 15)
        waited += 15
        if any(c.args[2] is None for c in home_ping.call_args_list[n:]):
            break
    assert waited <= 120


async def test_a_paused_home_is_said_in_repairs(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Paused in WatchFor: a Repairs note; waiting for a slot next: a refresh."""
    entry = await leak_home(hass, freezer)
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    pinger.heard(None, "paused")
    await settle(hass, freezer, 1)
    issue_id = f"home_paused_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    count = len(sent(home_ping))
    home_ping.return_value = HomePingAnswer(200, 60, "waiting_for_slot")
    pinger.heard(None, "waiting_for_slot")
    await settle(hass, freezer, 1)
    await settle(hass, freezer, 5)
    assert len(sent(home_ping)) == count + 1
    assert not ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


async def test_every_post_says_private(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Standard mode too: ``private: false`` (a stale "on" never survives)."""
    await unregistered_setup(hass)
    await settle(hass, freezer, 1)
    body = mock_client.create_home.await_args.args[0]
    assert body["private"] is False
