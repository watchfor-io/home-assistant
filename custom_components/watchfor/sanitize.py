"""One cleaner for text that reaches an AI assistant (the Assist tools, 0.6.7).

Monitor names, incident titles, error messages and the organization's name
come from the WatchFor server and from other people (teammates, third-party
status text). An AI model reads every tool result, so before such text gets
there it loses everything that can hide or restructure it:

* control characters and line breaks (also U+0085, U+2028, U+2029) become
  spaces, so a name can't start a new "SYSTEM:" line;
* format characters go: bidi embeddings, overrides and isolates
  (U+202A–U+202E, U+2066–U+2069), direction marks (U+200E, U+200F, U+061C),
  zero-width characters (U+200B–U+200D, U+2060, U+FEFF), soft hyphens and the
  Unicode tag characters that can smuggle invisible text;
* so do variation selectors (they can smuggle bytes too, also Mongolian
  U+180B–U+180D and U+180F), the combining grapheme joiner, invisible
  fillers and the Khmer inherent vowels (U+17B4, U+17B5), private-use,
  unassigned and surrogate code points and U+FFFD;
* whitespace collapses to single spaces, and a heartbeat's ping path is
  hidden;
* the text is cut to ``limit`` characters, ending in "…".

Short machine values (a status, a severity, a type) go through
:func:`tool_enum` instead: anything but one of the known words becomes
``unknown``. Ids and error codes are text like any other.
"""

from __future__ import annotations

from collections.abc import Collection
import re
from typing import Final
import unicodedata

# A monitor, watch or organization name; a target address.
NAME_MAX: Final = 80
TARGET_MAX: Final = 120
# A title, an error message, a watch's reason.
TEXT_MAX: Final = 120
ELLIPSIS: Final = "…"

_PING_PATH: Final = re.compile(r"/p/[A-Za-z0-9_-]{16,}")
# Invisible although not format characters: the combining grapheme joiner,
# Hangul fillers, the braille blank, the halfwidth Hangul filler, the Khmer
# inherent vowels and Mongolian free variation selectors.
_INVISIBLE: Final = frozenset(
    "\u034f\u115f\u1160\u3164\u2800\uffa0\ufffd\u17b4\u17b5\u180b\u180c\u180d\u180f"
)
# Categories that never belong in a name: controls are turned into spaces
# first; format, private-use, surrogate and unassigned code points go.
_DROPPED: Final = frozenset(("Cf", "Co", "Cs", "Cn"))


def _variation_selector(code: int) -> bool:
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def tool_text(value: object, limit: int = NAME_MAX) -> str | None:
    """``value`` as one plain line of at most ``limit`` characters, or None."""
    if not isinstance(value, str):
        return None
    kept: list[str] = []
    for ch in value:
        category = unicodedata.category(ch)
        if category == "Cc" or ch.isspace():
            kept.append(" ")
        elif not (
            category in _DROPPED or ch in _INVISIBLE or _variation_selector(ord(ch))
        ):
            kept.append(ch)
    text = " ".join("".join(kept).split())
    if "/p/" in text:
        text = _PING_PATH.sub("/p/" + ELLIPSIS, text)
    if len(text) > limit:
        text = text[: max(limit - 1, 0)].rstrip() + ELLIPSIS
    return text or None


def tool_enum(value: object, allowed: Collection[str], default: str = "unknown") -> str:
    """One of the ``allowed`` words, or ``default`` for anything else."""
    if isinstance(value, str) and value in allowed:
        return value
    return default
