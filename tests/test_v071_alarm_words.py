"""0.7.1: a held alarm's words, and readings that are no readings.

- "nan", "inf", "-inf" never release a threshold alarm and never raise one:
  they are no reading, like "error" or "unknown".
- A held alarm keeps the state and what translates it, not a word: the word
  is made when shown, in Home Assistant's language then (a hold made in
  English reads Lithuanian after a language switch, also in the reason sent
  to WatchFor).
- Smoke, CO and gas say what was detected, never a bare "Detected".
- An alarm kept by 0.7.0 (a word, no reading) keeps its word.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.watchfor import describe
from custom_components.watchfor.watches import CustomEvaluator, WatchSpec

from .conftest import MockClient
from .test_v050_gone import WATCH_KEY, sent, start, tick, watch
from .test_v050_sensors import zha_leak

FREEZER = "sensor.garage_freezer_temperature"


def _row(entry: Any) -> dict[str, Any]:
    return next(
        r
        for r in entry.runtime_data.heartbeats.watches_payload()
        if r["id"] == WATCH_KEY
    )


async def test_non_finite_never_releases_a_threshold_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """ "nan", "inf", "-inf": no reading; the freezer alarm stands."""
    hass.states.async_set(FREEZER, "-2", {"unit_of_measurement": "°C"})
    await start(hass, watch(FREEZER, condition="above", value="-10"))
    await tick(hass, freezer, 2)
    assert sent(mock_send_ping)[-1]["status"] == "problem"
    for raw in ("nan", "inf", "-inf", "NaN"):
        hass.states.async_set(FREEZER, raw, {"unit_of_measurement": "°C"})
        await tick(hass, freezer, 2)
        last = sent(mock_send_ping)[-1]
        assert (last["status"], last.get("cause", "")) == ("problem", ""), raw
        assert "-2 °C when last seen" in last["summary"], (raw, last["summary"])
    hass.states.async_set(FREEZER, "-18", {"unit_of_measurement": "°C"})
    await tick(hass, freezer, 6)
    assert sent(mock_send_ping)[-1]["status"] == "ok"


async def test_non_finite_never_raises_an_alarm(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A sensor that says "inf" is broken, not hot: never a new alarm."""
    hass.states.async_set(FREEZER, "-18", {"unit_of_measurement": "°C"})
    await start(hass, watch(FREEZER, condition="above", value="-10"))
    await tick(hass, freezer, 2)
    for raw in ("inf", "nan"):
        hass.states.async_set(FREEZER, raw, {"unit_of_measurement": "°C"})
        await tick(hass, freezer, 3)
        assert all(c["status"] != "problem" for c in sent(mock_send_ping)), raw
    spec = WatchSpec.from_dict(watch(FREEZER, condition="below", value="-30"))
    evaluator = CustomEvaluator(hass, spec)
    hass.states.async_set(FREEZER, "-inf")
    assert evaluator.evaluate(dt_util.utcnow()).ok is not False


