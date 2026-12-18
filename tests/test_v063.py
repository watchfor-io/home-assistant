"""0.6.3: no "monitor deleted" Repairs for a watch the home reports.

On a real home (0.5.2 → 0.6.2): two watches without sensors whose monitors
were paused in WatchFor raised "WatchFor monitor for … was deleted" once the
claim converted. The claim retires the monitors per watch (pings answer
410), but WatchFor's API answers 404 for a retired monitor, and a waiting
watch reads its monitor instead of pinging it.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.components.repairs import start_repair_fix_flow
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.watchfor.api import (
    HomePingAnswer,
    Monitor,
    WatchForError,
    WatchForNotFoundError,
)
from custom_components.watchfor.const import (
    CONF_HEARTBEATS,
    CONF_HOME,
    CONF_WATCHES,
    DOMAIN,
)
from custom_components.watchfor.heartbeats import async_get_alive_pinger
from custom_components.watchfor.home import MODE_HOME

from .conftest import (
    PING_BASE,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import home_entry_data, home_ping, make_home, settle  # noqa: F401

SINCE = "2026-12-10T10:00:00+00:00"
SMOKE = {
    "id": "smoke01",
    "name": "Smoke, gas or CO alarm",
    "group": "safety",
    "target": {"entity_id": []},
    "condition": "state_is",
    "value": "on",
    "severity": "critical",
    "waiting": True,
    "waiting_since": SINCE,
}
DOORS = {
    "id": "doors01",
    "name": "Door or window left open",
    "group": "safety",
    "target": {"entity_id": []},
    "condition": "state_is",
    "value": "on",
    "for_minutes": 30,
    "severity": "warning",
    "waiting": True,
    "waiting_since": SINCE,
}
WAITING_KEYS = ("watch_smoke01", "watch_doors01")


def _upgraded(paused: str | None) -> dict[str, Any]:
    """A 0.5.2 entry with the two sensorless watches' monitors (paused)."""
    data = entry_data()
    heartbeats = dict(data[CONF_HEARTBEATS])
    for key in WAITING_KEYS:
        heartbeats[key] = {
            "monitor_id": f"hb_{key}",
            "ping_url": f"{PING_BASE}secret-token-{key}",
            **({"paused": paused} if paused else {}),
        }
    data[CONF_HEARTBEATS] = heartbeats
    return data


def _missing(hass: HomeAssistant) -> list[str]:
    return sorted(
        i
        for (d, i) in ir.async_get(hass).issues
        if d == DOMAIN and i.startswith("heartbeat_missing_")
    )


@pytest.mark.parametrize("paused", [None, "waiting"])
async def test_the_claim_raises_no_monitor_deleted_repairs(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    paused: str | None,
) -> None:
    """0.5.2 → 0.6.3, two sensorless watches paused, then the claim: no Repairs.

    Paused in WatchFor by a person (read again every 5 minutes) or by Home
    Assistant while waiting. The claim is deferred first; when WatchFor
    converts it the monitors per watch are retired (404 on reads, 410 on
    pings) before Home Assistant hears the home is active.
    """
    converted = {"done": False}
    waiting = {f"hb_{key}" for key in WAITING_KEYS}

    async def get_monitor(monitor_id: str, *args: Any, **kwargs: Any) -> Monitor:
        if converted["done"]:
            raise WatchForNotFoundError("retired", status=404)
        status = "paused" if monitor_id in waiting else "up"
        return Monitor.from_api(
            {"id": monitor_id, "name": monitor_id, "status": status}
        )

    async def ping(*args: Any, **kwargs: Any) -> None:
        if converted["done"]:
            raise WatchForError("retired", status=410)

    mock_client.get_monitor.side_effect = get_monitor
    mock_client.resume_monitor.side_effect = WatchForNotFoundError(
        "retired", status=404
    )
    mock_send_ping.side_effect = ping
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        claim="deferred", state="waiting_for_slot"
    )
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    home_ping.return_value = HomePingAnswer(200, 180, "waiting_for_slot")
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=_upgraded(paused),
            options=entry_options(**{CONF_WATCHES: [SMOKE, DOORS]}),
        ),
    )
    await settle(hass, freezer, 60)
    # A slot: WatchFor converts the claim; Home Assistant hears it later.
    converted["done"] = True
    for _ in range(10):
        await settle(hass, freezer, 290)
    assert _missing(hass) == []
    home_ping.return_value = HomePingAnswer(200, 60, "active")
    mock_client.get_home.return_value = make_home(state="active")
    for _ in range(10):
        await settle(hass, freezer, 60)
    assert entry.data[CONF_HOME]["mode"] == MODE_HOME
    assert _missing(hass) == []


