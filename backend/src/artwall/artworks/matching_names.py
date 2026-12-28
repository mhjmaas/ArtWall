"""Which name of a thing has the words of a search, when the one that shows does not."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from artwall.artworks.search_text import searchable
from artwall.languages.offered import ENGLISH, NOT_KNOWN


def lacking_words(name: str, words: Iterable[str]) -> list[str]:
    """Return the words of a search that a name does not have."""
    text = searchable(name)
    return [word for word in words if word not in text]


def language_with_words(
    names: Mapping[str, str], shown: str, lacking: Iterable[str]
) -> str | None:
    """Return the language of the name that has most of the words that the shown one
    lacks, or None when no other name has any. English goes before the others, and a
    name whose language is not known comes last.

    The browser has the same rule for the options of the filters."""
    counts = {
        language: sum(word in searchable(name) for word in lacking)
        for language, name in names.items()
        if language != shown
    }
    order = sorted(
        counts,
        key=lambda one: (-counts[one], one != ENGLISH, one == NOT_KNOWN, one),
    )
    return next((one for one in order if counts[one]), None)
