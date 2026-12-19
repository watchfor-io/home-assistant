"""0.7.1: Assist answers in words, never a bare zero ("0 devices online").

The status tool carries a ``summary`` in Home Assistant's language: "all 36
monitors are up · no open incidents · all Home Assistant watches OK". A
problem is named with its number ("2 monitors down").
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import llm as watchfor_llm
from custom_components.watchfor.llm import say_status

from .test_llm import run

OK = [{"state": "ok"}, {"state": "ok"}]


def test_all_good_in_words() -> None:
    """Everything fine: words, no zero anywhere."""
    said = say_status("en", monitors=(36, 36, 0, 0), incidents=0, watches=OK)
    assert (
        said
        == "all 36 monitors are up · no open incidents · all Home Assistant watches OK"
    )
    assert "0" not in said
    # One monitor: "your monitor is up" (no "all 1").
    assert say_status("en", monitors=(1, 1, 0, 0), incidents=None, watches=[]) == (
        "your monitor is up"
    )


def test_problems_named_with_their_number() -> None:
    """Down, slow, open incidents and failing watches, each counted in words."""
    said = say_status(
        "en",
        monitors=(36, 33, 2, 1),
        incidents=3,
        watches=[{"state": "failing"}, {"state": "ok"}],
    )
    assert said == (
        "2 monitors down · 1 monitor slow · 3 open incidents · "
        "1 Home Assistant watch needs attention"
    )
    assert say_status("en", monitors=(5, 4, 1, 0), incidents=1, watches=[]) == (
        "1 monitor down · 1 open incident"
    )


def test_hidden_and_empty() -> None:
    """Monitors hidden from this user (or none): only the home's watches."""
    assert say_status("en", monitors=None, incidents=None, watches=OK) == (
        "all Home Assistant watches OK"
    )
    assert say_status("en", monitors=(0, 0, 0, 0), incidents=None, watches=[]) == ""


def test_lithuanian_and_german() -> None:
    """In Home Assistant's language, with its plural forms."""
    assert say_status("lt", monitors=(36, 36, 0, 0), incidents=0, watches=OK) == (
        "visi 36 monitoriai veikia · atvirų incidentų nėra · "
        "visi Home Assistant stebėjimai tvarkoje"
    )
    assert say_status("lt", monitors=(12, 10, 2, 0), incidents=11, watches=[]) == (
        "2 monitoriai neveikia · 11 atvirų incidentų"
    )
    assert say_status("de", monitors=(36, 35, 1, 0), incidents=2, watches=OK) == (
        "1 Monitor ausgefallen · 2 offene Vorfälle · "
        "alle Home-Assistant-Überwachungen in Ordnung"
    )
    for lang in ("nl", "fr", "pl", "es", "pt", "pt-BR"):
        said = say_status(lang, monitors=(3, 3, 0, 0), incidents=0, watches=OK)
        assert said.count(" · ") == 2, lang
        assert " 0 " not in f" {said} ", lang


async def test_the_status_tool_says_it(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The tool's answer carries the summary; its description says to use it."""
    result = await run(hass, watchfor_llm.StatusTool())
    org: dict[str, Any] = result.data["organizations"][0]
    assert org["summary"].startswith("1 monitor down · 1 open incident")
    assert "never read out a bare zero" in watchfor_llm.StatusTool().description
