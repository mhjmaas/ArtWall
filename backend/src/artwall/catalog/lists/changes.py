"""Renaming, combining, and removing the entries of the lists, and remembering their
earlier names for the files that are scanned later.

Works and saved searches point to an entry, so a new name reaches all of them without
writing any."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import cache

from artwall.artworks.origins import NameOrigins
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.entries import find_entry, forget_earlier_name
from artwall.catalog.lists.ids import (
    Entry,
    find_ids,
    forget_unlisted,
    go_on_as,
)
from artwall.catalog.lists.in_searches import replace_in_searches
from artwall.core.text import tidy_name

# What becomes of a name from a file: the name of its entry, or None when it goes.
_Follow = Callable[[str], str | None]


def rename_entry(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry, name: str
) -> None:
    """Give an entry a name that no other one of the list has. It is the user's now."""
    # What was taken off a work under the new name, before the list had it.
    for unlisted in find_ids(connection, list_name, [name]):
        if unlisted != entry.id:
            go_on_as(connection, unlisted, entry.id)
    if name_key(name) != name_key(entry.name):
        _remember(connection, list_name, entry.name, entry.id)
    forget_earlier_name(connection, list_name, name)
    connection.execute(
        "UPDATE list_entries SET name = ?, name_key = ?, by_user = 1 WHERE id = ?",
        (tidy_name(name), name_key(name), entry.id),
    )


def combine_entries(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry, target: Entry
) -> None:
    """Let one entry go on as another one, which is the user's now."""
    go_on_as(connection, entry.id, target.id)
    _remember(connection, list_name, entry.name, target.id)
    forget_earlier_name(connection, list_name, target.name)
    connection.execute("UPDATE list_entries SET by_user = 1 WHERE id = ?", (target.id,))


def remove_entry(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry
) -> None:
    """Take an entry off its list, every work, and every saved search.

    Where a user took it off before, it stays off, also when the name is added again. A
    style that goes has no origin, so that a style can be chosen for the work again."""
    connection.execute(
        "DELETE FROM artwork_entries WHERE entry_id = ? AND NOT taken_off", (entry.id,)
    )
    for table in ("artworks", "missing_artworks"):
        connection.execute(
            f"UPDATE {table} SET style_id = NULL,"
            " origins = json_remove(origins, '$.fields.style') WHERE style_id = ?",
            (entry.id,),
        )
    replace_in_searches(connection, entry.id, None)
    connection.execute(
        "UPDATE earlier_names SET entry_id = NULL WHERE entry_id = ?", (entry.id,)
    )
    _remember(connection, list_name, entry.name, None)
    connection.execute("UPDATE list_entries SET listed = 0 WHERE id = ?", (entry.id,))
    forget_unlisted(connection)


def _remember(
    connection: sqlite3.Connection, list_name: ListName, name: str, now: int | None
) -> None:
    """Remember which entry has an earlier name now, or that none has."""
    connection.execute(
        "INSERT OR REPLACE INTO earlier_names (list_name, name_key, entry_id)"
        " VALUES (?, ?, ?)",
        (list_name, name_key(name), now),
    )


def tags_following_lists(
    connection: sqlite3.Connection, tags: Sequence[str]
) -> tuple[str, ...]:
    """Return tags from a file as a newly scanned artwork gets them."""
    return _followed(tags, {}, _following(connection, "tag"))[0]


def following_lists(
    connection: sqlite3.Connection,
) -> Callable[[ArtworkRecord], ArtworkRecord]:
    """Return what gives a newly scanned artwork the names of the lists."""
    follow_tag = _following(connection, "tag")
    follow_collection = _following(connection, "collection")

    def follow(record: ArtworkRecord) -> ArtworkRecord:
        origins = record.origins
        tags, of_tags = _followed(record.tags, origins.tags, follow_tag)
        collections, of_collections = _followed(
            record.collections, origins.collections, follow_collection
        )
        return replace(
            record,
            tags=tags,
            collections=collections,
            origins=replace(origins, tags=of_tags, collections=of_collections),
        )

    return follow


def _following(connection: sqlite3.Connection, list_name: ListName) -> _Follow:
    """Return what becomes of a name from a file.

    An earlier name gets that of its entry now, or is left out when the entry was
    removed, and the others are spelled as the list does.
    """
    earlier: dict[str, str | None] = dict(
        connection.execute(
            "SELECT earlier.name_key, name FROM earlier_names AS earlier"
            " LEFT JOIN list_entries ON id = entry_id WHERE earlier.list_name = ?",
            (list_name,),
        ).fetchall()
    )

    @cache
    def follow(name: str) -> str | None:
        if name_key(name) in earlier:
            return earlier[name_key(name)]
        found = find_entry(connection, list_name, name)
        return tidy_name(name) if found is None else found.name

    return follow


def _followed(
    names: Sequence[str], origins: NameOrigins, follow: _Follow
) -> tuple[tuple[str, ...], NameOrigins]:
    """Return the names as they are now, each of them once, with their origins."""
    kept: dict[str, str] = {}
    kept_origins = {}
    for name in names:
        new = follow(name)
        if new is None or name_key(new) in kept:
            continue
        kept[name_key(new)] = new
        if name in origins:
            kept_origins[new] = origins[name]
    return tuple(kept.values()), kept_origins
