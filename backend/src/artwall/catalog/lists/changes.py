"""Renaming, combining, and removing names of the lists, on every artwork and saved
search, and remembering it for the files that are scanned later."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import replace

from artwall.artworks.origins import NameOrigins, Origins
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key, tag_entry
from artwall.artworks.starter_lists import ListName
from artwall.catalog.codec import detail_from_row, row_from_record, string_list
from artwall.catalog.lists.counts import COLLECTION_SOURCE
from artwall.core.text import tidy_name

# What becomes of a name: another name, the same one, or None when it goes.
Rename = Callable[[str], str | None]

_SEARCH_COLUMNS: dict[ListName, str] = {
    "style": "styles",
    "tag": "tags",
    "collection": "collections",
}


def _renamed(
    names: Sequence[str], origins: NameOrigins, rename: Rename
) -> tuple[tuple[str, ...], NameOrigins]:
    """Rename names, each of them once, and keep their origins."""
    kept: dict[str, str] = {}
    kept_origins = {}
    for name in names:
        new = rename(name)
        if new is None or name_key(new) in kept:
            continue
        kept[name_key(new)] = new
        if name in origins:
            kept_origins[new] = origins[name]
    return tuple(kept.values()), kept_origins


def renamed_record(
    record: ArtworkRecord, list_name: ListName, rename: Rename
) -> ArtworkRecord:
    """Return an artwork with the names of one list renamed or taken off.

    A style that goes has no origin, so that a style can be chosen for it again.
    """
    if list_name == "style":
        style = record.style and rename(record.style)
        fields = dict(record.origins.fields)
        if style is None:
            fields.pop("style", None)
        return replace(
            record, style=style, origins=replace(record.origins, fields=fields)
        )
    if list_name == "tag":
        tags, origins = _renamed(record.tags, record.origins.tags, rename)
        removed, _ = _renamed(
            record.removed_tags, {}, lambda name: rename(name) or name
        )
        return replace(
            record,
            tags=tags,
            removed_tags=removed,
            origins=replace(record.origins, tags=origins),
        )
    collections, origins = _renamed(
        record.collections, record.origins.collections, rename
    )
    removed, _ = _renamed(
        record.removed_collections, {}, lambda name: rename(name) or name
    )
    return replace(
        record,
        collections=collections,
        removed_collections=removed,
        origins=Origins(record.origins.fields, record.origins.tags, origins),
    )


def _rows_with(
    connection: sqlite3.Connection, list_name: ListName, key: str
) -> list[sqlite3.Row]:
    """Return the artworks that have a name of a list."""
    if list_name == "style":
        query, value = "SELECT * FROM artworks WHERE style_key = ?", key
    elif list_name == "tag":
        query, value = (
            "SELECT * FROM artworks WHERE instr(tag_keys, ?) > 0",
            tag_entry(key),
        )
    else:
        return [
            row
            for row in connection.execute(
                "SELECT * FROM artworks WHERE collections != '[]'"
            )
            if any(name_key(name) == key for name in string_list(row["collections"]))
        ]
    return connection.execute(query, (value,)).fetchall()


def _rename_on_artworks(
    connection: sqlite3.Connection, list_name: ListName, key: str, rename: Rename
) -> None:
    for row in _rows_with(connection, list_name, key):
        record = renamed_record(detail_from_row(row), list_name, rename)
        values = row_from_record(record)
        columns = ", ".join(f"{column} = :{column}" for column in values)
        connection.execute(f"UPDATE artworks SET {columns} WHERE id = :id", values)


def _rename_in_saved_searches(
    connection: sqlite3.Connection, list_name: ListName, rename: Rename
) -> None:
    column = _SEARCH_COLUMNS[list_name]
    prefix = COLLECTION_SOURCE if list_name == "collection" else ""

    def rename_value(value: str) -> str | None:
        if not value.startswith(prefix):
            return value
        new = rename(value.removeprefix(prefix))
        return None if new is None else prefix + new

    for name, values in connection.execute(
        f"SELECT name, {column} FROM saved_searches"
    ).fetchall():
        old = string_list(values)
        new, _ = _renamed(old, {}, rename_value)
        if new != old:
            connection.execute(
                f"UPDATE saved_searches SET {column} = ? WHERE name = ?",
                (json.dumps(new), name),
            )


def _remember(
    connection: sqlite3.Connection,
    list_name: ListName,
    old: str,
    new: str | None,
) -> None:
    """Remember what became of a name, also for those that became it before."""
    connection.execute(
        "UPDATE list_changes SET name = ? WHERE list_name = ? AND name = ?",
        (new, list_name, old),
    )
    if new is None or name_key(new) != name_key(old):
        connection.execute(
            "INSERT OR REPLACE INTO list_changes (list_name, name_key, name)"
            " VALUES (?, ?, ?)",
            (list_name, name_key(old), new),
        )
    if new is not None:
        connection.execute(
            "DELETE FROM list_changes WHERE list_name = ? AND name_key = ?",
            (list_name, name_key(new)),
        )


def change_name(
    connection: sqlite3.Connection, list_name: ListName, old: str, new: str | None
) -> None:
    """Give every artwork and saved search with a name of a list another one, or take
    it off with None. The entry of the old name goes, unless it is the new one.

    Both names are as the list spells them, apart from a new one that is not there.
    The entry of the new name is the user's.
    """
    key = name_key(old)

    def rename(name: str) -> str | None:
        return (new if name_key(name) == key else name) or None

    _rename_on_artworks(connection, list_name, key, rename)
    _rename_in_saved_searches(connection, list_name, rename)
    _remember(connection, list_name, old, new)
    if new is not None and name_key(new) == key:
        connection.execute(
            "UPDATE list_entries SET name = ?, by_user = 1"
            " WHERE list_name = ? AND name_key = ?",
            (new, list_name, key),
        )
        return
    if new is not None:
        # The old entry becomes the new one, unless there is one already.
        connection.execute(
            "UPDATE OR IGNORE list_entries SET name = ?, name_key = ?"
            " WHERE list_name = ? AND name_key = ?",
            (new, name_key(new), list_name, key),
        )
        connection.execute(
            "UPDATE list_entries SET by_user = 1 WHERE list_name = ? AND name_key = ?",
            (list_name, name_key(new)),
        )
    connection.execute(
        "DELETE FROM list_entries WHERE list_name = ? AND name_key = ?",
        (list_name, key),
    )


def following_lists(
    connection: sqlite3.Connection,
) -> Callable[[ArtworkRecord], ArtworkRecord]:
    """Return what gives a newly scanned artwork the names of the lists.

    A name that a user renamed or combined gets the new one, a removed one is left
    out, and the others are spelled as the lists do.
    """
    names: dict[ListName, dict[str, str | None]] = {"tag": {}, "collection": {}}
    for list_name, key, name in connection.execute(
        "SELECT list_name, name_key, name FROM list_entries"
        " WHERE list_name IN ('tag', 'collection')"
    ):
        names[list_name][key] = name
    for list_name, key, name in connection.execute(
        "SELECT list_name, name_key, name FROM list_changes"
        " WHERE list_name IN ('tag', 'collection')"
    ):
        names[list_name][key] = name

    def as_listed(listed: dict[str, str | None]) -> Rename:
        return lambda name: listed.get(name_key(name), tidy_name(name))

    def follow(record: ArtworkRecord) -> ArtworkRecord:
        for list_name, listed in names.items():
            record = renamed_record(record, list_name, as_listed(listed))
        return record

    return follow