async def test_an_earlier_monitor_deleted_repair_goes_in_home_mode(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Raised by 0.6.2 while the claim converted: gone at the next start.

    The home's checks and its online monitor only; any other stays.
    """
    data = {**_upgraded("waiting"), CONF_HOME: home_entry_data()[CONF_HOME]}
    entry = make_config_entry(
        data=data, options=entry_options(**{CONF_WATCHES: [SMOKE, DOORS]})
    )
    entry.add_to_hass(hass)
    for key in (*WAITING_KEYS, "alive", "watch_gone"):
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"heartbeat_missing_{entry.entry_id}_{key}",
            is_fixable=True,
            severity=ir.IssueSeverity.ERROR,
            translation_key="heartbeat_missing",
            translation_placeholders={"watch": key},
            data={"entry_id": entry.entry_id, "key": key, "watch": key},
        )
    await setup_entry(hass, entry)
    await settle(hass, freezer, 5)
    assert _missing(hass) == [f"heartbeat_missing_{entry.entry_id}_watch_gone"]


async def test_the_fix_never_recreates_a_home_check(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    hass_client: ClientSessionGenerator,
) -> None:
    """An issue still open: "nothing to do", no monitor made, no watch removed."""
    assert await async_setup_component(hass, "repairs", {})
    entry = await setup_entry(
        hass,
        make_config_entry(
            data={**_upgraded("waiting"), CONF_HOME: home_entry_data()[CONF_HOME]},
            options=entry_options(**{CONF_WATCHES: [SMOKE, DOORS]}),
        ),
    )
    await settle(hass, freezer, 5)
    issue_id = f"heartbeat_missing_{entry.entry_id}_watch_smoke01"
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key="heartbeat_missing",
        translation_placeholders={"watch": "Smoke, gas or CO alarm"},
        data={
            "entry_id": entry.entry_id,
            "key": "watch_smoke01",
            "watch": "Smoke, gas or CO alarm",
        },
    )
    client = await hass_client()
    flow = await start_repair_fix_flow(client, DOMAIN, issue_id)
    assert flow["type"] == "abort"
    assert flow["reason"] == "reports_through_home"
    assert flow["description_placeholders"] == {"watch": "Smoke, gas or CO alarm"}
    assert _missing(hass) == []
    mock_client.create_heartbeat.assert_not_awaited()
    assert [w["id"] for w in entry.options[CONF_WATCHES]] == ["smoke01", "doors01"]


async def test_the_online_monitor_of_a_home_is_no_deleted_news(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """The legacy online ping answers 404 once the claim made it the home."""
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(
        claim="deferred", state="waiting_for_slot"
    )
    mock_client.get_home.return_value = make_home(state="waiting_for_slot")
    home_ping.return_value = HomePingAnswer(200, 180, "waiting_for_slot")
    entry = await setup_entry(hass, make_config_entry())
    await settle(hass, freezer, 5)
    assert entry.data[CONF_HOME]["id"]
    pinger = async_get_alive_pinger(hass, entry.entry_id)
    assert pinger is not None
    mock_send_ping.side_effect = WatchForError("gone", status=404, code="not_found")
    await settle(hass, freezer, 70)
    assert pinger.missing is True
    assert _missing(hass) == []
