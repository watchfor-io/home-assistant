"""0.7.2 review (rounds 2 and 3): the card changes only the times the integration writes.

The card's ``profileTimes`` turns a time into the profile's format only after
the integration's own words for one ("since 22:16", "nuo 22:16", "(22:16)")
or with its date, never "Score 10:10" nor "16:10 display". Its list of those
words (``TIME_CUES`` in frontend/src/format.ts) must cover every time
describe.py writes, in every language; a short word ("o", "de", "um", "at")
counts only with the word written before it, so a reading such as "Programa
de 16:10" stays as it is.

Left out: the schedule editor's preview ("Alert me if … by 07:00 every
day", never run through profileTimes) and the server texts whose {time} is a
duration ("for 12 min").
"""

from __future__ import annotations

from pathlib import Path
import re

from custom_components.watchfor import describe

FORMAT_TS = Path(__file__).parents[1] / "frontend" / "src" / "format.ts"


def card_cues() -> list[str]:
    """The cues in the card's list."""
    source = FORMAT_TS.read_text(encoding="utf-8")
    block = re.search(r"TIME_CUES: readonly string\[\] = \[(.*?)\];", source, re.S)
    assert block is not None
    return re.findall(r'"([^"]+)"', block.group(1))


def cued(cues: list[str]) -> re.Pattern[str]:
    """The card's CUED test, in Python."""
    words = "|".join(re.escape(c).replace(r"\ ", r"\s+") for c in cues)
    return re.compile(rf"(?:(?:^|[\s(])(?:{words})\s?:?\s|\()$", re.I)


def test_every_time_the_integration_writes_is_cued() -> None:
    """Each {time} in describe.py: the text before it ends with one of the card's cues."""
    test = cued(card_cues())
    missing: list[str] = []
    for lang, texts in describe._TEXTS.items():
        for key, text in texts.items():
            if key.startswith("preview_") or key.endswith("_for"):
                continue
            for match in re.finditer(r"\{time\}", text):
                before = text[: match.start()]
                if not test.search(before[-40:]):
                    missing.append(f"{lang}.{key}: …{before[-30:]}")
    assert not missing, missing


def test_short_words_only_in_phrases() -> None:
    """No cue of one or two letters alone but the Polish "since" ("od")."""
    single = [c for c in card_cues() if " " not in c]
    assert [c for c in single if len(c) <= 2] == ["od"]
    assert len(set(card_cues())) == len(card_cues())
    test = cued(card_cues())
    for reading in ("Programa de 16:10", "Termin um 16:10", "Start o 16:10"):
        assert not test.search(reading[: reading.index("16:10")]), reading
