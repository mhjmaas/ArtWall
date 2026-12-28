"""The entries of the lists as Settings shows them, with how many artworks and saved
searches use each."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from artwall.artworks.name_order import name_order
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.entries import LIST_NAMES
from artwall.catalog.lists.ids import find_entries, names_of_entries
from artwall.catalog.lists.other_languages import other_languages


@dataclass(frozen=True)
class ListEntry:
    """A style, tag, or collection to choose from, with how much uses it."""

    id: int
    name: str
    # That of the name, when it has none in the language of the catalog.
    language: str | None
    # The keys of the names that mean it, in any language. None when the name that it
    # shows means another entry, because then nobody can tell the two apart by name.
    meant_by: tuple[str, ...]
    # What belongs here, in a sentence; empty when the user has not said.
    description: str
    # That of the sentence, when it has none in the language of the catalog.
    description_language: str | None
    curator_may_use: bool
    # It came from sidecars or keywords in the pictures.
    from_files: bool
    count: int
    searches: int


def by_any_name(entries: Iterable[ListEntry]) -> dict[str, ListEntry]:
    """Return entries of one list by the keys of the names that mean them."""
    return {key: entry for entry in entries for key in entry.meant_by}


def read_entries(
    connection: sqlite3.Connection, works: Counter[int], searches: Counter[int]
) -> dict[ListName, list[ListEntry]]:
    """Return the entries of every list in the order of their names, with how many
    artworks and saved searches have each, by its ID."""
    lists: dict[ListName, list[ListEntry]] = {name: [] for name in LIST_NAMES}
    meant_by = _names_that_mean(connection)
    languages = other_languages(connection)
    of_sentences = other_languages(connection, part="sentence")
    rows = connection.execute("SELECT * FROM list_entries WHERE listed ORDER BY id")
    for row in sorted(rows, key=lambda one: name_order(one["name"])):
        lists[row["list_name"]].append(
            ListEntry(
                id=row["id"],
                name=row["name"],
                language=languages.get(row["id"]),
                meant_by=meant_by.get(row["id"], ()),
                description=row["description"],
                description_language=of_sentences.get(row["id"]),
                curator_may_use=bool(row["curator_may_use"]),
                from_files=bool(row["from_files"]),
                count=works[row["id"]],
                searches=searches[row["id"]],
            )
        )
    return lists


def _names_that_mean(connection: sqlite3.Connection) -> dict[int, tuple[str, ...]]:
    """Return the keys of the names that mean each entry, by its ID."""
    found: defaultdict[int, list[str]] = defaultdict(list)
    for list_name in LIST_NAMES:
        names = [
            name
            for (name,) in connection.execute(
                "SELECT DISTINCT text FROM entry_texts JOIN list_entries"
                " ON id = entry_id WHERE part = 'name' AND listed AND list_name = ?",
                (list_name,),
            )
        ]
        for key, entry in find_entries(connection, list_name, names).items():
            found[entry.id].append(key)
    shown = names_of_entries(connection, found)
    return {
        entry_id: tuple(keys)
        for entry_id, keys in found.items()
        if name_key(shown[entry_id]) in keys
    }
