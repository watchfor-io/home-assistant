"""0.7 batch 2: 404 and 403 apart, every POST answer heard, System health items.

- POST /homes 404: Homes isn't available (a calm note); 403: this connection
  can't add the home (Repairs offers to reconnect, landing on re-auth).
- Every POST /homes answer (versions, private mode) may say what WatchFor
  did with the old per-watch monitors.
- "Home Assistant online" without a home is never shown as OK.
- System health: the recorder stopped, unexpected restarts, the Supervisor's
  "reboot required" (a line that doesn't count), Z-Wave JS worded like Zigbee.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_API_KEY, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.repairs import (
    process_repair_fix_flow,
    start_repair_fix_flow,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.watchfor.api import (
    HomePingAnswer,
    WatchForForbiddenError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_UNAVAILABLE_MINUTES,
    CONF_WATCHES,
    DOMAIN,
)
from custom_components.watchfor.home import async_get_home_pinger, install_facts
from custom_components.watchfor.home_report import Check, Item
from custom_components.watchfor.report import KIND_INTEGRATION, KIND_REPAIR
from custom_components.watchfor.restarts import RestartTracker, store_key
from custom_components.watchfor.watches import (
    KIND_RESTARTS,
    SystemHealthEvaluator,
    memory_key,
)
from custom_components.watchfor.websocket import build_payload

from .conftest import (
    API_KEY,
    HOME_ID,
    MockClient,
    entry_data,
    entry_options,
    home_data,
    make_config_entry,
    make_home,
    setup_entry,
)
from .test_home import (  # noqa: F401
    home_ping,
    last_report,
    notices,
    settle,
    unregistered_data,
    unregistered_setup,
)
from .test_v061_review import DEVICE_OPTIONS, _battery_device, _owner

# ---------------------------------------------------------------- 404 / 403


def _issue(hass: HomeAssistant, name: str, entry: MockConfigEntry) -> Any:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{name}_{entry.entry_id}")


async def test_a_refused_home_offers_to_reconnect(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """403: its own note (WatchFor's reason), asked daily, never "no homes"."""
    mock_client.create_home.side_effect = WatchForForbiddenError(
        "Only owners and admins can add homes", status=403
    )
    entry = await unregistered_setup(hass)
    home = entry.data[CONF_HOME]
    assert home["blocked"] is True
    assert home["blocked_at"]
    assert home["blocked_reason"] == "Only owners and admins can add homes"
    assert "unavailable" not in home
    issue = _issue(hass, "home_blocked", entry)
    assert issue is not None
    assert issue.is_fixable
    assert issue.translation_key == "home_blocked"
    assert issue.translation_placeholders == {
        "organization": "Acme Home",
        "reason": "Only owners and admins can add homes",
    }
    assert _issue(hass, "homes_unavailable", entry) is None
    channel = entry.runtime_data.heartbeats.home
    assert channel.blocked
    assert not channel.unavailable
    assert channel.diagnostics()["blocked"] is True
    payload = build_payload(hass, None)["entries"][0]
    assert payload["home_blocked"] is True
    assert payload["homes_unavailable"] is False
    # Nothing goes to WatchFor, and no loop: asked again once a day.
    await settle(hass, freezer, 20 * 3600)
    assert home_ping.call_count == 0
    assert mock_client.create_home.await_count == 1
    # A reload: the note is back, still no POST before the day is over.
    ir.async_delete_issue(hass, DOMAIN, f"home_blocked_{entry.entry_id}")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _issue(hass, "home_blocked", entry) is not None
    assert mock_client.create_home.await_count == 1
    # A day later the organization has no homes after all (404): that note,
    # and the refusal is forgotten.
    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    await settle(hass, freezer, 4 * 3600 + 60)
    assert mock_client.create_home.await_count == 2
    assert _issue(hass, "home_blocked", entry) is None
    assert _issue(hass, "homes_unavailable", entry) is not None
    home = entry.data[CONF_HOME]
    assert "blocked" not in home
    assert home["unavailable"] is True
    # And a 403 again: the other way round.
    mock_client.create_home.side_effect = WatchForForbiddenError("no", status=403)
    await settle(hass, freezer, 24 * 3600 + 60)
    assert mock_client.create_home.await_count == 3
    assert _issue(hass, "homes_unavailable", entry) is None
    assert _issue(hass, "home_blocked", entry) is not None
    # It works: the note and the flags go.
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    await settle(hass, freezer, 24 * 3600 + 60)
    assert entry.data[CONF_HOME]["id"] == HOME_ID
    assert _issue(hass, "home_blocked", entry) is None
    assert not any(k.startswith("blocked") for k in entry.data[CONF_HOME])


async def test_a_refusal_without_words_still_says_why(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """An empty 403 message: the note still has a reason."""
    mock_client.create_home.side_effect = WatchForForbiddenError("", status=403)
    entry = await unregistered_setup(hass)
    issue = _issue(hass, "home_blocked", entry)
    assert issue.translation_placeholders["reason"] == "HTTP 403"


async def test_reconnect_takes_a_new_key_here(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """Repairs › Reconnect (an API key): a new key here, checked; never re-auth.

    Home Assistant's re-authentication would add its own "Authentication
    expired" note: none is started, none shows.
    """
    from custom_components.watchfor.api import (  # noqa: PLC0415
        WatchForAuthenticationError,
        WatchForError,
    )

    from .conftest import make_identity  # noqa: PLC0415

    assert await async_setup_component(hass, "repairs", {})
    mock_client.create_home.side_effect = WatchForForbiddenError("no", status=403)
    entry = await unregistered_setup(hass)
    client = await hass_client()
    data = await start_repair_fix_flow(client, DOMAIN, f"home_blocked_{entry.entry_id}")
    assert data["step_id"] == "init"
    assert data["description_placeholders"] == {
        "organization": "Acme Home",
        "reason": "no",
    }
    flow_id = data["flow_id"]
    for failure, error in (
        (WatchForAuthenticationError("revoked"), "invalid_auth"),
        (WatchForError("down", status=503), "cannot_connect"),
        (None, "wrong_organization"),
        (None, "read_only"),
    ):
        mock_client.get_me.side_effect = failure
        mock_client.get_me.return_value = (
            make_identity(org_id="org_other")
            if error == "wrong_organization"
            else make_identity("read")
        )
        data = await process_repair_fix_flow(client, flow_id, {"api_key": "wf_new"})
        assert data["errors"] == {"base": error}
    mock_client.get_me.side_effect = None
    mock_client.get_me.return_value = make_identity()
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    data = await process_repair_fix_flow(client, flow_id, {"api_key": " wf_new "})
    assert data["type"] == "create_entry"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["api_key"] == "wf_new"
    assert "blocked" not in entry.data[CONF_HOME]
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    issues = ir.async_get(hass).issues
    assert not [i for (d, i) in issues if i.startswith("config_entry_reauth")]
    assert ("watchfor", f"home_blocked_{entry.entry_id}") not in issues


async def test_reconnect_a_sign_in_points_to_reconfigure(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """A sign-in: where Reconfigure is (linked); no re-auth, no "expired"."""
    from custom_components.watchfor.const import AUTH_OAUTH, CONF_AUTH_TYPE  # noqa: PLC0415

    assert await async_setup_component(hass, "repairs", {})
    mock_client.create_home.side_effect = WatchForForbiddenError("no", status=403)
    entry = await unregistered_setup(hass)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_AUTH_TYPE: AUTH_OAUTH}
    )
    client = await hass_client()
    data = await start_repair_fix_flow(client, DOMAIN, f"home_blocked_{entry.entry_id}")
    assert data["type"] == "abort"
    assert data["reason"] == "reconnect_reconfigure"
    assert data["description_placeholders"] == {
        "url": "/config/integrations/integration/watchfor"
    }
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    issues = ir.async_get(hass).issues
    assert not [i for (d, i) in issues if i.startswith("config_entry_reauth")]


async def test_reconnect_without_the_entry(hass: HomeAssistant) -> None:
    """The entry is gone meanwhile: nothing to reconnect."""
    from custom_components.watchfor.repairs import ReconnectFlow  # noqa: PLC0415

    flow = ReconnectFlow("gone")
    flow.hass = hass
    result = await flow.async_step_init()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "failed"


async def test_a_new_key_asks_for_the_home_at_once(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """Re-auth with a new key: the refusal of the old one is forgotten."""
    mock_client.create_home.side_effect = WatchForForbiddenError("no", status=403)
    entry = await unregistered_setup(hass)
    assert entry.data[CONF_HOME]["blocked"] is True
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "api_key"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wf_live_newkey_0123456789"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.create_home.await_count == 2
    assert entry.data[CONF_HOME]["id"] == HOME_ID
    assert "blocked" not in entry.data[CONF_HOME]


async def test_a_new_key_without_a_home_adds_no_home_data(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A read-only entry (no home data) keeps having none."""
    mock_client.get_me.return_value = __import__(
        "tests.conftest", fromlist=["make_identity"]
    ).make_identity(scope="read")
    entry = await setup_entry(hass, make_config_entry(data=unregistered_data()))
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["reason"] == "reauth_successful"
    assert CONF_HOME not in entry.data


async def test_setup_refused_says_why_and_offers_two_ways(
    hass: HomeAssistant, mock_client: MockClient, auto_share_names: None
) -> None:
    """403 at setup: WatchFor's reason; finish without a home, or go back.

    Never stuck at the package step with a generic error.
    """
    from .test_onboarding import _watched  # noqa: PLC0415

    mock_client.create_home.side_effect = WatchForForbiddenError(
        "Only owners and admins can add homes <b>here</b>", status=403
    )
    result = await _watched(hass)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "home_refused"
    assert result["menu_options"] == ["refused_finish", "refused_back"]
    assert result["description_placeholders"]["reason"] == (
        "Only owners and admins can add homes \\<b\\>here\\</b\\>"
    )
    assert not hass.config_entries.async_entries(DOMAIN)
    # Back: the start again (another sign-in or key).
    back = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "refused_back"}
    )
    assert back["type"] is FlowResultType.MENU
    assert back["step_id"] == "user"
    hass.config_entries.flow.async_abort(back["flow_id"])
    # Finish without a home: Repairs then offers Reconnect (asked daily).
    result = await _watched(hass)
    done = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "refused_finish"}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["description"] == "created_home_blocked"
    assert "owners and admins" in done["description_placeholders"]["reason"]
    home = done["data"][CONF_HOME]
    assert home["blocked"] is True
    assert home["blocked_at"]
    assert home["blocked_reason"] == "Only owners and admins can add homes <b>here</b>"


# ------------------------------------------------- "Home Assistant online"


async def test_online_without_a_home_is_not_watched(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """No home: "Home Assistant online" is never OK; once registered it is."""
    mock_client.create_home.side_effect = WatchForNotFoundError("no", status=404)
    entry = await unregistered_setup(hass)

    def alive() -> dict[str, Any]:
        watches = build_payload(hass, None)["entries"][0]["watches"]
        return next(w for w in watches if w["id"] == "alive")

    assert alive()["state"] == "unknown"
    assert alive()["pending"] == "no_home"
    assert alive()["last_ping_at"] is None
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    await settle(hass, freezer, 24 * 3600 + 60)
    assert entry.data[CONF_HOME]["id"] == HOME_ID
    assert alive()["state"] == "ok"
    assert "pending" not in alive()


# ------------------------------------------- every POST answer is heard


async def test_the_versions_post_tells_of_paused_monitors(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """0.6.x with a waiting home, first 0.7 start: its versions re-POST says 7."""
    data = entry_data()
    data[CONF_HOME] = home_data(state="waiting_for_slot", sent_facts=["0.6.7", "x"])
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        state="waiting_for_slot", legacy_paused=7
    )
    mock_client.get_home.side_effect = None
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    home_ping.return_value = HomePingAnswer(200, 60, "waiting_for_slot")
    with patch(
        "custom_components.watchfor.home.persistent_notification.async_create"
    ) as create:
        entry = await setup_entry(hass, make_config_entry(data=data))
        await settle(hass, freezer, 1)
        assert entry.data[CONF_HOME]["sent_facts"] == install_facts()
        assert [n[0] for n in notices(create)] == [
            "Your 7 old WatchFor monitors are paused until this home gets a slot."
        ]
        # A later POST answers 0: nothing more.
        mock_client.create_home.return_value = make_home(state="waiting_for_slot")
        # The slot comes: "replaced".
        home_ping.return_value = HomePingAnswer(200, 60, "active")
        pinger = async_get_home_pinger(hass, entry.entry_id)
        assert pinger is not None
        pinger.heard(None, "active")
        await settle(hass, freezer, 1)
        assert notices(create)[-1][0] == (
            "Your 7 old WatchFor monitors were replaced by this home."
        )
        assert len(notices(create)) == 2


async def test_the_private_post_tells_of_paused_monitors(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Private mode switched on: that re-POST's answer is heard too."""
    data = entry_data()
    data[CONF_HOME] = home_data(state="waiting_for_slot", private_sent=False)
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        state="waiting_for_slot", legacy_paused=3
    )
    mock_client.rename_home.return_value = make_home(state="waiting_for_slot")
    home_ping.return_value = HomePingAnswer(200, 60, "waiting_for_slot")
    with patch(
        "custom_components.watchfor.home.persistent_notification.async_create"
    ) as create:
        entry = await setup_entry(
            hass,
            make_config_entry(
                data=data, options=entry_options(**{CONF_PRIVATE_MODE: True})
            ),
        )
        await settle(hass, freezer, 1)
        assert entry.data[CONF_HOME]["private_sent"] is True
        assert [n[0] for n in notices(create)] == [
            "Your 3 old WatchFor monitors are paused until this home gets a slot."
        ]
        home_ping.return_value = HomePingAnswer(200, 60, "active")
        pinger = async_get_home_pinger(hass, entry.entry_id)
        assert pinger is not None
        pinger.heard(None, "active")
        await settle(hass, freezer, 1)
        assert notices(create)[-1][0] == (
            "Your 3 old WatchFor monitors were replaced by this home."
        )


# ------------------------------------------------------- the recorder


def _system(hass: HomeAssistant) -> SystemHealthEvaluator:
    system = SystemHealthEvaluator(hass, "system_health", "System", {})
    system.memory = MagicMock(data={})
    return system


def _recorder(recording: bool = True, migrating: bool = False) -> Any:
    return (
        patch(
            "homeassistant.components.recorder.get_instance",
            return_value=MagicMock(recording=recording),
        ),
        patch(
            "homeassistant.components.recorder.util.async_migration_in_progress",
            return_value=migrating,
        ),
    )


async def test_the_recorder_stopped_recording(hass: HomeAssistant) -> None:
    """Not recording for 10 minutes: a problem; a moment or a migration: no."""
    system = _system(hass)
    now = dt_util.utcnow()
    # No recorder at all: nothing to say.
    assert system.evaluate(now).ok is True
    hass.config.components.add("recorder")
    instance, migration = _recorder(recording=False)
    with instance, migration:
        assert system.evaluate(now).ok is True
        assert system.evaluate(now + timedelta(minutes=9)).ok is True
        result = system.evaluate(now + timedelta(minutes=10))
    assert result.ok is False
    assert result.reason == (
        "Home Assistant stopped saving history — restart it to resume "
        "(history, logbook and Energy have gaps meanwhile)"
    )
    item = next(i for i in result.items if i.integration == "recorder")
    assert item.kind == KIND_INTEGRATION
    assert item.state == "Not recording"
    assert item.since == now
    assert item.icon == "mdi:database-off"
    # A migration holds it (and starts the clock over).
    instance, migration = _recorder(recording=False, migrating=True)
    with instance, migration:
        assert system.evaluate(now + timedelta(minutes=11)).ok is True
    instance, migration = _recorder(recording=False)
    with instance, migration:
        assert system.evaluate(now + timedelta(minutes=12)).ok is True
        assert system.evaluate(now + timedelta(minutes=22)).ok is False
    # Recording again: fine at once.
    instance, migration = _recorder(recording=True)
    with instance, migration:
        assert system.evaluate(now + timedelta(minutes=23)).ok is True


async def test_the_recorder_not_set_up_yet(hass: HomeAssistant) -> None:
    """Loaded but no instance yet: nothing said."""
    system = _system(hass)
    hass.config.components.add("recorder")
    with patch("homeassistant.components.recorder.get_instance", side_effect=KeyError):
        now = dt_util.utcnow()
        assert system.evaluate(now).ok is True
        assert system.evaluate(now + timedelta(minutes=30)).ok is True


async def test_the_recorder_waits_for_the_start_grace(hass: HomeAssistant) -> None:
    """While Home Assistant starts nothing counts, the recorder neither."""
    hass.set_state(CoreState.starting)
    system = _system(hass)
    hass.config.components.add("recorder")
    now = dt_util.utcnow()
    instance, migration = _recorder(recording=False)
    with instance, migration:
        system.ha_started(now)
        # Nothing else held back: OK, the recorder not counted yet.
        assert system.evaluate(now + timedelta(minutes=4)).ok is True
        # The clock starts when the grace is over.
        assert system.evaluate(now + timedelta(minutes=6)).ok is True
        assert system.evaluate(now + timedelta(minutes=15)).ok is True
        assert system.evaluate(now + timedelta(minutes=16)).ok is False
    hass.set_state(CoreState.running)


# ------------------------------------------------- unexpected restarts


def _stored(hass_storage: dict[str, Any], entry_id: str) -> dict[str, Any]:
    data: dict[str, Any] = hass_storage[store_key(entry_id)]["data"]
    return data


async def test_restarts_count_only_unclean_starts(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Fresh: nothing; unclean start: one; a reload: nothing; 24 h window."""
    events: list[Any] = []
    hass.bus.async_listen("logbook_entry", events.append)
    tracker = RestartTracker(hass, "e1")
    # A fresh install (or an upgrade from 0.6.x): nothing stored, no count.
    await tracker.async_start(starting=True)
    assert tracker.unclean == []
    assert _stored(hass_storage, "e1") == {"clean": False, "unclean": []}
    # A crash: the next start finds it unclean.
    await tracker.async_start(starting=True)
    assert len(tracker.unclean) == 1
    await hass.async_block_till_done()
    assert len(events) == 1
    assert events[0].data["domain"] == DOMAIN
    assert events[0].data["name"] == "Home Assistant"
    assert "unexpected stop" in events[0].data["message"]
    # A reload while running never counts, clean or not.
    await tracker.async_start(starting=False)
    assert len(tracker.unclean) == 1
    # Older than 24 hours: forgotten.
    now = dt_util.utcnow()
    assert tracker.recent(now + timedelta(hours=25)) == []
    hass_storage[store_key("e2")] = {
        "version": 1,
        "key": store_key("e2"),
        "data": {
            "clean": True,
            "unclean": [
                (now - timedelta(hours=30)).isoformat(),
                (now - timedelta(hours=2)).isoformat(),
                "not a time",
            ],
        },
    }
    other = RestartTracker(hass, "e2")
    await other.async_start(starting=True)
    assert len(other.unclean) == 1
    assert len(events) == 1


async def test_a_clean_stop_is_saved_at_once(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Home Assistant stops: "clean" is on disk before the stop goes on."""
    tracker = RestartTracker(hass, "e3")
    await tracker.async_start(starting=True)
    assert _stored(hass_storage, "e3")["clean"] is False
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    # Written by the stop itself (never the delayed save).
    assert _stored(hass_storage, "e3")["clean"] is True
    # Unloaded afterwards: nothing written twice.
    with patch.object(tracker._store, "async_save") as save:
        await tracker.async_clean_stop()
    save.assert_not_called()
    # The next start is no unexpected restart.
    again = RestartTracker(hass, "e3")
    await again.async_start(starting=True)
    assert again.unclean == []


async def test_two_unexpected_restarts_are_a_warning(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    """Two within 24 h: a warning in System health (one is a logbook line)."""
    entry = make_config_entry(
        options=entry_options(
            **{CONF_PRESETS: {"alive": True, "system_health": True}, CONF_WATCHES: []}
        )
    )
    entry.add_to_hass(hass)
    now = dt_util.utcnow()
    hass_storage[store_key(entry.entry_id)] = {
        "version": 1,
        "key": store_key(entry.entry_id),
        "data": {"clean": False, "unclean": [(now - timedelta(hours=3)).isoformat()]},
    }
    hass.set_state(CoreState.starting)
    await setup_entry(hass, entry)
    hass.set_state(CoreState.running)
    manager = entry.runtime_data.heartbeats
    assert len(manager.restarts.recent(dt_util.utcnow())) == 2
    system = manager.runners["system_health"].evaluator
    assert isinstance(system, SystemHealthEvaluator)
    # Held while Home Assistant starts, like everything System health says.
    started = dt_util.utcnow()
    system.ha_started(started)
    assert system.evaluate(started).ok is None
    result = system.evaluate(started + timedelta(minutes=6))
    assert result.ok is False
    # The last 24 hours (never "today"); "storage" on Container and Core.
    assert (
        "Home Assistant restarted unexpectedly 2 times in the last 24 hours — "
        "check the power supply or storage"
    ) in result.reason
    item = next(i for i in result.items if i.kind == KIND_RESTARTS)
    assert item.name == "Home Assistant"
    assert item.state == "Restarted unexpectedly 2 times in the last 24 hours"
    assert item.detail == "Check the power supply or storage"
    # Home Assistant OS on a Raspberry Pi: the SD card by name.
    import sys  # noqa: PLC0415
    from types import ModuleType  # noqa: PLC0415

    from custom_components.watchfor.watches import on_sd_card  # noqa: PLC0415

    supervisor = ModuleType("homeassistant.components.hassio")
    supervisor.get_os_info = lambda _: {"board": "rpi4-64"}  # type: ignore[attr-defined]
    with (
        patch.dict(sys.modules, {"homeassistant.components.hassio": supervisor}),
        patch("custom_components.watchfor.watches.is_hassio", return_value=True),
    ):
        on_pi = system.evaluate(started + timedelta(minutes=6))
        assert "check the power supply or SD card" in on_pi.reason
        item = next(i for i in on_pi.items if i.kind == KIND_RESTARTS)
        assert item.detail == "Check the power supply or SD card"
        # Another board (a Green, a NUC): storage.
        supervisor.get_os_info = lambda _: {"board": "green"}  # type: ignore[attr-defined]
        assert on_sd_card(hass) is False
        supervisor.get_os_info = None  # type: ignore[attr-defined]
        assert on_sd_card(hass) is False
    # The card's row kind.
    payload = build_payload(hass, None)["entries"][0]
    assert payload["entry_id"] == entry.entry_id
    # A clean unload: saved at once.
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _stored(hass_storage, entry.entry_id)["clean"] is True
    assert entry.state is ConfigEntryState.NOT_LOADED


def test_restarts_are_counts_and_times_in_private_mode() -> None:
    """Private mode: the row says nothing but its verdict."""
    row = Item(ok=False, name="Home Assistant", kind=KIND_RESTARTS, state="2×")
    assert row.as_dict(battery_check=False, private=True) == {"ok": False}
    shown = row.as_dict(battery_check=False)
    assert shown == {
        "name": "Home Assistant",
        "kind": "restarts",
        "ok": False,
        "state": "2×",
    }
    assert Check  # the home builds these rows into its checks


# ---------------------------------------------- Supervisor reboot notice


async def test_reboot_required_is_a_line_not_a_problem(hass: HomeAssistant) -> None:
    """The Supervisor's "reboot required": listed quietly, never counted."""
    system = _system(hass)
    ir.async_create_issue(
        hass,
        "hassio",
        "0123abcd",
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="issue_system_reboot_required",
    )
    result = system.evaluate(dt_util.utcnow() + timedelta(minutes=20))
    assert result.ok is True
    item = next(i for i in result.items if i.kind == KIND_REPAIR)
    assert item.quiet is True
    assert item.ok is True
    assert item.state == "Reboot required to apply settings"
    assert item.integration == "hassio"


# ----------------------------------------------------------- Z-Wave JS


async def test_z_wave_js_reads_like_zigbee(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    """Z-Wave JS lost its server or stick: an outage, never "moved them"."""
    owner = _owner(hass, "zwave_js", ConfigEntryState.SETUP_RETRY)
    _battery_device(hass, owner, "lock", "80")
    entry = make_config_entry(
        options=entry_options(**DEVICE_OPTIONS, **{CONF_UNAVAILABLE_MINUTES: 5})
    )
    key = memory_key(entry.entry_id, "device_health")
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "loaded": {
                owner.entry_id: (dt_util.utcnow() - timedelta(days=1)).isoformat()
            }
        },
    }
    await setup_entry(hass, entry)
    for _ in range(7):
        await settle(hass, freezer, 60)
    offline = {c["key"]: c for c in last_report(home_ping)["checks"]}["devices_offline"]
    assert offline["status"] == "problem"
    assert offline["summary"].startswith("zwave_js offline since ")
    assert offline["summary"].endswith(
        "(1 device can't report) — check that the Z-Wave JS app or server and "
        "the Z-Wave stick are running"
    )
    assert "Moved them" not in offline["summary"]


@pytest.mark.parametrize("lang", ["lt", "de", "pl"])
async def test_new_texts_in_other_languages(hass: HomeAssistant, lang: str) -> None:
    """The new System health words exist in every language (plural forms)."""
    from custom_components.watchfor import describe  # noqa: PLC0415

    for n in (1, 2, 5, 22):
        assert str(n) in describe.plural(lang, "restarts_unexpected", n)
        assert str(n) in describe.plural(lang, "restarts_item", n)
    assert describe.text(lang, "recorder_not_recording")
    assert "{" not in describe.text(
        lang, "zwave_stuck", integration="Z-Wave JS", since="x", count="1"
    )


# ------------------------------------------- batch 3: names and card kinds


def _named_watch(watch_id: str, name: str, entity_id: str) -> dict[str, Any]:
    return {
        "id": watch_id,
        "name": name,
        "target": {"entity_id": [entity_id]},
        "condition": "state_is",
        "value": "on",
        "for_minutes": 0,
        "severity": "critical",
    }


@pytest.mark.parametrize(
    ("lang", "leak", "problem", "health"),
    [
        ("lt", "Vandens nuotėkis", "Prietaisas praneša apie gedimą", "Prietaisų būklė"),
        ("de", "Wasserleck", "Haushaltsgerät meldet ein Problem", "Gerätezustand"),
    ],
)
async def test_default_names_follow_the_language(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    lang: str,
    leak: str,
    problem: str,
    health: str,
) -> None:
    """A watch made from a suggestion speaks the language; a renamed one not.

    WatchFor keeps getting the stored names (its rules are named after them).
    """
    hass.config.language = lang
    for entity_id in (
        "binary_sensor.leak",
        "binary_sensor.washer",
        "binary_sensor.kitchen",
    ):
        hass.states.async_set(entity_id, "off")
    options = entry_options(
        **{
            CONF_PRESETS: {"alive": True, "device_health": True},
            CONF_WATCHES: [
                # Made in English, then in Lithuanian, and one renamed.
                _named_watch("aaaaaaaaaaaa", "Water leak", "binary_sensor.leak"),
                _named_watch(
                    "bbbbbbbbbbbb",
                    "Prietaisas praneša apie gedimą",
                    "binary_sensor.washer",
                ),
                _named_watch("cccccccccccc", "Kitchen leak", "binary_sensor.kitchen"),
            ],
        }
    )
    entry = await setup_entry(hass, make_config_entry(options=options))
    names = {
        w["id"]: w["name"] for w in build_payload(hass, None)["entries"][0]["watches"]
    }
    assert names["watch_aaaaaaaaaaaa"] == leak
    assert names["watch_bbbbbbbbbbbb"] == problem
    assert names["watch_cccccccccccc"] == "Kitchen leak"
    assert names["device_health"] == health
    # The binary sensor of a watch carries the shown name.
    registry = __import__(
        "homeassistant.helpers.entity_registry", fromlist=["async_get"]
    ).async_get(hass)
    leak_entity = next(
        e
        for e in registry.entities.values()
        if e.config_entry_id == entry.entry_id
        and e.unique_id.endswith("_watch_watch_aaaaaaaaaaaa")
    )
    assert leak_entity.original_name == leak
    # WatchFor still gets the names as stored.
    await settle(hass, freezer, 5)
    checks = {c["key"]: c for c in last_report(home_ping)["checks"]}
    assert checks["watch_cccccccccccc"]["name"] == "Kitchen leak"
    stored = {c["name"] for c in checks.values()}
    assert "Water leak" in stored
    assert "Prietaisas praneša apie gedimą" in stored


def test_watch_name_keeps_what_the_person_typed(hass: HomeAssistant) -> None:
    """Only a suggestion's default name in some language is translated."""
    from custom_components.watchfor.discovery import watch_name  # noqa: PLC0415

    hass.config.language = "de"
    assert watch_name(hass, "  Water leak ") == "Wasserleck"
    assert watch_name(hass, "Freezer too warm") == "Gefrierschrank zu warm"
    assert watch_name(hass, "My water leak") == "My water leak"
    hass.config.language = "en"
    assert watch_name(hass, "Wasserleck") == "Water leak"


def test_the_recorder_and_restarts_rows_have_their_own_card_kind() -> None:
    """The card never counts the recorder as a failing integration."""
    from custom_components.watchfor.report import (  # noqa: PLC0415
        ReportItem,
        card_items,
    )

    rows = card_items(
        [
            ReportItem(
                kind=KIND_INTEGRATION,
                ok=False,
                name="Recorder",
                integration="recorder",
            ),
            ReportItem(kind=KIND_INTEGRATION, ok=False, name="Hue", integration="hue"),
            ReportItem(kind=KIND_RESTARTS, ok=False, name="Home Assistant", value=2),
        ]
    )
    assert [r["kind"] for r in rows] == ["recorder", "integration", "restarts"]
    assert rows[2]["value"] == 2
