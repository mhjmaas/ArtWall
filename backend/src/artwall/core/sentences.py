"""Where the sentences of a text end."""

from __future__ import annotations

import re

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


def _is_abbreviated(text: str, dot: int) -> bool:
    """Tell whether the word before a dot is an abbreviation, such as "Mrs."."""
    word = _LAST_WORD.search(text[max(0, dot - _LONGEST_ABBREVIATION - 1) : dot])
    return word is not None and word[0].lower() in _ABBREVIATIONS
