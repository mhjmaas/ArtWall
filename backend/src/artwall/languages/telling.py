"""Telling which language a text is in, by the small words that every text has: as a
whole, and for each longer sentence.

It only decides on a clear lead. A short text rarely has one, and neither has a text in
a language that Artwall has no words of.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

from artwall.core.sentences import sentence_ends
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.quotation_marks import without_quoted
from artwall.languages.words.together import WORDS, phrases_of

LEAD = 3
"""How many more small words of its language a text has than of any other. A title in
another language that stands in a sentence without quotation marks rarely has so many."""
# Not what belongs to a number, as in "the 19th" and "le 19e".
_WORD = re.compile(r"(?<!\d)[^\W\d_]+")
# The small words within a name, which belong to no text: "Rogier van der Weyden", and
# "van der Weyden" alone.
_JOINING = "|".join(
    sorted(
        {re.escape(word) for one in WORDS.values() for word in phrases_of(one.joining)}
    )
)
_IN_A_ROW = rf"(?:[\s'’]++(?:{_JOINING})(?!\w))"
_CAPITAL = r"(?=[^\W\d_a-zß-öø-ÿ])"
# A row of such words is read once, also when no name follows it. A model can repeat one
# thousands of times, and starting again from each of them would take the square of that.
_WITHIN_A_NAME = re.compile(
    rf"(?<!\w){_CAPITAL}\w+\.?(?P<within>{_IN_A_ROW}++)[\s'’]++{_CAPITAL}"
    rf"|(?<!\w)(?P<before>[Vv][ao]n(?!\w)(?:\s++(?:{_JOINING})(?!\w))*+)"
    rf"(?P<name>\s++{_CAPITAL})?"
)
_BEFORE_A_SENTENCE = re.compile(r"(?:^|[.!?…:])[\s“”\"'‘’«»„(¿¡]*\Z")
_USUAL = {
    language: frozenset(phrases_of(words.usual)) for language, words in WORDS.items()
}


class Stray(NamedTuple):
    """What of a text is in another language than it should be."""

    language: str
    sentence: str
    """The first such sentence, or nothing when it is the text as a whole."""


def language_of(text: str) -> str:
    """Return the language that a text is in as a whole, or that it is not known."""
    # Somebody can put all of a text between quotation marks.
    return _told(without_quoted(text)) or _told(text) or NOT_KNOWN


def _told(text: str) -> str | None:
    """Return the language that has a clear lead in a text, NOT_KNOWN when none has, or
    None when there is no small word to go by."""
    words = _small_words(text)
    if not words:
        return None
    counts = Counter(
        {
            language: sum(map(usual.__contains__, words))
            for language, usual in _USUAL.items()
        }
    )
    (language, most), (_, next_most) = counts.most_common(2)
    return language if most - next_most >= LEAD else NOT_KNOWN


def known_language(text: str, language: str) -> str:
    """Return the language of a text, told by its words when nobody knows it."""
    return language_of(text) if language == NOT_KNOWN else language


def written_in(text: str, language: str) -> str:
    """Return the language of a text that was to be in the given one: that one, unless
    the text clearly tells another."""
    told = language_of(text)
    return language if told == NOT_KNOWN else told


def stray_in(text: str, language: str) -> Stray | None:
    """Return what of a text is clearly in another language than this one: all of it, or
    a sentence. A title or somebody's words between quotation marks may be."""
    whole = written_in(text, language)
    if whole != language:
        return Stray(whole, "")
    start = 0
    # A quotation can have several sentences.
    outside = without_quoted(text)
    for end in (*sentence_ends(outside), len(text)):
        told = _told(outside[start:end])
        if told not in (None, NOT_KNOWN, language):
            return Stray(told, text[start:end].strip())
        start = end
    return None


def _small_words(text: str) -> list[str]:
    """Return the words that can be small ones. One with a capital in a sentence is a
    part of a name or a title."""
    text = _WITHIN_A_NAME.sub(_blanked, text)
    return [
        found[0].lower()
        for found in _WORD.finditer(text)
        if found[0].islower() or _starts_sentence(text, found.start())
    ]


def _blanked(found: re.Match[str]) -> str:
    """Return a name without its small words, or words that belong to none as they
    are."""
    if found["within"] is None and found["name"] is None:
        return found[0]
    part = "within" if found["within"] else "before"
    first, last = (place - found.start() for place in found.span(part))
    return f"{found[0][:first]}{' ' * (last - first)}{found[0][last:]}"


def _starts_sentence(text: str, place: int) -> bool:
    return _BEFORE_A_SENTENCE.search(text, max(0, place - 10), place) is not None
