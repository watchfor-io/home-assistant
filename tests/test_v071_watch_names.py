"""0.7.1 QA: the card names built-in checks and suggested watches in the user's language.

It also says a few of the integration's sentences itself (not seen yet, smoke
detected), from the same table.

The card carries the integration's own words (frontend/src/watch-names.ts); they
must stay equal to describe.py's preset_* and discovery.py's labels, or a name
Home Assistant sends would no longer be recognised as a default.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

from custom_components.watchfor import describe, discovery
from custom_components.watchfor.const import ALL_PRESETS

TS = Path(__file__).parent.parent / "frontend" / "src" / "watch-names.ts"
WORDS = (
    "not_seen_yet",
    "and_more",
    "detected_smoke",
    "detected_carbon_monoxide",
    "detected_gas",
)


def _card_names() -> dict[str, dict[str, dict[str, str]]]:
    text = TS.read_text(encoding="utf-8")
    match = re.search(
        r"// BEGIN NAMES.*?\n.*?= (\{.*?\});\n// END NAMES", text, re.DOTALL
    )
    assert match, "the names table is between BEGIN NAMES and END NAMES"
    names: dict[str, dict[str, dict[str, str]]] = json.loads(match.group(1))
    return names


def test_card_names_are_the_integrations() -> None:
    card = _card_names()
    assert list(card) == list(discovery._LABELS)
    for lang, labels in discovery._LABELS.items():
        assert card[lang]["presets"] == {
            key: describe.text(lang, f"preset_{key}") for key in ALL_PRESETS
        }, lang
        assert card[lang]["kinds"] == {
            k: v for k, v in labels.items() if not k.startswith("found_")
        }, lang
        assert card[lang]["found"] == {
            k.removeprefix("found_"): v
            for k, v in labels.items()
            if k.startswith("found_")
        }, lang
        # 0.7.1 QA: the sentences the card says itself in the user's language.
        assert card[lang]["words"] == {
            key: describe._TEXTS[lang][key] for key in WORDS
        }, lang


def test_every_language_names_every_default() -> None:
    card = _card_names()
    kinds = set(card["en"]["kinds"])
    for lang, names in card.items():
        assert set(names["presets"]) == set(ALL_PRESETS), lang
        assert set(names["kinds"]) == kinds, lang
        assert set(names["found"]) == kinds, lang
        assert all("{count}" in v for v in names["found"].values()), lang
