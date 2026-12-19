"""0.7.1 QA (real HA, user in Lithuanian, Home Assistant in English).

The card words what it can in the user's language, so it gets the facts, not
only Home Assistant's sentence:

- a held alarm's reading as kept (the card words it with Home Assistant's
  own state translations: "uždaryta", never "closed");
- the sensors a watch waits for ("Not in Home Assistant right now (1): …").
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.watchfor.watches import CustomEvaluator, WatchSpec

from .conftest import MockClient
from .test_v050_gone import SMOKE, WATCH_KEY, start, tick, watch
from .test_v050_sensors import zha_leak


def _row(entry: Any) -> dict[str, Any]:
    return next(
        r
        for r in entry.runtime_data.heartbeats.watches_payload()
        if r["id"] == WATCH_KEY
    )


async def test_a_held_alarm_sends_its_reading(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    assert await async_setup_component(hass, "binary_sensor", {})
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on", {"device_class": "moisture"})
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    hass.states.async_set(leak, "unavailable", {"device_class": "moisture"})
    await tick(hass, freezer, 3)
    (row,) = _row(entry)["alarm_offline"]
    assert row["last"] == "wet"
    assert row["reading"]["state"] == "on"
    assert row["reading"]["domain"] == "binary_sensor"
    assert row["reading"]["device_class"] == "moisture"


async def test_an_alarm_kept_by_0_7_0_sends_no_reading(hass: HomeAssistant) -> None:
    """Only its word: the card shows that."""
    leak = "binary_sensor.bath_leak"
    hass.states.async_set(leak, "unavailable")
    evaluator = CustomEvaluator(hass, WatchSpec.from_dict(watch(leak)))
    await evaluator.async_start(lambda: None)
    evaluator.alarm = {leak: (dt_util.utcnow(), "Bath leak: wet", "wet", {})}
    assert evaluator.last_reading(leak) == {}
    assert evaluator.last_reading("binary_sensor.other") == {}
    evaluator.stop()


async def test_a_watch_says_which_sensors_it_waits_for(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    entry = await start(hass, watch(SMOKE))
    row = _row(entry)
    assert (row["state"], row["pending"]) == ("unknown", "not_seen_yet")
    assert (
        row["reason"] == "Not in Home Assistant right now (1): Smoke detector 1 smoke"
    )
    assert row["pending_sensors"] == ["Smoke detector 1 smoke"]
    # Once it is there, nothing to wait for.
    hass.states.async_set(SMOKE, "off", {"device_class": "smoke"})
    await tick(hass, freezer, 2)
    assert "pending_sensors" not in _row(entry)
