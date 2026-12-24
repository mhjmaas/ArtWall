"""Texts of the Curator as plain text that is short enough, and how sentences for it
list names."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from artwall.lookup.found_text import shortened

MAX_REASON = 200
"""How long a reason may be, such as why a result is another work."""
MAX_ACCEPTED = 10_000
"""How long a text may be to be shortened at all. That is many times what any of them
holds, so a longer one comes from a model that repeats itself, and its start may tell
nothing."""
MAX_SOURCE_NAME = 40
"""How much the notes tell of the name of a source."""
# Where a sentence can end: not after an initial or before a small letter or a number, as
# in "J. M. W. Turner" and "c. 1885". Each run of dots is read once, because a model can
# write thousands.
_SENTENCE_ENDS = re.compile(
    r"(?<![.!?…])(?<!\b\w)[.!?…]++[”’\"')]*+(?=\s++[^\s\d])(?!\s++[a-zß-öø-ÿ])"
)
_LAST_WORD = re.compile(r"\w+\Z")
# What ends with a dot and does not end a sentence. "No." is not here, because it can be
# an answer, and before a number it ends none already.
_ABBREVIATIONS = frozenset(
    "ca cf dr etc inv jr mr mrs ms mt nr prof sr st ste vol vs".split()
)
_LONGEST_ABBREVIATION = 4


def sentence_ends(text: str) -> list[int]:
    """Return where the sentences of a text end. What follows the last one is no whole
    sentence."""
    ends = [
        one.end()
        for one in _SENTENCE_ENDS.finditer(text)
        if not _is_abbreviated(text, one.start())
    ]
    is_whole = text.rstrip("”’\"')").endswith((".", "!", "?", "…"))
    return [*ends, len(text)] if is_whole else ends


def fitted(text: str, limit: int) -> str:
    """Return what fits of a text: whole sentences, or whole words when the sentences
    that fit are less than half of what does."""
    if len(text) <= limit:
        return text
    ends = [end for end in sentence_ends(text) if end <= limit]
    if ends and 2 * ends[-1] >= limit:
        return text[: ends[-1]]
    return shortened(text, limit) if limit > 1 else ""


def _is_abbreviated(text: str, dot: int) -> bool:
    """Tell whether the word before a dot is an abbreviation, such as "Mrs."."""
    word = _LAST_WORD.search(text[max(0, dot - _LONGEST_ABBREVIATION - 1) : dot])
    return word is not None and word[0].lower() in _ABBREVIATIONS


def plain(text: str) -> str:
    """Return text on one line, without characters that cannot be shown."""
    shown = "".join(
        " " if unicodedata.category(character) in ("Cc", "Cs") else character
        for character in text
    )
    return " ".join(shown.split())


def listed(names: Sequence[str]) -> str:
    """Return names as a sentence lists them."""
    if len(names) < 3:
        return " and ".join(names)
    return f"{', '.join(names[:-1])}, and {names[-1]}"
