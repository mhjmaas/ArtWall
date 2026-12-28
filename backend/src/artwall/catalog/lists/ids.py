"""The hidden IDs of the entries, which everything points to in place of a name.

An entry can also be one that no list shows: its name is only known because a work, a
saved search, or an earlier name still points to it. So a tag that a user took off a work
stays off when the tag leaves the list, and also when it is added again.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from typing import NamedTuple

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, starter_name
from artwall.catalog.lists.in_searches import ids_in_searches, replace_in_searches
from artwall.core.text import tidy_name


class Entry(NamedTuple):
    """A style, tag, or collection, as its list spells it."""

    id: int
    name: str
    listed: bool
    """A list shows it, so that a user can choose it."""


def find_entries(
    connection: sqlite3.Connection, list_name: ListName, names: Iterable[str]
) -> dict[str, Entry]:
    """Return what names mean, by their keys: the one place that decides it. Names that
    nothing has are left out. An entry can be one that no list shows."""
    keys = [name_key(name) for name in names]
    return {
        key: Entry(entry_id, name, bool(listed))
        for key, entry_id, name, listed in connection.execute(
            "SELECT name_key, id, name, listed FROM list_entries WHERE list_name = ?"
            " AND name_key IN (SELECT value FROM json_each(?))",
            (list_name, json.dumps(keys)),
        )
    }


def find_ids(
    connection: sqlite3.Connection, list_name: ListName, names: Iterable[str]
) -> list[int]:
    """Return the IDs of the entries that names mean."""
    return [one.id for one in find_entries(connection, list_name, names).values()]


def insert_entry(
    connection: sqlite3.Connection,
    list_name: ListName,
    name: str,
    *,
    listed: bool,
    description: str = "",
    curator_may_use: bool = False,
    from_files: bool = False,
    by_user: bool = False,
) -> int:
    """Add an entry with a name that no other one of the list has, and return its ID.
    The database never gives an ID twice."""
    name = tidy_name(name)
    entry_id = connection.execute(
        "INSERT INTO list_entries (list_name, name_key, name, description,"
        " curator_may_use, from_files, by_user, starter, listed)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            list_name,
            name_key(name),
            name,
            description,
            curator_may_use,
            from_files,
            by_user,
            starter_name(list_name, name),
            listed,
        ),
    ).lastrowid
    if entry_id is None:
        raise sqlite3.DatabaseError("The new entry has no ID")
    return entry_id


def names_of_entries(
    connection: sqlite3.Connection, entry_ids: Iterable[int]
) -> dict[int, str]:
    """Return the names of some entries by their IDs."""
    return dict(
        connection.execute(
            "SELECT id, name FROM list_entries"
            " WHERE id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(entry_ids)),),
        ).fetchall()
    )


class EntryIds:
    """Tells the IDs of names that are stored now, each looked up once.

    For a work that is stored again, a name first means the entry that the work has."""

    def __init__(self, connection: sqlite3.Connection, work: int | None = None) -> None:
        """Take the number of the work, or None for new ones."""
        self._connection = connection
        self._ids: dict[tuple[ListName, str], int] = {}
        if work is not None:
            self._ids = {
                (list_name, key): entry_id
                for list_name, key, entry_id in connection.execute(
                    "SELECT list_name, name_key, id FROM list_entries WHERE id IN ("
                    "SELECT entry_id FROM artwork_entries WHERE work = :work"
                    " UNION SELECT style_id FROM artworks WHERE number = :work"
                    " UNION SELECT style_id FROM missing_artworks"
                    " WHERE number = :work)",
                    {"work": work},
                )
            }

    def find_or_add(self, list_name: ListName, name: str) -> int:
        """Return the ID of the entry with this name. A new name gets an entry that no
        list shows, so whoever wants it listed does that first."""
        key = (list_name, name_key(name))
        if key not in self._ids:
            found = find_entries(self._connection, list_name, [name]).get(key[1])
            self._ids[key] = (
                insert_entry(self._connection, list_name, name, listed=False)
                if found is None
                else found.id
            )
        return self._ids[key]


def go_on_as(connection: sqlite3.Connection, old: int, new: int) -> None:
    """Let everything that points to an entry point to another one, and forget it.

    A work that has both keeps the first of the two, with its origin. One that has either
    forgets that the other was taken off."""
    both = {"old": old, "new": new}
    connection.execute(
        "DELETE FROM artwork_entries WHERE entry_id IN (:old, :new) AND EXISTS ("
        "SELECT 1 FROM artwork_entries AS other"
        " WHERE other.work = artwork_entries.work"
        " AND other.taken_off = artwork_entries.taken_off"
        " AND other.entry_id IN (:old, :new)"
        " AND other.position < artwork_entries.position)",
        both,
    )
    connection.execute(
        "UPDATE artwork_entries SET entry_id = :new WHERE entry_id = :old", both
    )
    connection.execute(
        "DELETE FROM artwork_entries WHERE entry_id = :new AND taken_off = 1"
        " AND work IN (SELECT work FROM artwork_entries"
        " WHERE entry_id = :new AND taken_off = 0)",
        both,
    )
    for table in ("artworks", "missing_artworks"):
        connection.execute(
            f"UPDATE {table} SET style_id = :new WHERE style_id = :old", both
        )
    connection.execute(
        "UPDATE earlier_names SET entry_id = :new WHERE entry_id = :old", both
    )
    replace_in_searches(connection, old, new)
    connection.execute("DELETE FROM list_entries WHERE id = ?", (old,))


def forget_unlisted(connection: sqlite3.Connection) -> None:
    """Forget the entries that no list shows and that nothing points to any more."""
    in_searches = set[int]().union(*ids_in_searches(connection))
    connection.execute(
        "DELETE FROM list_entries WHERE NOT listed"
        " AND id NOT IN (SELECT value FROM json_each(?))"
        " AND id NOT IN (SELECT entry_id FROM earlier_names"
        " WHERE entry_id IS NOT NULL)"
        " AND NOT EXISTS (SELECT 1 FROM artwork_entries"
        " WHERE entry_id = list_entries.id)"
        " AND NOT EXISTS (SELECT 1 FROM artworks WHERE style_id = list_entries.id)"
        " AND NOT EXISTS (SELECT 1 FROM missing_artworks"
        " WHERE style_id = list_entries.id)",
        (json.dumps(list(in_searches)),),
    )
