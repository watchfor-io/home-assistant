"""0.7.1 QA batch 8: Assist calls a watch what the card calls it.

The card says "patikra" (Lithuanian) and "Wächter" (German); Assist said
"stebėjimai" and "Überwachungen". One table of each language's noun, checked
both ways: against the card's own words (frontend i18n) and against what
Assist and the home's report say (describe.py).
"""

from __future__ import annotations

from pathlib import Path
import re

import pytest

from custom_components.watchfor import describe

SRC = Path(__file__).parent.parent / "frontend" / "src"

# The noun's stem in each language (any of its forms contains it), and the
# words it replaced, which must not come back.
NOUN: dict[str, tuple[str, tuple[str, ...]]] = {
    "en": ("watch", ()),
    "lt": ("patikr", ("stebėjim",)),
    "de": ("wächter", ("überwachung",)),
    "nl": ("bewaking", ("controle",)),
    "fr": ("surveillance", ()),
    "pl": ("obserwac", ()),
    "es": ("vigilancia", ()),
    "pt": ("monitoriza", ("vigilânc", "verificaç")),
    "pt-BR": ("verifica", ("monitorament",)),
}
CARD_KEYS = ("addWatch", "editWatches")
ASSIST_TEXTS = ("say_watches_ok", "watched_watches", "new_safety_sensor_added")


def _card_dict(lang: str) -> str:
    """The card's dictionary for ``lang`` as TypeScript source."""
    if lang in ("en", "lt"):
        text = (SRC / "i18n.ts").read_text(encoding="utf-8")
        start = text.index(f"const {lang}: Strings = {{")
        end = text.index("const lt: Strings = {" if lang == "en" else "const DICTS")
        return text[start:end]
    return (SRC / "lang" / f"{lang}.ts").read_text(encoding="utf-8")


def _card_word(lang: str, key: str) -> str:
    match = re.search(rf'^  {key}: "([^"]*)",$', _card_dict(lang), re.MULTILINE)
    assert match, f"{lang}: the card has {key}"
    return match.group(1)


@pytest.mark.parametrize("lang", list(NOUN))
def test_the_card_uses_the_noun(lang: str) -> None:
    stem, _ = NOUN[lang]
    for key in CARD_KEYS:
        assert stem in _card_word(lang, key).lower(), (lang, key)


@pytest.mark.parametrize("lang", list(NOUN))
def test_assist_uses_the_cards_noun(lang: str) -> None:
    stem, gone = NOUN[lang]
    said = [describe.text(lang, key, count=3, items="x") for key in ASSIST_TEXTS]
    said += [describe.plural(lang, "say_watches_failing", n) for n in (1, 2, 5, 21)]
    for text in said:
        low = text.lower()
        assert stem in low, (lang, text)
        assert not any(word in low for word in gone), (lang, text)


def test_every_language_is_in_the_table() -> None:
    assert set(NOUN) == {
        f.stem for f in (SRC / "lang").glob("*.ts") if f.stem != "index"
    } | {"en", "lt"}
