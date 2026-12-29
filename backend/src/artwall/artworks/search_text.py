"""How names, years, and words are compared, and what is stored for it."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from functools import lru_cache
from typing import TypedDict

from artwall.artworks.periods import period_of
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import texts_of
from artwall.core.text import tidy_name

# Letters with a stroke, and joined ones, do not come apart into a letter and a mark.
_PLAIN_LETTERS = str.maketrans(
    {"ø": "o", "ł": "l", "đ": "d", "æ": "ae", "œ": "oe", "ß": "ss"}
)


def searchable(text: str) -> str:
    """Return text without letter case or accents. The frontend has the same rule."""
    if text.isascii():
        return text.lower()  # Most are, and nothing else changes in them.
    letters = unicodedata.normalize("NFKD", text)
    if not letters.isascii():
        letters = "".join(
            letter for letter in letters if unicodedata.category(letter)[0] != "M"
        )
    return letters.lower().translate(_PLAIN_LETTERS)


def search_terms(query: str) -> list[str]:
    """Return the words that all have to be found, each only once."""
    return list(dict.fromkeys(searchable(query).split()))


# Artworks share few artists and tags, so this saves most of the work.
@lru_cache(maxsize=10_000)
def name_key(name: str) -> str:
    """Return what the spellings of one artist or tag have in common."""
    return tidy_name(name).lower()


class SearchColumns(TypedDict):
    """What the catalog stores with an artwork to filter and search by."""

    period: str
    search_text: str


def search_line(text: str) -> str:
    """Return a title or a name to search in, on one line."""
    return " ".join(searchable(text).split())


def search_lines(texts: Iterable[str]) -> str:
    """Return texts to search in, each on a line of its own, so that no word is found
    across two of them. Those that read the same are there once."""
    return "\n".join(dict.fromkeys(filter(None, map(search_line, texts))))


def search_paths(relative_paths: Iterable[str]) -> str:
    """Return the names and folders of all files of an artwork, to search in."""
    return "\n".join(map(search_line, relative_paths))


def search_columns(record: ArtworkRecord) -> SearchColumns:
    """Derive the columns that every write of an artwork's metadata has to include.

    A search finds a work by its title in any language, also by an outdated one and by
    one whose language is not known. So a switch of the language writes no work."""
    titles = texts_of(record, "title").values()
    return SearchColumns(
        period=period_of(record.year),
        search_text=search_lines(one.text for one in titles),
    )
