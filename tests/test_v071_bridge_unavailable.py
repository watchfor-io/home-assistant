"""0.7.1 QA batch 9: a Zigbee2MQTT bridge that can't speak for its devices.

Off, unavailable or unknown, and also when Home Assistant started while
Zigbee2MQTT (or its broker) was away, so its entities are only placeholders
("unavailable", ``restored: true``): the same honest words, "While … is
offline, devices not checked: N", never "1 device online, no low batteries"
with the bridge's devices left out silently.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from unittest.mock import MagicMock

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.watches import DeviceHealthEvaluator

from .test_zigbee import BRIDGE_ENTITY, NOW, SimpleZ2M, frozen, make_entry, z2m

__all__ = ["frozen", "make_entry", "z2m"]


@pytest.mark.parametrize("restored", [False, True])
@pytest.mark.parametrize("bridge", ["off", "unavailable", "unknown"])
async def test_bridge_that_cant_speak_one_rule(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    make_entry: Callable[..., MockConfigEntry],
    z2m: SimpleZ2M,
    bridge: str,
    restored: bool,
) -> None:
    """Device health words it the same way whatever the bridge says."""
    # One device of another integration, online.
    hue = make_entry("hue")
    lamp = device_registry.async_get_or_create(
        config_entry_id=hue.entry_id, identifiers={("hue", "lamp")}, name="Lamp"
    )
    lamp_entity = entity_registry.async_get_or_create(
        "light", "hue", "lamp", device_id=lamp.id, config_entry=hue
    ).entity_id
    hass.states.async_set(lamp_entity, "on")
    attributes = {"restored": True} if restored else {}
    hass.states.async_set(BRIDGE_ENTITY, bridge, attributes)
    # The only battery is behind the bridge (fine, or nothing to read).
    hass.states.async_set(z2m.battery, "80")
    if restored:
        for entity_id in (*z2m.devices.values(), z2m.battery):
            hass.states.async_set(entity_id, "unavailable", attributes)
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {}, coordinator_watched=True
    )
    await evaluator.async_start(MagicMock())

    # 0.7.1 QA batch 10: no battery left to check, so no verdict "fine":
    # held and said at once, also inside the grace (never "no low
    # batteries" beside batteries nobody can read).
    note = "While Zigbee2MQTT Bridge is offline, devices not checked: 2"
    # The card: "Checking" within the bridge's grace, "Not checked" after it.
    for later, pending in (
        (timedelta(minutes=1), "zigbee_waiting"),
        (timedelta(hours=1), "zigbee_away"),
    ):
        result = evaluator.evaluate(NOW + later)
        assert (result.ok, result.reason, result.pending) == (
            None,
            f"1 device online. {note}",
            pending,
        )
    # What the card's Device health and the report read beside the reason.
    assert evaluator.split.notes == (note,)
    assert evaluator.split.not_checked == (note,)
    assert evaluator.split.devices == 1
    assert (evaluator.split.devices_held, evaluator.split.batteries_held) == (
        False,
        True,
    )
    hass.config.language = "lt"
    assert evaluator.evaluate(NOW + timedelta(hours=1)).reason.endswith(
        "Kol Zigbee2MQTT Bridge neveikia, netikrinami prietaisai: 2"
    )
    hass.config.language = "en"
    evaluator.stop()
