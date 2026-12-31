"""Which name of a thing has the words of a search, when the one that shows does not."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import TypeVar

from artwall.artworks.search_text import searchable
from artwall.languages.offered import ENGLISH, NOT_KNOWN

T = TypeVar("T", bound=Sequence[str])


def lacking_words(name: str, words: Iterable[T]) -> list[T]:
    """Return the words of a search that a name does not have. Each comes as the
    spellings that it can have there."""
    text = searchable(name)
    return [word for word in words if not _has(text, word)]


def _has(text: str, word: Sequence[str]) -> bool:
    return any(spelling in text for spelling in word)


def language_with_words(
    names: Mapping[str, str], shown: str, lacking: Iterable[Sequence[str]]
) -> str | None:
    """Return the language of the name that has most of the words that the shown one
    lacks, or None when no other name has any. English goes before the others, and a
    name whose language is not known comes last.

    The browser has the same rule for the options of the filters."""
    counts = {
        language: sum(_has(searchable(name), word) for word in lacking)
        for language, name in names.items()
        if language != shown
    }
    order = sorted(
        counts,
        key=lambda one: (-counts[one], one != ENGLISH, one == NOT_KNOWN, one),
    )
    return next((one for one in order if counts[one]), None)
