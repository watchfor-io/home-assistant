"""0.7.1 QA (a real home): the Zigbee coordinator's grace says what is going on.

Inside its 2-minute grace a bridge that is off read "Online: Zigbee2MQTT
Bridge". It now says "Zigbee2MQTT Bridge offline — waiting 2 min before
alerting" (on the card and in what WatchFor is told), still OK to WatchFor:
no alert for a blip. After the grace it is the problem, as before; back up,
"Online: …" again (the card says "Back online — closing the incident" while
WatchFor's incident is still open, frontend/test/v071-qa-words.test.ts).
"""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest

from custom_components.watchfor import watches
from custom_components.watchfor.const import CONF_PRESETS, COORDINATOR_GRACE
from custom_components.watchfor.watches import ZigbeeEvaluator
from custom_components.watchfor.zigbee import CoordinatorStatus, ZigbeeCoordinator

from .conftest import NOW, MockClient, entry_options, make_config_entry, setup_entry
from .home_contract import sender_issues
from .test_home import home_entry_data, home_ping, passes, sent, settle  # noqa: F401
from .test_zigbee import (  # noqa: F401
    BRIDGE_ENTITY,
    SimpleZ2M,
    frozen,
    make_entry,
    z2m,
)

GRACE_WORDS = {
    "en": "Zigbee2MQTT Bridge offline — waiting 2 min before alerting",
    "lt": "Zigbee2MQTT Bridge – nėra ryšio, prieš įspėjant laukiama 2 min.",
    "de": "Zigbee2MQTT Bridge offline — 2 Min. Wartezeit vor dem Alarm",
    "nl": "Zigbee2MQTT Bridge offline — 2 min wachten voor een melding",
    "fr": "Zigbee2MQTT Bridge hors ligne — 2 min d'attente avant l'alerte",
    "pl": "Zigbee2MQTT Bridge offline — 2 min oczekiwania przed alarmem",
    "es": "Zigbee2MQTT Bridge sin conexión — esperando 2 min antes de avisar",
    "pt": "Zigbee2MQTT Bridge offline — a aguardar 2 min antes de alertar",
    "pt-BR": "Zigbee2MQTT Bridge offline — aguardando 2 min antes de alertar",
}


def test_the_grace_is_two_minutes() -> None:
    """The words name the real grace."""
    assert timedelta(minutes=2) == COORDINATOR_GRACE


@pytest.mark.parametrize("lang", list(GRACE_WORDS))
async def test_off_inside_the_grace_is_never_online(
    hass: HomeAssistant,
    z2m: SimpleZ2M,  # noqa: F811
    lang: str,
) -> None:
    """Off for a minute: said, not alerted; never "Online: …"."""
    hass.config.language = lang
    hass.states.async_set(BRIDGE_ENTITY, "on")
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    evaluator.evaluate(NOW)
    hass.states.async_set(BRIDGE_ENTITY, "off")
    await hass.async_block_till_done()
    result = evaluator.evaluate(NOW + timedelta(seconds=60))
    assert (result.ok, result.reason, result.problems) == (True, GRACE_WORDS[lang], 0)
    # Its row: the bridge, not a problem yet.
    assert [(i.ok, i.state) for i in result.items] == [(True, "offline")]
    hass.config.language = "en"
    evaluator.stop()


async def test_grace_then_problem_then_back(
    hass: HomeAssistant,
    z2m: SimpleZ2M,  # noqa: F811
) -> None:
    """Grace → the problem (as before) → back: "Online: …" again."""
    hass.states.async_set(BRIDGE_ENTITY, "on")
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    assert evaluator.evaluate(NOW).reason == "Online: Zigbee2MQTT Bridge"
    hass.states.async_set(BRIDGE_ENTITY, "off")
    await hass.async_block_till_done()
    assert (
        evaluator.evaluate(NOW + timedelta(seconds=119)).reason == (GRACE_WORDS["en"])
    )
    result = evaluator.evaluate(NOW + timedelta(minutes=3))
    assert (result.ok, result.reason) == (
        False,
        "Zigbee2MQTT Bridge offline (since 12:00)",
    )
    hass.states.async_set(BRIDGE_ENTITY, "on")
    result = evaluator.evaluate(NOW + timedelta(minutes=4))
    assert (result.ok, result.reason) == (True, "Online: Zigbee2MQTT Bridge")
    evaluator.stop()


async def test_one_in_its_grace_beside_one_online(
    hass: HomeAssistant,
    z2m: SimpleZ2M,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each said as it is: the one off first, then the ones online."""
    evaluator = ZigbeeEvaluator(hass, "zigbee", "Zigbee coordinator", {})
    await evaluator.async_start(MagicMock())
    first = evaluator.coordinators[0]
    second = ZigbeeCoordinator("z2m:second", first.kind, "Second bridge")
    evaluator._coordinators.append(second)
    online = CoordinatorStatus(True, "on")
    off = CoordinatorStatus(False, "off", NOW)
    monkeypatch.setattr(
        watches,
        "coordinator_status",
        lambda _hass, coordinator: online if coordinator is second else off,
    )
    result = evaluator.evaluate(NOW + timedelta(seconds=30))
    assert (result.ok, result.reason) == (
        True,
        f"{GRACE_WORDS['en']}. Online: Second bridge",
    )
    evaluator.stop()


async def test_what_watchfor_is_told_in_the_grace(
    hass: HomeAssistant,
    mock_client: MockClient,
    home_ping: AsyncMock,  # noqa: F811
    z2m: SimpleZ2M,  # noqa: F811
    frozen: FrozenDateTimeFactory,  # noqa: F811
) -> None:
    """OK (no alert for a blip), in the card's words; then the problem; back."""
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

    def zigbee() -> dict[str, Any]:
        body, _ = sent(home_ping)[-1]
        assert sender_issues(body) == []
        return next(c for c in json.loads(body)["checks"] if c["key"] == "zigbee")

    assert (zigbee()["status"], zigbee()["summary"]) == (
        "ok",
        "Online: Zigbee2MQTT Bridge",
    )
    hass.states.async_set(BRIDGE_ENTITY, "off")
    await passes(hass, frozen, 5)
    assert (zigbee()["status"], zigbee()["summary"]) == ("ok", GRACE_WORDS["en"])
    for _ in range(20):
        await settle(hass, frozen, 10)
    await passes(hass, frozen, 5)
    assert zigbee()["status"] == "problem"
    assert zigbee()["summary"].startswith("Zigbee2MQTT Bridge offline (since ")
    hass.states.async_set(BRIDGE_ENTITY, "on")
    await passes(hass, frozen, 5)
    assert (zigbee()["status"], zigbee()["summary"]) == (
        "ok",
        "Online: Zigbee2MQTT Bridge",
    )
    await hass.config_entries.async_unload(entry.entry_id)
