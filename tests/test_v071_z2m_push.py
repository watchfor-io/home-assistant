"""0.7.1: the card's Zigbee2MQTT tip follows Zigbee2MQTT at once.

The e2e suite saw it lag: the tip stayed 42 s after "Restart now", and
"Restart now / Later" showed 57 s after "Turn on" (WatchFor's next poll).
A status push goes out when what the tip reads changes, never for every
bridge/info (it also changes as devices join or the network map runs).
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.watchfor.const import DOMAIN, SIGNAL_STATUS_UPDATED

from .conftest import FakeMqtt, MockClient
from .test_v050_flows import _answer, _z2m_home
from .test_v050_gone import SMOKE, manager, start, watch

INFO_TOPIC = "home/z2m/bridge/info"
ISSUE = "z2m_availability_home/z2m"


def _info(enabled: bool, **extra: Any) -> str:
    return json.dumps(
        {
            "version": "2.14.4",
            "config": {
                "availability": {"enabled": enabled, "passive": {"timeout": 1500}}
            },
            **extra,
        }
    )


def _pushes(push: MagicMock) -> int:
    assert all(c.args[1] == SIGNAL_STATUS_UPDATED for c in push.call_args_list)
    return push.call_count


async def test_the_tip_is_pushed_when_zigbee2mqtt_changes(
    hass: HomeAssistant,
    fake_mqtt: FakeMqtt,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """bridge/info's Availability, Turn on, Restart now, Not now: pushed at once.

    The same bridge/info again, or one that changed only elsewhere: nothing.
    """
    _z2m_home(hass, hass.config_entries.async_entries("mqtt")[0])
    entry = await start(hass, watch(SMOKE))
    tip = manager(entry).z2m
    with patch("custom_components.watchfor.z2m.async_dispatcher_send") as push:
        fake_mqtt.fire(INFO_TOPIC, _info(False))
        await hass.async_block_till_done()
        assert tip.state == "off"
        assert _pushes(push) == 1
        # Unchanged for the tip: the same message, a device joining, garbage.
        fake_mqtt.fire(INFO_TOPIC, _info(False))
        fake_mqtt.fire(INFO_TOPIC, _info(False, permit_join=True, network={"pan": 1}))
        fake_mqtt.fire(INFO_TOPIC, "garbage")
        await hass.async_block_till_done()
        assert _pushes(push) == 1
        # Turn on: "Restart now / Later" at once.
        task = hass.async_create_task(tip.async_enable("t"))
        await _answer(
            fake_mqtt, "options", {"status": "ok", "data": {"restart_required": True}}
        )
        assert await task
        assert tip.state == "restart"
        assert _pushes(push) == 2
        # Restart now: the tip and the issue go at once.
        task = hass.async_create_task(tip.async_restart("t"))
        await _answer(fake_mqtt, "restart", {"status": "ok", "data": {}})
        await task
        assert tip.state == "on"
        assert tip.facts() is None
        assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE) is None
        assert _pushes(push) == 3
        # Zigbee2MQTT back, saying what the tip already shows: nothing.
        fake_mqtt.fire(INFO_TOPIC, _info(True))
        await hass.async_block_till_done()
        assert _pushes(push) == 3
        # Turned off in Zigbee2MQTT itself: the tip again; Not now hides it.
        fake_mqtt.fire(INFO_TOPIC, _info(False))
        await hass.async_block_till_done()
        assert _pushes(push) == 4
        tip.dismiss()
        assert tip.facts()["dismissed"] is True  # type: ignore[index]
        assert _pushes(push) == 5


async def test_a_restart_with_nothing_waiting_still_pushes(
    hass: HomeAssistant,
    fake_mqtt: FakeMqtt,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Restarted with no restart pending (or nothing known yet): pushed, unchanged."""
    _z2m_home(hass, hass.config_entries.async_entries("mqtt")[0])
    entry = await start(hass, watch(SMOKE))
    tip = manager(entry).z2m
    with patch("custom_components.watchfor.z2m.async_dispatcher_send") as push:
        task = hass.async_create_task(tip.async_restart("t"))
        await _answer(fake_mqtt, "restart", {"status": "ok", "data": {}})
        await task
        assert tip.info is None
        fake_mqtt.fire(INFO_TOPIC, _info(True))
        await hass.async_block_till_done()
        task = hass.async_create_task(tip.async_restart("t"))
        await _answer(fake_mqtt, "restart", {"status": "ok", "data": {}})
        await task
        assert tip.state == "on"
        assert _pushes(push) == 3
