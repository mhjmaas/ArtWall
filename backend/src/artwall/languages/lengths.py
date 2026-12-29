"""How long a text is, compared with one in another language."""

from __future__ import annotations

import re

MOST_TIMES = 2.0
"""How many times as long as its original a translation can be, and the other way
around."""
SHORT = 100
SLACK = 20
"""How much longer the translation of a short text can be beside that: one word is
easily three times as long in another language. A short one has no room to lose
anything."""
# Signs that are a word or a syllable, each with about as many letters as it takes.
_CHINESE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
_SYLLABLES = re.compile(r"[\u3040-\u30ff\uac00-\ud7af]")


def differs_in_length(
    original: str, translation: str, *, writes_years_out: bool = False
) -> bool:
    """Tell whether a translation is so much longer or shorter than its original that
    something was added or left out. When the original writes_years_out, it can lose
    more: "the eighties of the nineteenth century" is "the 1880s"."""
    ours, theirs = _letters(original), _letters(translation)
    slack = SLACK if ours < SHORT else 0
    least = ours / MOST_TIMES - (SLACK if writes_years_out else 0)
    return theirs > ours * MOST_TIMES + slack or theirs < least


def _letters(text: str) -> int:
    chinese, syllables = len(_CHINESE.findall(text)), len(_SYLLABLES.findall(text))
    return len(text) + 2 * chinese + syllables
