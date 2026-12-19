"""0.6.0 onboarding: one home at setup, "What's watched", test alert, routes."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.watchfor import config_flow
from custom_components.watchfor.api import (
    HomeAlertRoute,
    HomeRecipient,
    HomeTestResult,
    WatchForError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import AUTH_OAUTH, CONF_AUTH_TYPE, CONF_HOME

from .conftest import HOME_DASHBOARD, HOME_ID, MockClient, make_home
from .test_config_flow import _api_key_to_package

pytestmark = pytest.mark.usefixtures("auto_share_names")

NEW = datetime(2099, 1, 1, tzinfo=UTC)
PLAY = "https://play.google.com/store/apps/details?id=io.watchfor.android"
PACKAGE = {
    "alive": True,
    "backups": True,
    "device_health": True,
    "system_health": True,
    "show_monitors": True,
}


@pytest.fixture(autouse=True)
def mock_setup_entry() -> Generator[AsyncMock]:
    """Do not set up the entry the flow creates."""
    with patch(
        "custom_components.watchfor.async_setup_entry", return_value=None
    ) as setup:
        yield setup


@pytest.fixture
def homes(mock_client: MockClient) -> MockClient:
    """POST /homes answers a new home."""
    mock_client.create_home.side_effect = None
    # Made by this setup's POST (201).
    mock_client.create_home.return_value = make_home(
        state="waiting_first_report",
        created_at=NEW,
        created=True,
        # It sets up email, Telegram and the app from here (0.6.7).
        features=("alert_route",),
    )
    mock_client.get_home_alert_route.side_effect = None
    mock_client.get_home_alert_route.return_value = HomeAlertRoute(
        (HomeRecipient("email", "o***@gmail.com"),), nobody_told=False
    )
    return mock_client


async def _watched(hass: HomeAssistant, *, oauth: bool = True, **package: Any) -> Any:
    """To the "what's watched" menu (as a sign-in: email is offered)."""
    result = await _api_key_to_package(hass)
    if oauth:
        flow = hass.config_entries.flow._progress[result["flow_id"]]
        flow._entry_data[CONF_AUTH_TYPE] = AUTH_OAUTH
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE, **package}
    )


async def _choose(hass: HomeAssistant, result: Any, step: str) -> Any:
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def test_one_click_setup_shows_whats_watched(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """A home at once, no monitor per watch; counts and recipient; finish link."""
    registry = er.async_get(hass)
    leak = registry.async_get_or_create(
        "binary_sensor", "shelly", "leak", original_device_class="moisture"
    )
    hass.states.async_set(leak.entity_id, "off")
    result = await _api_key_to_package(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE, "suggestions": ["leak"]}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "watched"
    # An API key has no email of its own: never offered (WatchFor refuses it).
    assert result["menu_options"] == ["finish", "test_alert", "telegram", "app"]
    placeholders = result["description_placeholders"]
    assert "- Safety: 1 leak sensor" in placeholders["watched"]
    assert "- Devices:" in placeholders["watched"]
    assert "backups, updates and repairs" in placeholders["watched"]
    assert placeholders["recipient"] == "Alerts go to o\\*\\*\\*\\@gmail.com."
    assert placeholders["result"] == ""
    homes.create_monitor.assert_not_awaited()
    body = homes.create_home.await_args.args[0]
    assert "claim" not in body
    assert {c["key"] for c in body["checks"]} >= {"devices_offline", "backups"}

    result = await _choose(hass, result, "finish")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_home"
    assert result["description_placeholders"]["home_url"] == HOME_DASHBOARD
    # No monitor per watch: the home is all there is (one mode, 0.7.0).
    assert "heartbeats" not in result["data"]
    home = result["data"][CONF_HOME]
    assert home["id"] == HOME_ID
    assert home["ping_url"] == make_home().ping_url
    assert not {"claim", "legacy_removed", "legacy_paused"} & set(home)
    # 0.6.x's word for it, for a downgrade (0.7 never reads it).
    assert home["mode"] == "home"
    assert result["options"]["watches"][0]["group"] == "safety"


async def test_test_alert_and_email(hass: HomeAssistant, homes: MockClient) -> None:
    """The test alert says where it went; email is one click."""
    result = await _watched(hass)
    homes.home_test_alert.return_value = (
        HomeTestResult("email", "Email (o***@gmail.com)", True, None),
        HomeTestResult("slack", "", False, "invalid token"),
    )
    result = await _choose(hass, result, "test_alert")
    assert result["step_id"] == "watched"
    assert result["description_placeholders"]["result"] == (
        "> Test alert sent: Email (o\\*\\*\\*\\@gmail.com)"
    )
    # No Safety check here: the test goes through devices offline.
    assert homes.home_test_alert.await_args.args == (HOME_ID, "devices_offline")
    homes.home_test_alert.return_value = (
        HomeTestResult("slack", "", False, "invalid token"),
    )
    result = await _choose(hass, result, "test_alert")
    assert "invalid token" in result["description_placeholders"]["result"]
    homes.home_test_alert.return_value = ()
    result = await _choose(hass, result, "test_alert")
    assert "Nobody would get it" in result["description_placeholders"]["result"]
    homes.home_test_alert.side_effect = WatchForError("too many tests", status=429)
    result = await _choose(hass, result, "test_alert")
    assert "too many tests" in result["description_placeholders"]["result"]

    homes.start_home_alert_route.return_value = {
        "kind": "email",
        "status": "ready",
        "to": "o***@gmail.com",
    }
    result = await _choose(hass, result, "email")
    assert result["description_placeholders"]["result"] == (
        "> Alerts go to o\\*\\*\\*\\@gmail.com."
    )
    homes.start_home_alert_route.side_effect = WatchForError("nope", status=500)
    result = await _choose(hass, result, "email")
    assert "nope" in result["description_placeholders"]["result"]


async def test_nobody_told_and_route_unknown(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Nobody would hear of it: the screen says so; a failed read says nothing."""
    homes.get_home_alert_route.return_value = HomeAlertRoute((), nobody_told=True)
    result = await _watched(hass)
    assert (
        "**Nobody would be told yet.**"
        in (result["description_placeholders"]["recipient"])
    )
    # One-click email first; its label is the one the line names.
    assert result["menu_options"][0] == "email"
    homes.get_home_alert_route.side_effect = WatchForError("down", status=503)
    result = await _choose(hass, result, "test_alert")
    assert result["description_placeholders"]["recipient"] == ""
    assert result["menu_options"][0] == "finish"


