"""Finding the words and phrases of all languages in a name or a title."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Generic, NamedTuple, TypeVar

from artwall.artworks.search_text import searchable
from artwall.languages.words.parts import LanguageWords
from artwall.languages.words.together import in_all

Meaning = TypeVar("Meaning")


def plain_words(text: str) -> list[str]:
    """Return the words of a text in their order, without accents and numbers."""
    return re.findall(r"[^\W\d_]+", searchable(text))


def words_in_all(
    part: Callable[[LanguageWords], str | Mapping[Any, str]],
) -> frozenset[str]:
    """Return the single words of a part in all languages, without accents."""
    found = map(plain_words, in_all(part))
    return frozenset(words[0] for words in found if len(words) == 1)


class Found(NamedTuple, Generic[Meaning]):
    """A phrase among the words of a text."""

    length: int
    """How many words it has."""
    meaning: Meaning


class Phrases(Generic[Meaning]):
    """Words and phrases, each with what it means."""

    def __init__(self, meanings: Mapping[str, Meaning]) -> None:
        self._by_first_word: dict[str, list[tuple[list[str], Meaning]]] = {}
        for phrase, meaning in meanings.items():
            words = plain_words(phrase)
            self._by_first_word.setdefault(words[0], []).append((words, meaning))
        for phrases in self._by_first_word.values():
            phrases.sort(key=lambda one: -len(one[0]))

    def at(self, words: Sequence[str], place: int) -> Found[Meaning] | None:
        """Return the longest phrase that starts at this place, or None."""
        for phrase, meaning in self._by_first_word.get(words[place], ()):
            if words[place : place + len(phrase)] == phrase:
                return Found(len(phrase), meaning)
        return None

    def among(self, words: Sequence[str]) -> set[Meaning]:
        """Return what the phrases anywhere among the words mean."""
        found = (self.at(words, place) for place in range(len(words)))
        return {one.meaning for one in found if one is not None}


def all_in(
    words: Sequence[str], phrases: Phrases[Meaning], needed: Iterable[Meaning]
) -> bool:
    """Tell whether words are nothing but such phrases, one of the needed among them."""
    meanings = set()
    place = 0
    while place < len(words):
        found = phrases.at(words, place)
        if found is None:
            return False
        meanings.add(found.meaning)
        place += found.length
    return not meanings.isdisjoint(needed)
