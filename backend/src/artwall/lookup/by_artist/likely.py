"""Putting the works of an artist in the order in which one is likely to be the user's,
because comparing the pictures of a well-known artist takes minutes."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from artwall.artworks.search_text import searchable
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import Source

_SHORTEST = 4
"""From how many letters a word tells something about a title, in most languages."""


def likely_first(
    works: Sequence[tuple[Source, SourceResult]],
    titles: Iterable[str],
    artist: str,
    year: int | None,
) -> list[tuple[Source, SourceResult]]:
    """Return the works, those first whose title has most words of the user's titles,
    and of those the ones of the same year. The rest stays in the order it has."""
    own = _words(titles) - _words([artist])

    def unlikely(work: tuple[Source, SourceResult]) -> tuple[int, bool]:
        result = work[1]
        shared = own & _words([result.title or "", *result.names])
        return -len(shared), year is None or result.year != year

    return sorted(works, key=unlikely)


def _words(texts: Iterable[str]) -> set[str]:
    return {
        word
        for text in texts
        for word in re.findall(r"[^\W\d_]+", searchable(text))
        if len(word) >= _SHORTEST
    }