@pytest.mark.parametrize(
    "lang", ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]
)
def test_the_nobody_line_names_the_email_option(lang: str) -> None:
    """ "Nobody would be told" quotes the email option's label exactly."""
    import json  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    from custom_components.watchfor import describe  # noqa: PLC0415

    folder = Path(config_flow.__file__).parent / "translations"
    strings = json.loads((folder / f"{lang}.json").read_text())
    label = strings["config"]["step"]["watched"]["menu_options"]["email"]
    assert label in describe.text(lang, "home_nobody")
    assert label in describe.text(lang, "home_test_none")


async def test_the_app(hass: HomeAssistant, homes: MockClient) -> None:
    """An install link and a QR code, then back to the menu."""
    result = await _watched(hass)
    qr = f"https://watchfor.io/api/v1/homes/{HOME_ID}/alert-route/app-qr.png"
    homes.start_home_alert_route.return_value = {
        "kind": "app",
        "status": "pending",
        "play_url": PLAY,
        "qr_url": qr,
    }
    result = await _choose(hass, result, "app")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "app"
    assert result["description_placeholders"]["play_url"] == PLAY
    # Read with this connection's key and shown inline (never a broken link).
    assert result["description_placeholders"]["qr"].endswith(
        "](data:image/png;base64,iVBORw0KGgpxcg==)"
    )
    homes.get_home_app_qr.assert_awaited_with(HOME_ID)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "watched"
    # A QR image from anywhere else is never shown; the Play link still is.
    homes.start_home_alert_route.return_value = {
        "play_url": PLAY,
        "qr_url": qr.replace("watchfor.io", "evil.example"),
    }
    result = await _choose(hass, result, "app")
    assert result["description_placeholders"]["qr"] == ""
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    # Another app's page: nothing opens.
    homes.start_home_alert_route.return_value = {
        "play_url": "https://play.google.com/store/apps/details?id=com.evil",
        "qr_url": qr,
    }
    result = await _choose(hass, result, "app")
    assert result["step_id"] == "watched"
    assert "doesn't open" in result["description_placeholders"]["result"]
    homes.start_home_alert_route.side_effect = WatchForError("no app", status=409)
    result = await _choose(hass, result, "app")
    assert result["step_id"] == "watched"
    assert "no app" in result["description_placeholders"]["result"]