async def test_a_hold_made_in_english_reads_lithuanian_after_a_switch(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The word is made when shown: the reason and the card follow the language."""
    assert await async_setup_component(hass, "binary_sensor", {})
    leak = zha_leak(hass)
    hass.states.async_set(leak, "on", {"device_class": "moisture"})
    entry = await start(hass, watch(leak))
    await tick(hass, freezer, 2)
    hass.states.async_set(leak, "unavailable", {"device_class": "moisture"})
    await tick(hass, freezer, 3)
    assert sent(mock_send_ping)[-1]["summary"].startswith(
        "Water leak detector: wet when last seen"
    )
    assert [r["last"] for r in _row(entry)["alarm_offline"]] == ["wet"]
    await hass.config.async_update(language="lt")
    await hass.async_block_till_done()
    await tick(hass, freezer, 3)
    summary = sent(mock_send_ping)[-1]["summary"]
    assert summary.startswith(
        "Water leak detector: paskutinį kartą šlapias · nėra ryšio"
    ), summary
    assert [r["last"] for r in _row(entry)["alarm_offline"]] == ["šlapias"]


async def test_smoke_co_and_gas_say_what_was_detected(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Never a bare "Detected": "smoke detected when last seen"."""
    assert await async_setup_component(hass, "binary_sensor", {})
    smoke = "binary_sensor.hallway_smoke"
    hass.states.async_set(smoke, "on", {"device_class": "smoke"})
    entry = await start(hass, watch(smoke))
    await tick(hass, freezer, 2)
    hass.states.async_set(smoke, "unavailable", {"device_class": "smoke"})
    await tick(hass, freezer, 3)
    summary = sent(mock_send_ping)[-1]["summary"]
    assert ": smoke detected when last seen · offline since" in summary, summary
    assert [r["last"] for r in _row(entry)["alarm_offline"]] == ["smoke detected"]


def test_reading_words_in_each_language(hass: HomeAssistant) -> None:
    """Our own words for smoke, CO and gas (9 languages); other classes keep HA's."""
    on = {"kind": "state", "state": "on", "domain": "binary_sensor"}
    assert describe.reading_word(hass, {**on, "device_class": "smoke"}) == (
        "smoke detected"
    )
    assert describe.reading_word(hass, {**on, "device_class": "carbon_monoxide"}) == (
        "CO detected"
    )
    assert describe.reading_word(hass, {**on, "device_class": "gas"}) == "gas detected"
    expected = {
        "lt": ("aptikti dūmai", "aptiktas CO", "aptiktos dujos"),
        "de": ("Rauch erkannt", "CO erkannt", "Gas erkannt"),
        "nl": ("rook gedetecteerd", "CO gedetecteerd", "gas gedetecteerd"),
        "fr": ("fumée détectée", "CO détecté", "gaz détecté"),
        "pl": ("wykryto dym", "wykryto CO", "wykryto gaz"),
        "es": ("humo detectado", "CO detectado", "gas detectado"),
        "pt": ("fumo detetado", "CO detetado", "gás detetado"),
        "pt-BR": ("fumaça detectada", "CO detectado", "gás detectado"),
    }
    for language, words in expected.items():
        hass.config.language = language
        got = tuple(
            describe.reading_word(hass, {**on, "device_class": dc})
            for dc in ("smoke", "carbon_monoxide", "gas")
        )
        assert got == words, language
    hass.config.language = "en"
    # Not in alarm ("off"), or another class: Home Assistant's own word (raw
    # here, translations not loaded).
    assert describe.reading_word(
        hass, {**on, "state": "off", "device_class": "smoke"}
    ) == ("off")
    assert describe.reading_word(hass, {**on, "device_class": "moisture"}) == "on"
    # Numbers and attribute values as they are; nothing kept: nothing.
    assert describe.reading_word(
        hass, {"kind": "number", "state": "-2", "unit": "°C"}
    ) == ("-2 °C")
    assert describe.reading_word(hass, {"kind": "number", "state": "3"}) == "3"
    assert describe.reading_word(hass, {"kind": "value", "state": "fault"}) == "fault"
    assert describe.reading_word(hass, {}) == ""


async def test_an_alarm_kept_by_0_7_0_keeps_its_word(hass: HomeAssistant) -> None:
    """A hold with a word and no reading (0.7.0): the word, as it was."""
    leak = "binary_sensor.bath_leak"
    hass.states.async_set(leak, "unavailable")
    evaluator = CustomEvaluator(hass, WatchSpec.from_dict(watch(leak)))
    await evaluator.async_start(lambda: None)
    evaluator.alarm = {leak: (dt_util.utcnow(), "Bath leak: wet", "wet", {})}
    result = evaluator.evaluate(dt_util.utcnow())
    assert result.ok is False
    assert "wet when last seen · offline since" in result.reason
    assert evaluator.last_word(leak) == "wet"
    evaluator.stop()
