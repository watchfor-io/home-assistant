"""0.7.1: a watch whose checks are all turned off in WatchFor (``enabled: false``).

The card keeps its real colour and says "Alerts off in WatchFor" where it
shows a problem, with the home's Alerting page for administrators. Only from
the last good GET /alerting copy; never on the defaults.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import HomeAlerting, WatchForServerError
from custom_components.watchfor.const import HOME_ALERTING_REFRESH
from custom_components.watchfor.home import watchfor_alerts_off
from custom_components.watchfor.watches import WatchSpec

from .conftest import (
    CUSTOM_WATCH,
    HOME_DASHBOARD,
    NOW,
    WATCH_KEY,
    MockClient,
    make_config_entry,
    setup_entry,
)

DEVICE_HEALTH = ("devices_offline", "batteries_low", "batteries_critical")


def alerts_off(entry: MockConfigEntry) -> dict[str, Any]:
    """Each watch's ``alerts_off`` in the card's payload (None: not there)."""
    return {
        w["id"]: w.get("alerts_off")
        for w in entry.runtime_data.heartbeats.watches_payload()
    }


async def test_a_check_turned_off_in_watchfor(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Turned off there: ``alerts_off``; on again: gone at the next read."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.return_value = HomeAlerting.from_api(
        {
            "rows": [{"row_key": "system", "enabled": True, "urgency": "warning"}],
            "checks": [
                {
                    "key": WATCH_KEY,
                    "effective": {"enabled": False, "urgency": "critical"},
                },
                {
                    "key": "backups",
                    "effective": {"enabled": True, "urgency": "warning"},
                },
            ],
        }
    )
    entry = await setup_entry(hass, make_config_entry())
    assert alerts_off(entry) == {
        "alive": None,
        "backups": None,
        "device_health": None,
        "system_health": None,
        WATCH_KEY: True,
    }

    mock_client.get_home_alerting.return_value = HomeAlerting.from_api(
        {"checks": [{"key": WATCH_KEY, "effective": {"enabled": True}}]}
    )
    freezer.tick(HOME_ALERTING_REFRESH + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert set(alerts_off(entry).values()) == {None}


async def test_never_read_no_note(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """No copy (WatchFor down since the start): the defaults, which alert."""
    freezer.move_to(NOW)
    mock_client.get_home_alerting.side_effect = WatchForServerError("Down", status=503)
    entry = await setup_entry(hass, make_config_entry())
    assert set(alerts_off(entry).values()) == {None}


async def test_which_checks_count(hass: HomeAssistant) -> None:
    """Every check of the watch off (its own, else its row's); never a guess."""
    spec = WatchSpec.from_dict(CUSTOM_WATCH)

    def off(
        key: str, alerting: HomeAlerting | None, watch: WatchSpec | None = None
    ) -> bool:
        return watchfor_alerts_off(hass, key, watch, alerting)

    assert not off(spec.key, None, spec)
    assert not off(spec.key, HomeAlerting(), spec)
    # Not listed in WatchFor yet: its row's.
    assert off(spec.key, HomeAlerting(rows_enabled={"watches": False}), spec)
    # Its own wins over the row's.
    assert not off(
        spec.key,
        HomeAlerting(rows_enabled={"watches": False}, checks_enabled={WATCH_KEY: True}),
        spec,
    )
    # Device health: all three, not two of them.
    two = dict.fromkeys(DEVICE_HEALTH[:2], False)
    assert not off("device_health", HomeAlerting(checks_enabled=two))
    assert off(
        "device_health", HomeAlerting(rows_enabled=dict.fromkeys(DEVICE_HEALTH, False))
    )
    # The home itself: its row (a check named "alive" is no check of it).
    assert off("alive", HomeAlerting(rows_enabled={"unreachable": False}))
    assert not off("alive", HomeAlerting(checks_enabled={"alive": False}))
    assert off("backups", HomeAlerting(checks_enabled={"backups": False}))


def test_enabled_parsed_only_when_said() -> None:
    """``enabled`` only when it is a bool: anything else isn't a turn-off."""
    alerting = HomeAlerting.from_api(
        {
            "rows": [
                {"row_key": "system", "enabled": False},
                {"row_key": "watches", "enabled": "no"},
                {"enabled": False},
            ],
            "checks": [
                {"key": "leak", "effective": {"enabled": False}},
                {"key": "backups", "effective": {"enabled": None}},
                {"key": "", "effective": {"enabled": False}},
                "junk",
            ],
        }
    )
    assert alerting.rows_enabled == {"system": False}
    assert alerting.checks_enabled == {"leak": False}


@pytest.mark.parametrize("admin", [True, False])
async def test_alerting_url_for_admins_only(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_access_token: str,
    hass_read_only_access_token: str,
    admin: bool,
) -> None:
    """The home's Alerting page in the payload: administrators only (the editor's rule)."""
    client = await hass_ws_client(
        hass, hass_access_token if admin else hass_read_only_access_token
    )
    await client.send_json_auto_id({"type": "watchfor/status"})
    answer = await client.receive_json()
    home = answer["result"]["entries"][0]["home"]
    assert home["alerting_url"] == (f"{HOME_DASHBOARD}?tab=alerting" if admin else None)
    # The rest of the home is everyone's.
    assert home["url"] == HOME_DASHBOARD