async def test_telegram_pairing(hass: HomeAssistant, homes: MockClient) -> None:
    """The bot link; we wait until Telegram is among the recipients."""
    result = await _watched(hass)
    homes.start_home_alert_route.return_value = {
        "kind": "telegram",
        "status": "pending",
        "link": "https://t.me/WatchForAlertsBot?start=abc123",
        "expires_at": "2026-12-14T19:05:00Z",
    }
    homes.get_home_alert_route.side_effect = [
        WatchForError("blip", status=503),
        HomeAlertRoute((HomeRecipient("email", "o***"),), nobody_told=False),
        HomeAlertRoute(
            (HomeRecipient("email", "o***"), HomeRecipient("telegram", "@me")),
            nobody_told=False,
        ),
        HomeAlertRoute((HomeRecipient("telegram", "@me"),), nobody_told=False),
    ]
    with patch.object(config_flow, "TELEGRAM_POLL_SECONDS", 0):
        result = await _choose(hass, result, "telegram")
        assert result["type"] is FlowResultType.SHOW_PROGRESS
        assert result["description_placeholders"]["link"].startswith("https://t.me/")
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
    # The finished wait moves on by itself (progress done → the menu).
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "watched"
    assert "Telegram is connected" in result["description_placeholders"]["result"]


async def test_telegram_not_paired_in_time(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Five minutes without Telegram: back to the menu, it can be done later."""
    result = await _watched(hass)
    homes.start_home_alert_route.return_value = {
        "link": "https://t.me/WatchForAlertsBot?start=y"
    }
    with (
        patch.object(config_flow, "TELEGRAM_POLL_SECONDS", 0),
        patch.object(config_flow, "TELEGRAM_WAIT_SECONDS", 0.05),
    ):
        result = await _choose(hass, result, "telegram")
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert "not connected yet" in result["description_placeholders"]["result"]
    homes.start_home_alert_route.side_effect = WatchForError("no bot", status=503)
    result = await _choose(hass, result, "telegram")
    assert result["step_id"] == "watched"
    assert "no bot" in result["description_placeholders"]["result"]
    # A link that isn't the contract's t.me form never opens.
    homes.start_home_alert_route.side_effect = None
    homes.start_home_alert_route.return_value = {
        "link": "https://evil.example/t.me/bot?start=y"
    }
    result = await _choose(hass, result, "telegram")
    assert result["step_id"] == "watched"
    assert "doesn't open" in result["description_placeholders"]["result"]


async def test_no_homes_for_the_organization(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """``POST /homes`` 404: an entry without a home, asked again daily."""
    mock_client.create_home.side_effect = WatchForNotFoundError("Not found", status=404)
    result = await _watched(hass)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_no_home"
    home = result["data"][CONF_HOME]
    assert home["unavailable"] is True
    assert home["unavailable_at"]
    assert "id" not in home
    # Never a monitor per watch.
    mock_client.create_monitor.assert_not_awaited()


@pytest.mark.parametrize(
    "answer",
    [
        {"return_value": make_home(ping_url="")},
        {"return_value": make_home(id="")},
        {"side_effect": WatchForError("down", status=503)},
        {"side_effect": WatchForError("refused", status=400)},
    ],
)
async def test_no_home_now_asks_to_submit_again(
    hass: HomeAssistant, mock_client: MockClient, answer: dict[str, Any]
) -> None:
    """An outage, a refusal or an answer without a token: nothing made, again.

    Not "no homes" (that is 404 only): the package form comes back with
    the choices kept, and the next submit sets the home up.
    """
    mock_client.create_home.side_effect = answer.get("side_effect")
    if "return_value" in answer:
        mock_client.create_home.return_value = answer["return_value"]
    result = await _watched(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "package"
    assert result["errors"] == {"base": "cannot_connect"}
    mock_client.create_monitor.assert_not_awaited()
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], PACKAGE)
    assert result["step_id"] == "watched"
    result = await _choose(hass, result, "finish")
    assert result["data"][CONF_HOME]["id"] == HOME_ID


async def test_outside_checks_with_a_home(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Reachable from outside: the HTTPS and certificate monitors come too."""
    await hass.config.async_update(external_url="https://home.example.com")
    homes.run_diagnostic.return_value = {"success": True}
    homes.list_locations.return_value = {
        "data": [{"id": "eu-1", "region": "Europe", "country_code": "DE"}]
    }
    result = await _api_key_to_package(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE, "check_reachable": True}
    )
    assert result["step_id"] == "outside"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"outside_checks": True}
    )
    assert result["step_id"] == "watched"
    assert homes.create_monitor.await_count == 2
    result = await _choose(hass, result, "finish")
    assert result["description"] == "created_home_more"
    assert len(result["data"]["outside_monitors"]) == 2
    assert result["description_placeholders"]["created"].count("•") == 2


async def test_a_fresh_key_per_setup(hass: HomeAssistant, homes: MockClient) -> None:
    """The setup's Idempotency-Key is this flow's: a later setup asks afresh."""
    result = await _watched(hass)
    first = homes.create_home.await_args.kwargs["idempotency_key"]
    hass.config_entries.flow.async_abort(result["flow_id"])
    await _watched(hass)
    second = homes.create_home.await_args.kwargs["idempotency_key"]
    assert first != second


