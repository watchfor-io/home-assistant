"""0.7.2 review (round 2): the card changes only the times the integration writes.

The card's ``profileTimes`` turns a time into the profile's format only after
the integration's own words for one ("since 22:16", "nuo 22:16", "(22:16)")
or with its date, never "Score 10:10" nor "16:10 display". Its list of those
words (``TIME_CUES`` in frontend/src/format.ts) must hold every word
describe.py puts right before a time, in every language.
"""

from __future__ import annotations

from pathlib import Path
import re

from custom_components.watchfor import describe

FORMAT_TS = Path(__file__).parents[1] / "frontend" / "src" / "format.ts"


def card_cues() -> set[str]:
    """The words in the card's list."""
    source = FORMAT_TS.read_text(encoding="utf-8")
    block = re.search(r"TIME_CUES: readonly string\[\] = \[(.*?)\];", source, re.S)
    assert block is not None
    return set(re.findall(r'"([^"]+)"', block.group(1)))


def test_every_word_before_a_time_is_a_cue() -> None:
    """Each text with {time} or {since}: its word before the time is in the card's list (or "(")."""
    cues = card_cues()
    missing: set[str] = set()
    for lang, texts in describe._TEXTS.items():
        for key, text in texts.items():
            for match in re.finditer(r"(\S*)(?:\s:)?\s*\{time\}", text):
                word = match.group(1)
                if word.endswith("(") or not word:
                    continue
                if word.rstrip(":").lower() not in cues:
                    missing.add(f"{lang}.{key}: {word}")
    assert not missing, sorted(missing)
    # "since {time}" in each language is one of them too.
    for texts in describe._TEXTS.values():
        if "since" in texts:
            assert texts["since"].split()[0].lower() in cues
