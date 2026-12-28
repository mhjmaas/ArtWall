"""The hidden IDs of the entries, which everything points to in place of a name.

An entry can also be one that no list shows: its name is only known because a work, a
saved search, or an earlier name still points to it. So a tag that a user took off a work
stays off when the tag leaves the list, and also when it is added again.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, starter_name
from artwall.core.text import tidy_name

# What a saved search filters by is kept as the IDs of entries, in these columns. In the
# first, null stands for the works without a style.
SEARCH_COLUMNS: dict[ListName, str] = {
    "style": "styles",
    "tag": "tags",
    "collection": "collections",
}


def find_ids(
    connection: sqlite3.Connection, list_name: ListName, names: Iterable[str]
) -> list[int]:
    """Return the entries with these names, also those that no list shows. Names that
    nothing has are left out."""
    keys = [name_key(name) for name in names]
    return [
        entry_id
        for (entry_id,) in connection.execute(
            "SELECT id FROM list_entries WHERE list_name = ?"
            " AND name_key IN (SELECT value FROM json_each(?))",
            (list_name, json.dumps(keys)),
        )
    ]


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
    """Tells the IDs of names that are stored now, each looked up once. A name that is
    new gets an entry that no list shows, so whoever wants it listed does that first."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._ids: dict[tuple[ListName, str], int] = {}

    def of(self, list_name: ListName, name: str) -> int:
        """Return the ID of the entry with this name."""
        key = (list_name, name_key(name))
        if key not in self._ids:
            row = self._connection.execute(
                "SELECT id FROM list_entries WHERE list_name = ? AND name_key = ?", key
            ).fetchone()
            self._ids[key] = (
                insert_entry(self._connection, list_name, name, listed=False)
                if row is None
                else row[0]
            )
        return self._ids[key]


def go_on_as(connection: sqlite3.Connection, old: int, new: int) -> None:
    """Let everything that points to an entry point to another one, and forget it.

    A work that has both keeps the first of the two, with its origin."""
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
    for table in ("artworks", "missing_artworks"):
        connection.execute(
            f"UPDATE {table} SET style_id = :new WHERE style_id = :old", both
        )
    connection.execute(
        "UPDATE earlier_names SET entry_id = :new WHERE entry_id = :old", both
    )
    replace_in_searches(connection, old, new)
    connection.execute("DELETE FROM list_entries WHERE id = ?", (old,))


def replace_in_searches(
    connection: sqlite3.Connection, old: int, new: int | None
) -> None:
    """Let the saved searches with an entry filter by another one, or take it off."""
    for column in SEARCH_COLUMNS.values():
        for name, values in connection.execute(
            f"SELECT name, {column} FROM saved_searches"
        ).fetchall():
            ids: list[int | None] = json.loads(values)
            if old not in ids:
                continue
            kept = [new if one == old else one for one in ids if new or one != old]
            connection.execute(
                f"UPDATE saved_searches SET {column} = ? WHERE name = ?",
                (json.dumps(list(dict.fromkeys(kept))), name),
            )


def ids_in_searches(connection: sqlite3.Connection) -> list[set[int]]:
    """Return the entries that each saved search filters by."""
    columns = ", ".join(SEARCH_COLUMNS.values())
    return [
        {one for values in row for one in json.loads(values) if one is not None}
        for row in connection.execute(f"SELECT {columns} FROM saved_searches")
    ]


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
