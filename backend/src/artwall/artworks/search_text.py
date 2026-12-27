"""How artists, years, styles, tags, and words are compared, and what is stored for it."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from functools import lru_cache
from typing import TypedDict

from artwall.artworks.periods import period_of
from artwall.artworks.record import ArtworkRecord
from artwall.core.text import tidy_name

# Letters with a stroke, and joined ones, do not come apart into a letter and a mark.
_PLAIN_LETTERS = str.maketrans(
    {"ø": "o", "ł": "l", "đ": "d", "æ": "ae", "œ": "oe", "ß": "ss"}
)


def searchable(text: str) -> str:
    """Return text without letter case or accents. The frontend has the same rule."""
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


def tag_entry(tag: str) -> str:
    """Return a tag as it stands in the tag keys. No key has a line break."""
    return f"\n{name_key(tag)}\n"


class SearchColumns(TypedDict):
    """What the catalog stores with an artwork to filter and search by. Without an
    artist or a style, its key is empty."""

    artist_key: str
    period: str
    tag_keys: str
    search_text: str
    style_key: str


def _search_lines(lines: Iterable[str]) -> str:
    return "\n".join(" ".join(searchable(line).split()) for line in lines)


def search_paths(relative_paths: Iterable[str]) -> str:
    """Return the names and folders of all files of an artwork, to search in."""
    return _search_lines(relative_paths)


def search_columns(record: ArtworkRecord) -> SearchColumns:
    """Derive the columns that every write of an artwork's metadata has to include."""
    # One line each. The title is the first, so that it can be searched by itself.
    lines = (record.title, record.artist or "")
    return SearchColumns(
        artist_key=name_key(record.artist or ""),
        period=period_of(record.year),
        tag_keys="".join(dict.fromkeys(map(tag_entry, record.tags))),
        search_text=_search_lines(lines),
        style_key=name_key(record.style or ""),
    )
