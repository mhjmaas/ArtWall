"""The words that each language brings, and that it brings all of them."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import MISSING, fields

import pytest

from artwall.artworks.phrases import plain_words
from artwall.languages.offered import OFFERED
from artwall.languages.words.parts import LanguageWords
from artwall.languages.words.together import WORDS, phrases_of

MOSTLY = {"after", "circle", "copy", "follower", "manner", "school", "workshop"}
"""How a work is by another in the words of most museums."""
WITHOUT = {("fr", "pictures")}
"""Parts that a language has no word for, on purpose."""


def test_a_language_is_only_offered_with_its_words() -> None:
    assert set(OFFERED) <= set(WORDS)


@pytest.mark.parametrize("language", WORDS)
def test_a_language_has_every_part(language: str) -> None:
    words = WORDS[language]
    empty = {
        one.name
        for one in fields(LanguageWords)
        if one.default is MISSING and not getattr(words, one.name)
    }

    assert empty == {part for code, part in WITHOUT if code == language}
    assert set(words.by_another) >= MOSTLY
    assert set(words.versions) == set(WORDS["en"].versions)


def test_an_offered_language_tells_how_to_write_in_it() -> None:
    assert [one for one in OFFERED if WORDS[one].writing is None] == []


@pytest.mark.parametrize("language", WORDS)
def test_the_usual_words_are_about_thirty_single_small_ones(language: str) -> None:
    usual = phrases_of(WORDS[language].usual)

    assert 30 <= len(usual) <= 40
    assert len(set(usual)) == len(usual)
    assert all(word.isalpha() and word.islower() for word in usual)


@pytest.mark.parametrize("part", ["by_another", "versions", "ages"])
def test_no_phrase_means_two_things(part: str) -> None:
    """All languages are compared together, so one of the meanings would be lost."""
    said: dict[tuple[str, ...], str] = {}
    for words in WORDS.values():
        ages = {"elder": words.elder, "younger": words.younger}
        meanings: Mapping[str, str] = ages if part == "ages" else getattr(words, part)
        for meaning, phrases in meanings.items():
            for phrase in phrases_of(phrases):
                assert said.setdefault(tuple(plain_words(phrase)), meaning) == meaning
