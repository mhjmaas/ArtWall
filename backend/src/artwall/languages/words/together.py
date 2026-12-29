"""The words of all languages together. German, French, Spanish, and Italian are there
too, although Artwall is not offered in them, because files and sources have names in
those languages."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any, TypeVar

from artwall.languages.offered import ENGLISH
from artwall.languages.words import dutch, english, french, german, italian, spanish
from artwall.languages.words.parts import LanguageWords

WORDS: Mapping[str, LanguageWords] = {
    ENGLISH: english.WORDS,
    "nl": dutch.WORDS,
    "de": german.WORDS,
    "fr": french.WORDS,
    "es": spanish.WORDS,
    "it": italian.WORDS,
}
"""By the code of the language."""

Meaning = TypeVar("Meaning", bound=str)


def phrases_of(part: str | Mapping[Any, str]) -> tuple[str, ...]:
    """Return the words and phrases of one part of a language, whatever they mean."""
    if isinstance(part, str):
        return tuple(phrase.strip() for phrase in part.split(",") if phrase.strip())
    return tuple(phrase for phrases in part.values() for phrase in phrases_of(phrases))


def any_of(*parts: str | Mapping[Any, str]) -> str:
    """Return a pattern for any word or phrase of some parts, the longest first, with
    either apostrophe."""
    phrases = {phrase for part in parts for phrase in phrases_of(part)}
    longest_first = sorted(phrases, key=lambda one: (-len(one), one))
    return "|".join(re.escape(one).replace("’", "['’]") for one in longest_first)


def in_all(
    part: Callable[[LanguageWords], str | Mapping[Any, str]],
) -> frozenset[str]:
    """Return the words and phrases of a part in all languages."""
    return frozenset(
        phrase for words in WORDS.values() for phrase in phrases_of(part(words))
    )


def meaning_in_all(
    part: Callable[[LanguageWords], Mapping[Meaning, str]],
) -> dict[str, Meaning]:
    """Return what each word and phrase of a part means, in all languages."""
    return {
        phrase: meaning
        for words in WORDS.values()
        for meaning, phrases in part(words).items()
        for phrase in phrases_of(phrases)
    }
