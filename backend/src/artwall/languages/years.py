"""Which years of a text its translation lacks, and which it has that the text lacks.

Only a single year has to stay as it is. A decade, a century, and a range can be written
in several ways that are all right: "the 1880s" as "de jaren tachtig", "the 1600s" as
"de zeventiende eeuw", and "1665–67" as "1665–1667". So can a year in a title, which
another language may leave out, and a number of things or a size is no year at all. In
doubt nothing is wrong: a good translation that is refused gets worse by correcting
it."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from functools import cache
from typing import NamedTuple

from artwall.languages.quotation_marks import without_quoted
from artwall.languages.words.together import WORDS, any_of, phrases_of

_JOINS = r"[-‐‑–—/.,]"
# Not the start of "1880s" and "1880’s", nor of a word as in "1600-talet", nor a part of
# a range, of a longer number, or of an amount of money.
_SINGLE_YEAR = re.compile(
    rf"(?<![\w$€£#№])(?<!\d{_JOINS})(1\d{{3}}|20\d{{2}})"
    rf"(?!\w|['’]s|{_JOINS}\d|[-‐‑][^\W\d])"
)
_NUMBER = re.compile(r"\d+")
# "1,500", "1.500", and "1 500".
_THOUSANDS = re.compile(r"(?<!\d)\d{1,3}(?:[., \u202f'’]\d{3})+(?!\d)")
# The end of a range, as in "1874–79", and a year without its century, as in "in ’79".
_CUT_SHORT = re.compile(rf"(?<!\d)(\d\d)\d\d{_JOINS}(\d\d)(?!\d)|['’‘](\d\d)(?!\d)")
# "1880s", in any language, for what is told in place of a year.
_DECADE_IN_DIGITS = re.compile(r"(?<!\w)\d{3}0['’]?s(?!\w)")
# A year of a reign, or one that is written without digits, as Japanese has them.
_YEAR_OF_ITS_OWN = re.compile(r"(?<!\d\d\d\d)年")
_SIZES = {"×", "x", "cm", "mm", "m", "km", "ft", "kg", "g", "by", "bij", "px", "dpi"}
_NEAR = 40
"""How far around a number its words are looked for."""


class WrongYears(NamedTuple):
    """The single years by which a translation differs from its original, each once."""

    missing: list[int]
    added: list[int]


def wrong_years(
    original: str, translation: str, made_from: str, language: str
) -> WrongYears:
    """Return the years that a translation lacks, and those that only it has. Made_from
    is the language of the original, which can be one that Artwall has no words of."""
    original, translation = _in_digits(original), _in_digits(translation)
    missing = _not_told(_single_years(original, made_from), translation)
    if made_from not in WORDS and tells_of_many_years(translation, language):
        # It can have called them so in words that Artwall does not know.
        missing = [year for year in missing if year % 10]
    added = _not_told(_single_years(translation, language), original)
    if _YEAR_OF_ITS_OWN.search(original):
        added = []
    return WrongYears(missing, added)


def _in_digits(text: str) -> str:
    """Return a text with its numbers in the usual digits."""
    return "".join(
        str(unicodedata.digit(one)) if one.isdecimal() else one for one in text
    )


def _single_years(text: str, language: str) -> Iterator[int]:
    """Return what is certainly a single year, outside titles and quotations."""
    text = without_quoted(text)
    for found in _SINGLE_YEAR.finditer(text):
        before = text[max(0, found.start() - _NEAR) : found.start()]
        after = text[found.end() : found.end() + _NEAR]
        if _is_a_year(before, after, language):
            yield int(found[1])


def _is_a_year(before: str, after: str, language: str) -> bool:
    words = _words_of(language)
    if words.decade and words.decade.search(before):
        return False
    following = after.split(maxsplit=1)[:1] if after[:1].isspace() else []
    if not following:
        return True
    word = following[0].rstrip(".,;:!?)")
    if word in _SIZES:
        return False
    # "1642 paintings" are many, and "in 1642 he painted" is a year.
    if not word[:1].islower() or word in words.small:
        return True
    return words.in_a_year is not None and bool(words.in_a_year.search(before))


class _Words(NamedTuple):
    decade: re.Pattern[str] | None
    many: re.Pattern[str] | None
    in_a_year: re.Pattern[str] | None
    small: frozenset[str]


@cache
def _words_of(language: str) -> _Words:
    """Return the words around the years of a language, or of all when Artwall has none
    of it."""
    words = [WORDS[language]] if language in WORDS else [*WORDS.values()]

    decade = any_of(*(one.years.decade for one in words))
    many = any_of(*(f"{one.years.decade}, {one.years.century}" for one in words))
    in_a_year = any_of(*(one.years.in_a_year for one in words))
    # Not "of", because "1200 of those" are many.
    small = frozenset(word for one in words for word in phrases_of(one.usual))
    small -= {word for one in words for word in phrases_of(one.joining)}
    # As in "jaren 1880" and the second of "jaren 1880 en 1890".
    after_decade = (
        rf"(?<!\w)(?:{decade})\s+(?:\d{{4}}\s+(?:[^\W\d]{{1,3}}|[-–&])\s+)?\Z"
    )
    return _Words(
        re.compile(after_decade, re.IGNORECASE) if decade else None,
        re.compile(rf"(?<!\w)(?:{many})(?!\w)", re.IGNORECASE),
        re.compile(rf"(?<!\w)(?:{in_a_year})\.?\s*\Z", re.IGNORECASE)
        if language in WORDS
        else None,
        small if language in WORDS else frozenset(),
    )


def tells_of_many_years(text: str, language: str) -> bool:
    """Tell whether a text tells of a decade or a century."""
    many = _words_of(language).many
    return bool(_DECADE_IN_DIGITS.search(text) or (many and many.search(text)))


def _not_told(years: Iterator[int], text: str) -> list[int]:
    """Return the years that a text does not have in any way, each once."""
    told = set(_NUMBER.findall(text))
    told |= {re.sub(r"\D", "", one) for one in _THOUSANDS.findall(text)}
    endings = set()
    for century, last, ending in _CUT_SHORT.findall(text):
        told.add(century + last)
        # Also the one after the turn of a century, as in "1898–02".
        endings |= {last, ending}
    return [
        year
        for year in dict.fromkeys(years)
        if str(year) not in told and str(year)[2:] not in endings
    ]
