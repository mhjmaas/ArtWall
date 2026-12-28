"""The artists, styles, tags, and collections that saved searches filter by, which each
keeps as JSON lists with the IDs of the entries."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

# Among the artists and the styles, null stands for the works without one.
_COLUMNS = ("artists", "styles", "tags", "collections")


@dataclass(frozen=True)
class EntriesToFilter:
    """The artists, styles, tags, and collections to filter by, by their IDs. None is for
    a kind that filters nothing, and an empty one matches nothing."""

    # None among them stands for the works without an artist, or without a style.
    artists: Sequence[int | None] | None = None
    styles: Sequence[int | None] | None = None
    tags: Sequence[int] | None = None
    collections: Sequence[int] | None = None


def entries_of_search(row: sqlite3.Row) -> EntriesToFilter:
    """Return what a saved search filters by, from its row."""
    return EntriesToFilter(
        artists=decode_ids(row["artists"]) or None,
        styles=decode_ids(row["styles"]) or None,
        tags=[one for one in decode_ids(row["tags"]) if one] or None,
        collections=[one for one in decode_ids(row["collections"]) if one] or None,
    )


def encode_ids(ids: Iterable[int | None]) -> str:
    """Return what is stored for some entries, each of them once."""
    return json.dumps(list(dict.fromkeys(ids)))


def decode_ids(value: str) -> list[int | None]:
    """Return the entries that are stored, with None for the works without one."""
    try:
        ids = json.loads(value)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid entries in saved search") from error
    if not isinstance(ids, list) or not all(
        one is None or isinstance(one, int) for one in ids
    ):
        raise ValueError("Invalid entries in saved search")
    return ids


def ids_in_searches(connection: sqlite3.Connection) -> list[set[int]]:
    """Return the entries that each saved search filters by."""
    return [
        {one for values in row for one in decode_ids(values) if one is not None}
        for row in connection.execute(
            f"SELECT {', '.join(_COLUMNS)} FROM saved_searches"
        )
    ]


def all_in_searches(connection: sqlite3.Connection) -> set[int]:
    """Return the entries that any saved search filters by."""
    return set[int]().union(*ids_in_searches(connection))


def replace_in_searches(
    connection: sqlite3.Connection, old: int, new: int | None
) -> None:
    """Let the saved searches with an entry filter by another one, or take it off."""
    for column in _COLUMNS:
        for name, values in connection.execute(
            f"SELECT name, {column} FROM saved_searches"
        ).fetchall():
            ids = decode_ids(values)
            if old not in ids:
                continue
            kept = [new if one == old else one for one in ids if new or one != old]
            connection.execute(
                f"UPDATE saved_searches SET {column} = ? WHERE name = ?",
                (encode_ids(kept), name),
            )


def entries_in_search(connection: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    """Return the list, the ID, and the name of each entry that one saved search filters
    by."""
    used = " UNION ".join(
        f"SELECT value FROM saved_searches, json_each({column})"
        " WHERE saved_searches.name = :name"
        for column in _COLUMNS
    )
    return connection.execute(
        f"SELECT list_name, id, name FROM list_entries WHERE id IN ({used})",
        {"name": name},
    ).fetchall()
