"""Tests for diagnostics, the logbook and the card registration (card.py)."""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import Event, HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.watchfor import card as card_module
from custom_components.watchfor.const import DOMAIN, EVENT_INCIDENT, VERSION
from custom_components.watchfor.logbook import async_describe_events

from .conftest import (
    API_KEY,
    HOME_DASHBOARD,
    HOME_ID,
    HOME_MONITOR,
    HOME_URL,
    NOW,
    ORG_ID,
    ORG_NAME,
    MockClient,
    entry_data,
    entry_options,
    home_data,
    make_config_entry,
    make_summary,
    setup_entry,
)

# ------------------------------------------------------------- diagnostics


async def test_diagnostics_api_key(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    """Diagnostics carry counts and states, never keys or ping URLs."""
    result = await get_diagnostics_for_config_entry(hass, hass_client, init_integration)
    dumped = json.dumps(result)
    assert API_KEY not in dumped
    assert HOME_URL not in dumped
    assert "home-token" not in dumped
    assert "nightly-secret" not in dumped
    assert "sensor.freezer_temperature" not in dumped

    assert result["entry"]["data"]["api_key"] == "**REDACTED**"
    assert "heartbeats" not in result["entry"]["data"]
    home = result["entry"]["data"]["home"]
    assert home["ping_url"] == "**REDACTED**"
    assert home["monitor_id"] == "**REDACTED**"
    assert result["entry"]["options"]["watches"][0]["target"] == "**REDACTED**"
    assert result["can_write"] is True
    assert result["access"] == "write"
    assert result["plan"]["name"] == "Pro"
    assert result["coordinator"]["last_update_success"] is True
    assert result["coordinator"]["update_interval_s"] == 60
    assert result["snapshot"]["monitors"] == 5
    assert result["snapshot"]["hosts"] == 2
    assert result["snapshot"]["open_incidents"] == 1
    assert result["snapshot"]["maintenance_windows"] == 2
    assert result["snapshot"]["summary"]["monitors_down"] == 1
    assert "pings_sent" not in result
    # The home's alive ping (one at start).
    assert result["online_heartbeat"]["pings_sent"] >= 1
    assert result["online_heartbeat"]["last_error"] is None
    assert result["online_heartbeat"]["missing"] is False
    assert result["online_heartbeat"]["last_ping"] is not None
    watches = {w["key"]: w for w in result["watches"]}
    assert watches["backups"] == {
        "key": "backups",
        "kind": "preset",
        "state": "failing",
        "problems": 1,
    }
    assert watches["alive"]["state"] == "ok"
    # 0.7: the home, as diagnostics tell it (no token, no URL).
    diag = result["home"]
    assert diag["registered"] is True
    assert diag["state"] == "active"
    assert diag["unavailable"] is False
    assert diag["removed"] is False
    assert (diag["legacy_removed"], diag["legacy_paused"]) == (0, 0)
    assert diag["over_limit"] == 0
    assert diag["checks"] > 0


async def test_diagnostics_never_say_whose_home_it_is(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_client: ClientSessionGenerator,
) -> None:
    """The file goes into public issues: nothing in it says whose it is.

    Everything the entry can keep, with the fields 0.6.x left behind, and a
    summary whose expiring items name monitors and their addresses.
    """
    mock_client.get_summary.return_value = make_summary(
        expiring={
            "soonest": [
                {
                    "monitor_id": "mon_private_cert",
                    "name": "Grandma's photo album",
                    "kind": "ssl",
                    "target": "https://album.grandma.example",
                    "days_left": 9,
                    "expires_at": NOW.isoformat(),
                },
                {
                    "monitor_id": "mon_private_domain",
                    "name": "Family domain",
                    "kind": "domain",
                    "target": "family.example",
                    "days_left": 20,
                    "expires_at": NOW.isoformat(),
                },
            ]
        }
    )
    data = entry_data(
        outside_monitors=["mon_outside_1"],
        removed_monitors=["mon_removed_1"],
        sensor_groups={"grp_1": {"monitor_id": "mon_group_1", "name": "Bedroom"}},
        heartbeats={
            "backups": {
                "monitor_id": "mon_legacy_1",
                "ping_url": "https://ingest.watchfor.io/p/legacy-token",
            }
        },
        home=home_data(blocked_reason="Acme Home may not add another home"),
    )
    options = entry_options(
        monitor_tags=["grandmas-house"],
        extra_tags=["elm-street-12"],
        exclude_entities=["sensor.bedroom_window"],
        exclude_devices=["device_bedroom"],
        snoozed_devices={"device_kitchen": "until_online"},
        snoozed_batteries={"sensor.kitchen_battery": "until_replaced"},
        snoozed_sensors={"binary_sensor.nursery_door": "until_online"},
        ignored_sensors=["sensor.grandpas_scale"],
        media_counted_devices=["device_tv"],
        coordinators_excluded=["zha_00:12:4b:00:aa"],
    )
    entry = await setup_entry(hass, make_config_entry(data=data, options=options))
    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    # How many expire helps us; which ones doesn't.
    assert result["snapshot"]["summary"]["expiring"] == 2
    dumped = json.dumps(result)
    for private in (
        ORG_ID,
        ORG_NAME,
        API_KEY,
        HOME_ID,
        HOME_MONITOR,
        HOME_URL,
        HOME_DASHBOARD,
        "Freezer",
        "sensor.",
        "device_bedroom",
        "device_kitchen",
        "device_tv",
        "grandma",
        "Grandma",
        "amily",
        "elm-street",
        "zha_00",
        "Bedroom",
        "legacy-token",
        "mon_",
    ):
        assert private not in dumped, private
    # What helps with a problem stays readable.
    home = result["entry"]["data"]["home"]
    assert (home["state"], home["alive_seconds"]) == ("active", 60)
    watch = result["entry"]["options"]["watches"][0]
    assert (watch["condition"], watch["value"]) == ("above", "-12")


async def test_diagnostics_oauth_without_data(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_client: ClientSessionGenerator,
) -> None:
    """OAuth tokens are redacted; an empty snapshot is handled."""
    mock_client.list_organizations.return_value = [{"id": "org_acme", "role": "member"}]
    data = entry_data(
        auth_type="oauth",
        client_id="client-1",
        auth_implementation=DOMAIN,
        token={
            "access_token": "access-secret",
            "refresh_token": "refresh-secret",
            "expires_at": time.time() + 3600,
        },
    )
    data.pop("api_key")
    # No home yet (a member can't register one).
    data.pop("home")
    entry = await setup_entry(hass, make_config_entry(data=data))
    coordinator = entry.runtime_data.coordinator
    coordinator.data = None
    coordinator.plan = None
    coordinator.update_interval = None
    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    dumped = json.dumps(result)
    assert "access-secret" not in dumped
    assert "refresh-secret" not in dumped
    assert "client-1" not in dumped
    assert result["plan"] is None
    assert result["coordinator"]["update_interval_s"] is None
    assert result["snapshot"] == {
        "summary": None,
        "monitors": 0,
        "problem_monitors": 0,
        "hosts": 0,
        "open_incidents": 0,
        "metrics": 0,
        "maintenance_windows": 0,
        "truncated": False,
    }
    # A member may change nothing: read access, no home, nothing pinged.
    assert result["can_write"] is False
    assert result["access"] == "read"
    assert result["online_heartbeat"] is None
    assert result["home"]["registered"] is False
    assert {w["key"] for w in result["watches"]} == {
        "alive",
        "backups",
        "device_health",
        "system_health",
        "watch_abc123",
    }


# ----------------------------------------------------------------- logbook


def _describer(hass: HomeAssistant) -> Any:
    described: dict[str, Any] = {}

    def register(domain: str, event_name: str, describe: Any) -> None:
        described["domain"] = domain
        described["event"] = event_name
        described["describe"] = describe

    async_describe_events(hass, register)
    assert described["domain"] == DOMAIN
    assert described["event"] == EVENT_INCIDENT
    return described["describe"]


async def test_logbook(hass: HomeAssistant) -> None:
    """An event of an entry that is gone names no monitor and no detail (0.6.7).

    The recorder keeps events for days after an entry is removed: who may see
    its monitors isn't known any more, so the line stays generic. An entry
    that exists and lets everyone see them: see test_v067_incident_events.
    """
    describe = _describer(hass)
    opened = describe(
        Event(
            EVENT_INCIDENT,
            {
                "type": "incident_opened",
                "monitor_name": "API",
                "severity": "critical",
                "detected": "HTTP 500",
                "message": "ignored",
                "config_entry_id": "gone",
            },
        )
    )
    assert opened == {
        "name": "WatchFor · monitor",
        "message": "incident opened (critical)",
    }
    acknowledged = describe(
        Event(
            EVENT_INCIDENT,
            {"type": "incident_acknowledged", "monitor_name": "API", "message": "down"},
        )
    )
    assert acknowledged["message"] == "incident acknowledged (critical)"
    resolved = describe(
        Event(EVENT_INCIDENT, {"type": "incident_resolved", "severity": "warning"})
    )
    assert resolved == {
        "name": "WatchFor · monitor",
        "message": "incident resolved (warning)",
    }


async def test_logbook_lithuanian(hass: HomeAssistant) -> None:
    """The activity log follows the system language (no keys for it in HA)."""
    hass.config.language = "lt"
    describe = _describer(hass)
    opened = describe(
        Event(
            EVENT_INCIDENT,
            {"type": "incident_opened", "severity": "warning", "detected": "Šlapia"},
        )
    )
    assert opened == {
        "name": "WatchFor · monitorius",
        "message": "atidarytas incidentas (perspėjimas)",
    }
    taken = describe(
        Event(
            EVENT_INCIDENT,
            {"type": "incident_acknowledged", "monitor_name": "API", "severity": "x"},
        )
    )
    assert taken["message"] == "incidentas perimtas (x)"


# ------------------------------------------------------------------- card


async def test_card_registered(hass: HomeAssistant) -> None:
    """The bundled card is served and loaded on every dashboard."""
    assert await async_setup_component(hass, "http", {})
    card = MagicMock(spec=Path)
    card.is_file.return_value = True
    card.read_bytes.return_value = b"console.log('card')"
    card.__str__.return_value = (
        "/config/custom_components/watchfor/frontend/watchfor-card.js"
    )
    with (
        patch.object(card_module, "CARD_PATH", card),
        patch.object(card_module, "add_extra_js_url") as add_js,
        patch.object(hass.http, "async_register_static_paths", AsyncMock()) as register,
    ):
        await card_module.async_register_card(hass)
        await card_module.async_register_card(hass)
    register.assert_awaited_once()
    config = register.await_args.args[0][0]
    assert config.url_path == "/watchfor_static/watchfor-card.js"
    assert config.path == "/config/custom_components/watchfor/frontend/watchfor-card.js"
    assert config.cache_headers is True
    add_js.assert_called_once()
    url = add_js.call_args.args[1]
    assert url.startswith(f"/watchfor_static/watchfor-card.js?v={VERSION}-")
    assert len(url.rsplit("-", 1)[1]) == 10
    assert hass.data[card_module.DATA_CARD_REGISTERED] is True


async def test_card_without_frontend(hass: HomeAssistant) -> None:
    """Without the frontend the card is served but not auto-loaded."""
    assert await async_setup_component(hass, "http", {})
    with (
        patch.object(card_module, "_card_fingerprint", return_value="abcdef0123"),
        patch.object(hass.http, "async_register_static_paths", AsyncMock()) as register,
    ):
        await card_module.async_register_card(hass)
    register.assert_awaited_once()
    assert hass.data[card_module.DATA_CARD_REGISTERED] is True


async def test_card_missing(hass: HomeAssistant, tmp_path: Path) -> None:
    """A checkout without the built card skips registration."""
    with patch.object(card_module, "CARD_PATH", tmp_path / "missing.js"):
        assert card_module._card_fingerprint() is None
        await card_module.async_register_card(hass)
    assert card_module.DATA_CARD_REGISTERED not in hass.data


def test_card_fingerprint(tmp_path: Path) -> None:
    """The fingerprint changes with the bundle."""
    card = tmp_path / "card.js"
    card.write_text("a")
    with patch.object(card_module, "CARD_PATH", card):
        first = card_module._card_fingerprint()
        card.write_text("b")
        assert card_module._card_fingerprint() != first