async def test_closing_almost_done_removes_the_home(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Closed before "Finish setup": no orphan home stays in WatchFor."""
    result = await _watched(hass)
    assert result["step_id"] == "watched"
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    homes.delete_home.assert_awaited_once_with(HOME_ID)


async def test_closing_survives_a_failed_removal(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """The removal failing is only logged."""
    homes.delete_home.side_effect = WatchForError("down", status=503)
    result = await _watched(hass)
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    homes.delete_home.assert_awaited_once()


async def test_finishing_keeps_the_home(hass: HomeAssistant, homes: MockClient) -> None:
    """ "Finish setup" makes the entry; the home stays."""
    result = await _watched(hass)
    result = await _choose(hass, result, "finish")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    homes.delete_home.assert_not_awaited()


async def test_no_free_home_waits_as_a_home(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Over the plan's homes: the home waits for a slot, still one home."""
    homes.create_home.return_value = make_home(state="waiting_for_slot")
    result = await _watched(hass)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "watched"
    assert (
        "waits for a free home slot" in result["description_placeholders"]["headline"]
    )
    result = await _choose(hass, result, "finish")
    assert result["description"] == "created_home"
    homes.create_monitor.assert_not_awaited()
    home = result["data"][CONF_HOME]
    assert home["state"] == "waiting_for_slot"
    assert home["id"] == HOME_ID
    await hass.async_block_till_done()
    homes.delete_home.assert_not_awaited()


async def test_old_monitors_are_kept_to_be_told(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """WatchFor removed (or paused) this install's old monitors: kept to tell."""
    homes.create_home.return_value = make_home(legacy_removed=3, legacy_paused=2)
    result = await _choose(hass, await _watched(hass), "finish")
    home = result["data"][CONF_HOME]
    assert home["legacy_removed"] == 3
    assert home["legacy_paused"] == 2


async def test_the_package_speaks_of_one_home(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Homes on: "the whole home is one monitor", and no monitor count limit."""
    from .conftest import make_plan  # noqa: PLC0415

    homes.get_plan.return_value = make_plan(max_monitors=6)
    result = await _api_key_to_package(hass)
    assert (
        "whole home is one monitor" in (result["description_placeholders"]["plan_line"])
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], PACKAGE)
    # Not "plan_limit": the home is one monitor, however many watches.
    assert result["step_id"] == "watched"


async def test_closing_leaves_a_home_that_existed(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """The POST found this install's home (200): closing keeps it.

    Even with Home Assistant's clock far behind the server's (no NTP yet).
    """
    homes.create_home.return_value = make_home(state="active", created_at=NEW)
    result = await _watched(hass)
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    homes.delete_home.assert_not_awaited()


async def test_adding_again_resumes_a_paused_home(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Removed with "pause", added again: the home is resumed."""
    homes.create_home.return_value = make_home(state="paused")
    homes.resume_home.return_value = make_home(
        state="waiting_first_report", ping_url=""
    )
    result = await _watched(hass)
    homes.resume_home.assert_awaited_once_with(HOME_ID)
    # Closed now, it would be paused again (not removed): see the next test.
    result = await _choose(hass, result, "finish")
    assert result["data"][CONF_HOME]["state"] == "waiting_first_report"
    assert result["data"][CONF_HOME]["ping_url"] == make_home().ping_url


async def test_a_failed_resume_still_sets_up(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Resume refused: setup goes on; Repairs says the home is paused."""
    homes.create_home.return_value = make_home(state="paused")
    homes.resume_home.side_effect = WatchForError("no", status=503)
    result = await _watched(hass)
    result = await _choose(hass, result, "finish")
    assert result["data"][CONF_HOME]["state"] == "paused"


async def test_closing_pauses_a_home_this_setup_resumed(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """Resumed by this setup, then closed: paused again, never removed."""
    homes.create_home.return_value = make_home(state="paused")
    homes.resume_home.return_value = make_home(state="waiting_first_report")
    result = await _watched(hass)
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    homes.pause_home.assert_awaited_once_with(HOME_ID)
    homes.delete_home.assert_not_awaited()


async def test_alert_setup_only_where_watchfor_offers_it(
    hass: HomeAssistant, homes: MockClient
) -> None:
    """0.6.7: without "alert_route" no email/Telegram/app buttons (they'd fail)."""
    homes.create_home.return_value = make_home(features=())
    homes.get_home_alert_route.return_value = HomeAlertRoute((), nobody_told=True)
    result = await _watched(hass)
    assert result["menu_options"] == ["finish", "test_alert"]
    assert result["description_placeholders"]["recipient"].startswith(
        "**Nobody would be told yet.** Choose who hears of problems in WatchFor"
    )
    homes.start_home_alert_route.assert_not_awaited()
