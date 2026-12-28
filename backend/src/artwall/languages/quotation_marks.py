"""The quotation marks of each language, and what stands between them.

Only what is certainly a pair counts. A single mark looks the same as an apostrophe, and
a straight one can say inches, so in doubt a text stays as it was written.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import NamedTuple

from artwall.languages.words.together import WORDS

_CLOSED_BY = {
    "„": "“”",
    "“": "”",
    "”": "”",
    "«": "»",
    "»": "«",
    '"': '"',
    "‘": "’",
    "'": "'",
}
_SINGLE = re.compile("[‘’']")
_DOUBLE = re.compile('[„“”«»"]')
# What starts with an apostrophe in some language, as in “’s avonds” and “rock ’n’ roll”.
_CUT_SHORT = re.compile(
    r"(?:bout|cause|cos|d|em|er|ie|k|kay|m|n|neath|ns|r|round|s|t|til|tis|twas)\b|\d",
    re.IGNORECASE,
)
_ENDS_A_SENTENCE = ".!?…"


class _Mark(NamedTuple):
    """A quotation mark in a text, with whether it can open or close by its place."""

    place: int
    sign: str
    opens: bool
    closes: bool


class _Pair(NamedTuple):
    """The places of the two marks around a quotation."""

    first: int
    last: int


def with_own_marks(text: str, language: str) -> str:
    """Return a text with the quotation marks of a language in place of any others.

    Those within a quotation stay, and so does everything in a language that Artwall is
    not offered in, of which nobody told the marks."""
    words = WORDS.get(language)
    if words is None or words.writing is None:
        return text
    before, after = words.writing.marks
    double = _pairs(_marks(text, _DOUBLE))
    if double is None:
        return text
    pairs = [*double, *(_pairs(_single_marks(text, double)) or ())]
    for first, last in sorted(pairs, reverse=True):
        # Without the spaces that French has within its marks.
        quoted = text[first + 1 : last].strip()
        text = f"{text[:first]}{before}{quoted}{after}{text[last + 1 :]}"
    return text


def without_marks_around(text: str) -> str:
    """Return a title without the marks that somebody put around all of it."""
    is_quoted = len(text) > 2 and text[-1] in _CLOSED_BY.get(text[0], "")
    return text[1:-1].strip() if is_quoted else text


def without_quoted(text: str) -> str:
    """Return a text of the same length with spaces in place of its titles and other
    words between quotation marks. A quotation that ends a sentence still does.

    In doubt, everything between the first mark and the last counts as quoted, because
    nothing may be told about what can be a title."""
    double = _pairs_or_all(_marks(text, _DOUBLE))
    single = _pairs_or_all(_single_marks(text, double))
    for first, last in (*double, *single):
        end = text[last - 1] if text[last - 1] in _ENDS_A_SENTENCE else " "
        text = f"{text[:first]}{' ' * (last - first)}{end}{text[last + 1 :]}"
    return text


def _marks(text: str, signs: re.Pattern[str]) -> list[_Mark]:
    """Return the marks of one kind that are no apostrophe within a word."""
    found = []
    for one in signs.finditer(text):
        place, sign = one.start(), one[0]
        before, after = text[:place][-1:], text[place + 1 :][:1]
        if before.isalnum() and after.isalnum():
            continue
        spaced = sign in "«»"
        found.append(
            _Mark(
                place,
                sign,
                opens=not before.isalnum() and (spaced or bool(after.strip())),
                closes=not after.isalnum() and (spaced or bool(before.strip())),
            )
        )
    return found


def _single_marks(text: str, quoted: Sequence[_Pair]) -> list[_Mark]:
    """Return the single marks outside quotations, without what is an apostrophe for
    sure. One after an s, x, or z can be a possessive, as in “the miners’ wives”, so it
    never closes."""
    return [
        one._replace(closes=one.closes and text[one.place - 1].lower() not in "sxz")
        for one in _marks(text, _SINGLE)
        if not any(first < one.place < last for first, last in quoted)
        and not (one.opens and _CUT_SHORT.match(text, one.place + 1))
    ]


def _pairs(marks: Sequence[_Mark]) -> list[_Pair] | None:
    """Return the pairs that the marks make one after the other, or None when that
    leaves any doubt."""
    if len(marks) % 2:
        return None
    pairs = [
        _Pair(first.place, last.place)
        for first, last in zip(marks[::2], marks[1::2], strict=True)
        if first.opens
        and last.closes
        and last.sign in _CLOSED_BY.get(first.sign, "")
        and last.place - first.place > 1
    ]
    return pairs if 2 * len(pairs) == len(marks) else None


def _pairs_or_all(marks: Sequence[_Mark]) -> Iterable[_Pair]:
    pairs = _pairs(marks)
    if pairs is not None:
        return pairs
    opening = next((one.place for one in marks if one.opens), None)
    if opening is None or marks[-1].place - opening < 2:
        return []
    return [_Pair(opening, marks[-1].place)]
