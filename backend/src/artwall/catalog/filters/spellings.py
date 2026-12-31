"""What a word of a search is looked for as: itself, or when nothing has it, the words
that are spelled like it."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterable

from artwall.artworks.words import LOOSE, likeness_to

Spellings = tuple[str, ...]
"""What a word of a search is looked for as, each an alternative."""

# Without what stands between them, as in "pierre-auguste" and "albums/sunset_one.jpg".
_PARTS = re.compile(r"[^\W_]+")


def read_words(connection: sqlite3.Connection) -> frozenset[str]:
    """Return the words of all titles, names, and paths, to find misspelled ones among.
    Those too short to be spelled otherwise are left out."""
    texts = [
        text
        for (text,) in connection.execute(
            "SELECT search_text FROM artworks"
            " UNION ALL SELECT search_text FROM entry_texts"
            " WHERE search_text IS NOT NULL"
        )
    ]
    words = {word for text in texts for word in text.split()}
    paths = (
        path for (path,) in connection.execute("SELECT search_paths FROM artworks")
    )
    for text in (*texts, *paths):
        words.update(_PARTS.findall(text))
    return frozenset(word for word in words if _can_be_misspelled(word))


def is_known(connection: sqlite3.Connection, word: str) -> bool:
    """Tell whether any title, name, or path has a word of a search as a part. Names are
    also those of styles, tags, and collections, which the filter drawer finds."""
    found = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM entry_texts WHERE instr(search_text, :word) > 0)"
        " OR EXISTS (SELECT 1 FROM artworks"
        " WHERE instr(search_text, :word) > 0 OR instr(search_paths, :word) > 0)",
        {"word": word},
    )
    return bool(found.fetchone()[0])


def alike_words(word: str, words: Iterable[str]) -> Spellings:
    """Return the words that are spelled like one, in the order of the alphabet. The
    browser has the same rule (`alikeWord` in `lib/searchText.ts`)."""
    if not _can_be_misspelled(word):
        return ()
    likeness = likeness_to(word)
    return tuple(
        sorted(
            other
            for other in words
            # A much longer word only starts alike, as "watched" does like "watch".
            if 5 * min(len(other), len(word)) >= 4 * max(len(other), len(word))
            and _can_be_misspelled(other)
            and likeness(other) >= LOOSE.least
        )
    )


def _can_be_misspelled(word: str) -> bool:
    """Tell whether a word can be spelled otherwise. In a number, each digit counts."""
    return len(word) >= LOOSE.shortest and not word.isdecimal()
