"""Shared checks for scripts/strings_<lang>.py (not run on its own).

A translation must have exactly the English keys, and every string must keep
the English placeholders (Home Assistant drops a translated string whose
placeholders differ and shows English instead) and the same link targets.
"""

import json
from pathlib import Path
import re
import string

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "watchfor"
LINK_RE = re.compile(r"\]\(([^)]*)\)")


def placeholders(text: str) -> set[str]:
    """Placeholders the way Home Assistant reads them (string.Formatter)."""
    return {
        name for _, name, _, _ in string.Formatter().parse(text) if name is not None
    }


def links(text: str) -> list[str]:
    """Markdown link targets, in order."""
    return LINK_RE.findall(text)


def problems(en: object, other: object, path: str = "") -> list[str]:
    """Missing or extra keys, and strings whose placeholders or links differ."""
    if isinstance(en, dict):
        if not isinstance(other, dict):
            return [f"{path}: expected an object"]
        found: list[str] = []
        for key, value in en.items():
            if key not in other:
                found.append(f"MISSING {path}/{key}")
            else:
                found += problems(value, other[key], f"{path}/{key}")
        found += [f"EXTRA {path}/{key}" for key in other if key not in en]
        return found
    if not isinstance(other, str) or not other.strip():
        return [f"EMPTY {path}"]
    assert isinstance(en, str)
    found = []
    if placeholders(en) != placeholders(other):
        found.append(
            f"PLACEHOLDERS {path}: {sorted(placeholders(other))} != {sorted(placeholders(en))}"
        )
    if links(en) != links(other):
        found.append(f"LINKS {path}: {links(other)} != {links(en)}")
    return found


def write_language(code: str, strings: dict) -> None:
    """Check ``strings`` against translations/en.json and write <code>.json."""
    for sensor in strings["entity"]["sensor"].values():
        sensor.pop("unit_of_measurement", None)
    en = json.loads((ROOT / "translations" / "en.json").read_text())
    found = problems(en, strings)
    if found:
        raise SystemExit("\n".join(found))
    (ROOT / "translations" / f"{code}.json").write_text(
        json.dumps(strings, indent=2, ensure_ascii=False) + "\n"
    )
    print("ok", code)
