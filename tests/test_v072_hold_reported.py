"""0.7.2 review: a watch never holds in silence.

A watch holds its Zigbee sensors only while an enabled watch reports the
coordinator being away: the Zigbee coordinator watch (unless it leaves that
coordinator out), or Device health's own line when it watches the
coordinator's devices. With neither, the watch works as before the hold:
"can't report right now" for its grace, then a problem that names the cause
("Zigbee2MQTT isn't running (1 can't report)"). Same for Zigbee2MQTT and ZHA.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import CONF_COORDINATORS_EXCLUDED
from custom_components.watchfor.watches import PENDING_ZIGBEE_AWAY

from .conftest import NOW, MockClient
from .test_home import home_ping, sent  # noqa: F401
from .test_v071_bridge_hold import start
from .test_v071_restart import at
from .test_v072_zha_hold import zha_sensor
from .test_v072_zigbee_hold import (
    KEYS,
    LEAK,
    away,
    checks,
    hold_entry,
    online,
    row,
    sensors,
)
from .test_zigbee import SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]


def shown(entry: MockConfigEntry, key: str) -> dict[str, Any]:
    """A preset watch as the card gets it."""
    rows = entry.runtime_data.heartbeats.watches_payload()
    return next(r for r in rows if r["id"] == key)


async def said_after_grace(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    count: int,
    cause: str,
) -> None:
    """Not held: "can't report right now" first, then a problem naming the cause."""
    await at(hass, freezer, NOW + timedelta(minutes=3))
    for key in KEYS:
        card = row(entry, key)
        assert card.get("pending") is None
        assert card["reason"].startswith("Can't report right now (1)")
        assert "zigbee_held" not in card
    for minutes in (10, 22):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    last = checks(ping, count)[-1]
    for key in KEYS:
        check = last[key]
        assert check["status"] == "problem"
        assert check.get("pending") is None
        assert check["summary"].endswith(f"{cause} (1 can't report)")
        card = row(entry, key)
        assert card.get("pending") != PENDING_ZIGBEE_AWAY
        assert [c["integration"] for c in card["cant_report"]] == [
            cause.removesuffix(" isn't running")
        ]
        assert "zigbee_held" not in card


async def test_no_watch_reports_the_bridge_so_none_holds(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Neither the Zigbee watch nor Device health on: can't report, the cause named."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    manager = await start(
        hass, freezer, hold_entry(mock_client, leak, fridge, {"alive": True})
    )
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    await said_after_grace(
        hass, manager.entry, home_ping, freezer, count, "Zigbee2MQTT isn't running"
    )
    await hass.config_entries.async_unload(manager.entry.entry_id)


async def test_the_zigbee_watch_leaving_it_out_is_no_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """The Zigbee watch on, this bridge left out of it: nothing reports it, none holds."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    entry = hold_entry(
        mock_client,
        leak,
        fridge,
        {"alive": True, "zigbee": True},
        **{CONF_COORDINATORS_EXCLUDED: [f"z2m:{z2m.bridge.id}"]},
    )
    manager = await start(hass, freezer, entry)
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    await said_after_grace(
        hass, manager.entry, home_ping, freezer, count, "Zigbee2MQTT isn't running"
    )
    await hass.config_entries.async_unload(manager.entry.entry_id)


async def test_device_health_reporting_it_lets_watches_hold(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    z2m: SimpleZ2M,
) -> None:
    """Device health on (the Zigbee watch off, or leaving the bridge out): held, its line says it."""
    leak, fridge = sensors(hass, z2m)
    online(hass, z2m, leak, fridge)
    bridge = f"z2m:{z2m.bridge.id}"
    entry = hold_entry(
        mock_client,
        leak,
        fridge,
        {"alive": True, "device_health": True, "zigbee": True},
        **{CONF_COORDINATORS_EXCLUDED: [bridge]},
    )
    manager = await start(hass, freezer, entry)
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(minutes=2))
    away(hass, z2m, leak, fridge)
    for minutes in (3, 10, 22, 40):
        await at(hass, freezer, NOW + timedelta(minutes=minutes))
    last = checks(home_ping, count)[-1]
    assert {
        k: (c["status"], c.get("pending")) for k, c in last.items()
    } == dict.fromkeys(KEYS, ("unknown", "zigbee_waiting"))
    assert row(manager.entry, LEAK)["pending"] == PENDING_ZIGBEE_AWAY
    # Device health says the outage itself (the Zigbee watch leaves it out).
    health = shown(manager.entry, "device_health")
    assert health["state"] == "failing"
    assert (
        "Zigbee2MQTT Bridge offline (since 12:02), devices unreachable: 2"
        in (health["reason"])
    )
    await hass.config_entries.async_unload(manager.entry.entry_id)


async def test_zha_unreported_is_said_as_before(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    make_entry: Callable[..., MockConfigEntry],
) -> None:
    """ZHA away with nothing reporting it: its sensors can't report, ZHA named."""
    zha = make_entry("zha")
    leak = zha_sensor(
        hass, zha, "Bathroom leak", domain="binary_sensor", device_class="moisture"
    )
    fridge = zha_sensor(hass, zha, "Fridge", device_class="temperature")
    hass.states.async_set(leak, "off", {"device_class": "moisture"})
    hass.states.async_set(fridge, "4", {"unit_of_measurement": "°C"})
    manager = await start(
        hass, freezer, hold_entry(mock_client, leak, fridge, {"alive": True})
    )
    count = len(sent(home_ping))
    freezer.move_to(NOW + timedelta(minutes=2))
    zha.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(leak, "unavailable")
    hass.states.async_set(fridge, "unavailable")
    # Named by its integration, Home Assistant's name for it (its manifest
    # read, as when ZHA is installed).
    await async_get_integration(hass, "zha")
    await said_after_grace(
        hass,
        manager.entry,
        home_ping,
        freezer,
        count,
        "Zigbee Home Automation isn't running",
    )
    await hass.config_entries.async_unload(manager.entry.entry_id)
