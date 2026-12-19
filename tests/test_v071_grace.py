"""0.7.1 QA (owner rule): a grace reads "checking", never "OK", on the card.

A check that is bad but not alerting yet by design (the Zigbee bridge's
2 minutes, a watch's "for 10 minutes" while it counts) is grey on the card:
"Checking Zigbee2MQTT Bridge — offline, waiting 2 min". The card payload
carries ``pending: "grace"`` with ``grace_until``, ``grace_name`` and
``grace_what``; WatchFor is still told OK (the contract is unchanged).
After the grace, with the problem still there, it fails as before.
"""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.watchfor.const import CONF_PRESETS
from custom_components.watchfor.watches import (
    CustomEvaluator,
    Grace,
    WatchSpec,
    ZigbeeEvaluator,
)

from .conftest import (
    NOW,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .home_contract import sender_issues
from .test_home import home_entry_data, home_ping, passes, sent, settle  # noqa: F401
from .test_v050_gone import payload, watch
from .test_v071_hold_words import start
from .test_zigbee import (  # noqa: F401
    BRIDGE_ENTITY,
    SimpleZ2M,
    frozen,
    make_entry,
    z2m,
)

DOOR = "binary_sensor.hall_door"


def _check(ping: AsyncMock, key: str) -> dict[str, Any]:
    body, _ = sent(ping)[-1]
    assert sender_issues(body) == []
    return next(c for c in json.loads(body)["checks"] if c["key"] == key)


async def test_the_zigbee_bridge_in_its_grace_is_checking_on_the_card(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    z2m: SimpleZ2M,  # noqa: F811
    frozen: FrozenDateTimeFactory,  # noqa: F811
) -> None:
    """Grey with what it waits on; WatchFor hears OK; then the problem."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(),
            options=entry_options(
                **{CONF_PRESETS: {"alive": True, "zigbee": True}, "watches": []}
            ),
        ),
    )
    await passes(hass, frozen, 5)
    card = payload(entry, "zigbee")
    assert (card["state"], card.get("pending")) == ("ok", None)
    off_at = dt_util.utcnow()
    hass.states.async_set(BRIDGE_ENTITY, "off")
    await passes(hass, frozen, 5)
    card = payload(entry, "zigbee")
    until = (off_at + timedelta(minutes=2)).isoformat()
    assert {k: card.get(k) for k in ("state", "pending", "pending_until")} == {
        "state": "unknown",
        "pending": "grace",
        "pending_until": until,
    }
    assert (card["grace_until"], card["grace_name"], card["grace_what"]) == (
        until,
        "Zigbee2MQTT Bridge",
        "offline",
    )
    # WatchFor: OK, as before (no alert for a blip).
    assert _check(home_ping, "zigbee")["status"] == "ok"
    # Its Home Assistant entity: OK too (only the card is grey).
    runner = entry.runtime_data.heartbeats.runners["zigbee"]
    assert runner.state == "ok"
    # Past the grace, still off: the problem, as before.
    for _ in range(20):
        await settle(hass, frozen, 10)
    await passes(hass, frozen, 5)
    card = payload(entry, "zigbee")
    assert (card["state"], card.get("pending"), card.get("grace_until")) == (
        "failing",
        None,
        None,
    )
    assert _check(home_ping, "zigbee")["status"] == "problem"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_its_words_follow_home_assistants_language(
    hass: HomeAssistant,
    z2m: SimpleZ2M,  # noqa: F811
) -> None:
    """How it reads, in Home Assistant's language ("nėra ryšio")."""
    hass.config.language = "lt"
    hass.states.async_set(BRIDGE_ENTITY, "off")
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    result = evaluator.evaluate(NOW + timedelta(seconds=30))
    assert result.grace == Grace(
        "Zigbee2MQTT Bridge", "nėra ryšio", NOW + timedelta(minutes=2)
    )
    hass.config.language = "en"
    # Up: no grace.
    hass.states.async_set(BRIDGE_ENTITY, "on")
    assert evaluator.evaluate(NOW + timedelta(minutes=1)).grace is None
    evaluator.stop()


async def test_a_watch_counting_its_minutes_is_checking_on_the_card(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ "Hall door open for 10 minutes": grey while it counts, WatchFor hears OK."""
    hass.states.async_set(DOOR, "off", {"friendly_name": "Hall door"})
    entry = await start(hass, mock_client, watch(DOOR, for_minutes=10))
    await hass.async_block_till_done()
    assert payload(entry)["state"] == "ok"
    open_at = dt_util.utcnow()
    hass.states.async_set(DOOR, "on", {"friendly_name": "Hall door"})
    await settle(hass, freezer, 5)
    card = payload(entry)
    until = (open_at + timedelta(minutes=10)).isoformat()
    assert (card["state"], card["pending"], card["grace_until"]) == (
        "unknown",
        "grace",
        until,
    )
    assert card["grace_name"] == "Hall door"
    assert card["grace_what"]  # how it reads now, in Home Assistant's words
    runner = entry.runtime_data.heartbeats.runners[WATCH_KEY]
    assert runner.result is not None
    assert runner.result.ok is True
    # Closed again within the minutes: OK, no grace.
    hass.states.async_set(DOOR, "off", {"friendly_name": "Hall door"})
    await settle(hass, freezer, 5)
    card = payload(entry)
    assert (card["state"], card.get("pending")) == ("ok", None)
    # Open past the minutes: the alarm, as before.
    hass.states.async_set(DOOR, "on", {"friendly_name": "Hall door"})
    await settle(hass, freezer, 5)
    for _ in range(11):
        await settle(hass, freezer, 60)
    card = payload(entry)
    assert (card["state"], card.get("pending")) == ("failing", None)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_several_counting_one_grace_the_earliest(hass: HomeAssistant) -> None:
    """Named together; how they read only when the same; private: no reading."""
    a, b = "binary_sensor.front_door", "binary_sensor.back_door"
    hass.states.async_set(a, "on", {"friendly_name": "Front door"})
    hass.states.async_set(b, "on", {"friendly_name": "Back door"})
    evaluator = CustomEvaluator(hass, WatchSpec.from_dict(watch(a, b, for_minutes=10)))
    first = evaluator.evaluate(NOW)
    assert first.ok is True
    assert first.grace is not None
    assert first.grace.until == min(
        hass.states.get(e).last_changed  # type: ignore[union-attr]
        for e in (a, b)
    ) + timedelta(minutes=10)
    assert "Front door" in first.grace.name
    assert "Back door" in first.grace.name
    assert first.grace.what  # both "on": one word
    # Read differently: no word.
    speed = "sensor.car_speed"
    where = {"latitude": 54.7, "longitude": 25.3, "unit_of_measurement": "km/h"}
    hass.states.async_set(speed, "150", where)
    hass.states.async_set("sensor.van_speed", "160", {"unit_of_measurement": "km/h"})
    both = CustomEvaluator(
        hass,
        WatchSpec.from_dict(
            watch(
                speed,
                "sensor.van_speed",
                condition="above",
                value="130",
                for_minutes=5,
            )
        ),
    )
    grace = both.evaluate(NOW).grace
    assert grace is not None
    assert grace.what == ""
    # Private alone (where someone is): its name, never its reading.
    alone = CustomEvaluator(
        hass,
        WatchSpec.from_dict(
            watch(speed, condition="above", value="130", for_minutes=5)
        ),
    )
    grace = alone.evaluate(NOW).grace
    assert grace is not None
    assert grace.what == ""
    # Nothing counting: none.
    hass.states.async_set(a, "off")
    hass.states.async_set(b, "off")
    assert evaluator.evaluate(NOW + timedelta(minutes=1)).grace is None
