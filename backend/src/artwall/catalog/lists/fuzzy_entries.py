"""Finding words that are spelled like a search term.

Where `entries_with_word` looks for a word as a substring, this looks for words
spelled a little different, as a user who types quickly does. It uses the `LOOSE`
likeness, which is meant for names that a user chooses from.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from difflib import SequenceMatcher

from artwall.artworks.words import LOOSE


def _alike_words(word: str, words: set[str]) -> set[str]:
    """Return the indexed words that are spelled like one, at LOOSE likeness.

    The shorter word must be at least 80% of the longer one's length, so that a
    word does not match a much shorter or longer one just because they share a
    prefix, as in "watchde" and "watch"."""
    found: set[str] = set()
    compared = SequenceMatcher(None, "", word)
    for other in words:
        if other == word:
            found.add(other)
        elif min(len(word), len(other)) >= LOOSE.shortest:
            # The shorter word must be at least 80% of the longer one's length.
            if 5 * min(len(other), len(word)) < 4 * max(len(other), len(word)):
                continue
            # Most words are ruled out by their lengths, which is much faster.
            if 2 * min(len(other), len(word)) < LOOSE.least * (len(other) + len(word)):
                continue
            compared.set_seq1(other)
            if compared.quick_ratio() >= LOOSE.least:
                score = compared.ratio()
                if score >= LOOSE.least:
                    found.add(other)
    return found


class FuzzyWords:
    """The words of all searchable texts, for finding words spelled like one.

    Built once per catalog snapshot, because reading every text and comparing
    every word takes too long for each search term."""

    def __init__(self, words: set[str]) -> None:
        """Take the set of all indexed words."""
        self._words = words

    def alike(self, word: str) -> set[str]:
        """Return the indexed words that are spelled like one."""
        return _alike_words(word, self._words)


class FuzzyEntries:
    """The words of all entry names, by which entries have them.

    For finding entries whose names have a word spelled like a search term."""

    def __init__(self, having: dict[str, set[int]]) -> None:
        """Take the indexed words, each with the IDs of the entries that have it."""
        self._having = having
        self._words = FuzzyWords(set(having))

    def matching(self, word: str) -> set[int]:
        """Return the entry IDs that have a word spelled like one."""
        found: set[int] = set()
        for alike in self._words.alike(word):
            found |= self._having[alike]
        return found


def read_fuzzy_entries(connection: sqlite3.Connection) -> FuzzyEntries:
    """Return the entries of all names to search in, by every word of those names.

    The `search_text` column is already normalized, so its words can be split directly.
    """
    having: defaultdict[str, set[int]] = defaultdict(set)
    for entry_id, text in connection.execute(
        "SELECT entry_id, search_text FROM entry_texts"
        " WHERE search_text IS NOT NULL"
    ):
        for word in text.split():
            having[word].add(entry_id)
    return FuzzyEntries(dict(having))


def read_fuzzy_title_words(connection: sqlite3.Connection) -> FuzzyWords:
    """Return the words of all titles to search in.

    The `search_text` column is already normalized, so its words can be split directly.
    The words are returned so that a search can look for them with `instr`, which
    respects the tables that the Curator may know of the art."""
    words: set[str] = set()
    for (text,) in connection.execute("SELECT search_text FROM artworks"):
        words.update(text.split())
    return FuzzyWords(words)
