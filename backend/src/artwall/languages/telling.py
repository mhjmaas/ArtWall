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
    words = _small_words(without_quoted(text)) or _small_words(text)
    counts = Counter(
        {
            language: sum(map(usual.__contains__, words))
            for language, usual in _USUAL.items()
        }
    )
    (language, most), (_, next_most) = counts.most_common(2)
    return language if most - next_most >= LEAD else NOT_KNOWN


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
    for end in (*sentence_ends(text), len(text)):
        sentence, start = text[start:end].strip(), end
        told = written_in(sentence, language)
        if told != language:
            return Stray(told, sentence)
    return None


def _small_words(text: str) -> list[str]:
    """Return the words that can be small ones. One with a capital in a sentence is a
    part of a name or a title."""
    return [
        found[0].lower()
        for found in _WORD.finditer(text)
        if found[0].islower() or _starts_sentence(text, found.start())
    ]


def _starts_sentence(text: str, place: int) -> bool:
    return _BEFORE_A_SENTENCE.search(text, max(0, place - 10), place) is not None
