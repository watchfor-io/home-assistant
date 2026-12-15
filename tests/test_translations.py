"""Every language has exactly the English keys, placeholders and links.

Home Assistant drops a translated string whose placeholders differ from the
English one (and shows English instead), so a mismatch is a silent bug.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import string
from typing import Any

import pytest

from custom_components.watchfor import describe, discovery, entity

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "watchfor"
TRANSLATIONS = ROOT / "translations"
LANGUAGES = ("lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR")
LINK = re.compile(r"\]\(([^)]*)\)")


def _flat(obj: dict[str, Any], prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in obj.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            out.update(_flat(value, path))
        else:
            out[path] = value
    return out


def _load(lang: str) -> dict[str, str]:
    return _flat(json.loads((TRANSLATIONS / f"{lang}.json").read_text()))


def _placeholders(text: str) -> set[str]:
    """Placeholders the way Home Assistant compares them (string.Formatter)."""
    return {
        name for _, name, _, _ in string.Formatter().parse(text) if name is not None
    }


EN = _load("en")


def test_strings_json_is_the_english_file() -> None:
    """strings.json and translations/en.json are the same English strings."""
    strings = json.loads((ROOT / "strings.json").read_text())
    assert strings == json.loads((TRANSLATIONS / "en.json").read_text())


def test_every_language_is_shipped() -> None:
    """One file per language, nothing else in the folder."""
    assert {p.stem for p in TRANSLATIONS.glob("*.json")} == {"en", *LANGUAGES}


@pytest.mark.parametrize("lang", LANGUAGES)
def test_same_keys_as_english(lang: str) -> None:
    """No missing and no extra keys."""
    other = _load(lang)
    assert sorted(set(EN) - set(other)) == []
    assert sorted(set(other) - set(EN)) == []


@pytest.mark.parametrize("lang", LANGUAGES)
def test_same_placeholders_links_and_no_empty_strings(lang: str) -> None:
    """Every string keeps the English placeholders and link targets."""
    other = _load(lang)
    for key, english in EN.items():
        text = other[key]
        assert text.strip(), key
        assert _placeholders(text) == _placeholders(english), key
        assert LINK.findall(text) == LINK.findall(english), key


# ------------------------------------------------------------- runtime texts


@pytest.mark.parametrize("lang", LANGUAGES)
def test_runtime_texts(lang: str) -> None:
    """Rule previews and fail reasons: English keys and placeholders."""
    english = describe._TEXTS["en"]
    texts = describe._TEXTS[lang]
    assert set(texts) == set(english)
    for key, value in english.items():
        assert texts[key].strip(), key
        assert _placeholders(texts[key]) == _placeholders(value), key


@pytest.mark.parametrize(
    "table",
    [
        describe._KIND_NAMES,
        discovery._LABELS,
        entity.MONITOR_TYPE_NAMES,
        entity._DEVICE_MODELS,
    ],
)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_runtime_tables(lang: str, table: dict[str, dict[str, str]]) -> None:
    """Device kinds, suggestions, monitor types and device models in every language."""
    assert set(table[lang]) == set(table["en"])
    for key, value in table["en"].items():
        assert table[lang][key].strip(), key
        assert _placeholders(table[lang][key]) == _placeholders(value), key


@pytest.mark.parametrize("lang", LANGUAGES)
def test_freezer_and_fridge_words(lang: str) -> None:
    """Discovery recognises a freezer or fridge thermometer named in every language."""
    assert discovery._FREEZER_WORDS[lang]
    assert discovery._FRIDGE_WORDS[lang]


CATEGORIES = {
    "en": {"one", "other"},
    "lt": {"one", "few", "other"},
    "pl": {"one", "few", "many"},
}


@pytest.mark.parametrize("lang", ["en", *LANGUAGES])
def test_plural_forms(lang: str) -> None:
    """Exactly the CLDR categories the language uses for whole numbers."""
    assert set(describe._PLURALS[lang]) == set(describe._PLURALS["en"])
    for forms in describe._PLURALS[lang].values():
        # Besides the categories, an optional exact "=1" worded without n.
        assert set(forms) - {"=1"} == CATEGORIES.get(lang, {"one", "other"})
        assert all(
            _placeholders(form) == (set() if kind == "=1" else {"n"})
            for kind, form in forms.items()
        )


@pytest.mark.parametrize(
    ("lang", "numbers", "category"),
    [
        ("en", (1,), "one"),
        ("en", (0, 2, 11, 21), "other"),
        ("de", (1,), "one"),
        ("de", (0, 2, 5), "other"),
        ("fr", (0, 1), "one"),
        ("fr", (2, 21), "other"),
        ("pt-BR", (0, 1), "one"),
        ("pt-BR", (2,), "other"),
        ("pt", (1,), "one"),
        ("pt", (0, 2), "other"),
        ("lt", (1, 21, 101), "one"),
        ("lt", (2, 9, 22), "few"),
        ("lt", (0, 10, 11, 19, 20), "other"),
        ("pl", (1,), "one"),
        ("pl", (2, 3, 4, 22, 24, 102), "few"),
        ("pl", (0, 5, 11, 12, 14, 21, 25, 112), "many"),
    ],
)
def test_plural_category(lang: str, numbers: tuple[int, ...], category: str) -> None:
    """The same CLDR rules as Intl.PluralRules in the card."""
    for n in numbers:
        assert describe.plural_category(lang, n) == category, n


def test_polish_plural_texts() -> None:
    """Polish picks one form for 1, another for 2–4, a third for 5–21."""
    one, few, many = (describe.plural("pl", "device", n) for n in (1, 3, 5))
    assert len({one, few, many}) == 3
    assert describe.plural("pl", "device", 22).replace("22", "3") == few
    assert describe.plural("pl", "device", 12).replace("12", "5") == many
