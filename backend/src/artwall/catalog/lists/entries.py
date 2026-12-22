"""The entries of the lists, and how many artworks and saved searches use each."""

from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass
from typing import get_args

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, starter_entries
from artwall.catalog.codec import string_list
from artwall.core.text import tidy_name

LIST_NAMES: tuple[ListName, ...] = get_args(ListName)


@dataclass(frozen=True)
class ListEntry:
    """A style, tag, or collection to choose from, with how much uses it."""

    name: str
    # What belongs here, in a sentence; empty when the user has not said.
    description: str
    curator_may_use: bool
    # It came from sidecars or keywords in the pictures.
    from_files: bool
    count: int
    searches: int


# The number of artworks and of saved searches with each name, by its key.
NameCounts = dict[ListName, Counter[str]]


def forget_change(
    connection: sqlite3.Connection, list_name: ListName, key: str
) -> None:
    """Forget what became of a name, because a user has it in the list again."""
    connection.execute(
        "DELETE FROM list_changes WHERE list_name = ? AND name_key = ?",
        (list_name, key),
    )


def add_entry(
    connection: sqlite3.Connection,
    list_name: ListName,
    name: str,
    *,
    description: str = "",
    from_files: bool = False,
    by_user: bool = False,
) -> bool:
    """Add a name to a list unless it has one like it, and tell whether it did.

    A name from the files starts switched off, so that only the user adds works to
    it. One that a user made is theirs, which a proposal of the Curator never undoes. One that a user adds again is back, also for newly scanned files.
    """
    name = tidy_name(name)
    key = name_key(name)
    if not key:
        return False
    added = connection.execute(
        "INSERT OR IGNORE INTO list_entries (list_name, name_key, name, description,"
        " curator_may_use, from_files, by_user) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (list_name, key, name, description, not from_files, from_files, by_user),
    ).rowcount
    if added and not from_files:
        forget_change(connection, list_name, key)
    return bool(added)


def add_starter_entries(connection: sqlite3.Connection) -> int:
    """Add the starter entries that are missing, and return how many there were."""
    return sum(
        add_entry(connection, list_name, name, description=description)
        for list_name, entries in starter_entries().items()
        for name, description in entries.items()
    )


def add_names_of_artworks(connection: sqlite3.Connection) -> None:
    """Give every tag and collection that artworks have an entry in the lists, and
    every style: that of a work that returned may have been removed as unused."""
    for column, list_name in (("tags", "tag"), ("collections", "collection")):
        for (names,) in connection.execute(
            f"SELECT DISTINCT {column} FROM artworks WHERE {column} != '[]'"
        ).fetchall():
            for name in string_list(names):
                add_entry(connection, list_name, name, from_files=True)
    for (style,) in connection.execute(
        "SELECT DISTINCT style FROM artworks WHERE style IS NOT NULL"
    ).fetchall():
        add_entry(connection, "style", style)


def read_entries(
    connection: sqlite3.Connection,
    works: NameCounts,
    searches: NameCounts,
) -> dict[ListName, list[ListEntry]]:
    """Return the entries of every list in the order of their names."""
    lists: dict[ListName, list[ListEntry]] = {name: [] for name in LIST_NAMES}
    for row in connection.execute("SELECT * FROM list_entries ORDER BY name_key, name"):
        list_name: ListName = row["list_name"]
        key = row["name_key"]
        lists[list_name].append(
            ListEntry(
                name=row["name"],
                description=row["description"],
                curator_may_use=bool(row["curator_may_use"]),
                from_files=bool(row["from_files"]),
                count=works[list_name][key],
                searches=searches[list_name][key],
            )
        )
    return lists


def switched_off(connection: sqlite3.Connection) -> dict[ListName, set[str]]:
    """Return the keys of the names that the Curator may not use, by list."""
    found: dict[ListName, set[str]] = {name: set() for name in LIST_NAMES}
    for row in connection.execute(
        "SELECT list_name, name_key FROM list_entries WHERE NOT curator_may_use"
    ):
        found[row["list_name"]].add(row["name_key"])
    return found


def find_entry(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> str | None:
    """Return a name as the list spells it, or None if it is not there."""
    row = connection.execute(
        "SELECT name FROM list_entries WHERE list_name = ? AND name_key = ?",
        (list_name, name_key(name)),
    ).fetchone()
    return None if row is None else str(row["name"])


def entry_names(connection: sqlite3.Connection, list_name: ListName) -> list[str]:
    """Return the names of a list in their order."""
    return [
        row["name"]
        for row in connection.execute(
            "SELECT name FROM list_entries WHERE list_name = ? ORDER BY name_key, name",
            (list_name,),
        )
    ]


def describe_entry(
    connection: sqlite3.Connection,
    list_name: ListName,
    name: str,
    description: str | None,
    curator_may_use: bool | None,
) -> bool:
    """Change what an entry says and whether the Curator may use it, or tell that
    there is no such entry. None leaves it as it is. The entry is the user's now."""
    found = connection.execute(
        "UPDATE list_entries SET description = coalesce(?, description),"
        " curator_may_use = coalesce(?, curator_may_use), by_user = 1"
        " WHERE list_name = ? AND name_key = ?",
        (description, curator_may_use, list_name, name_key(name)),
    ).rowcount
    return bool(found)
