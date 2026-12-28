"""What each artwork has of the entries: the IDs of its artist and its style, and a row for
each tag and collection, with its origin or that a user took it off.

The rows have the number of the work, which it keeps when its file changes, when it goes
missing, and when it returns. So its rows stay as they are, and a scan only writes those of
new works. Everything above the catalog gets the names of the entries.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import count
from typing import TypedDict

from artwall.artworks.origins import FILE, NameOrigins, Origin, origin_from, origin_text
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.starter_lists import EntryType, ListName
from artwall.catalog.filters.conditions import Condition
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.ids import names_of_entries
from artwall.catalog.lists.other_languages import by_name, other_languages
from artwall.core.text import tidy_name

_Row = tuple[int, int, bool, int, str | None]


@dataclass
class WorkNames:
    """The names of the entries that one work has, in their order. Those of tags and
    collections have an origin, unless a file told them."""

    artist: str | None = None
    style: str | None = None
    tags: dict[str, Origin | None] = field(default_factory=dict)
    collections: dict[str, Origin | None] = field(default_factory=dict)
    removed_tags: list[str] = field(default_factory=list)
    removed_collections: list[str] = field(default_factory=list)
    # The language of the names, but for the artist's, that have none in Artwall's.
    in_other_languages: dict[str, str] = field(default_factory=dict)


def names_of_works(
    connection: sqlite3.Connection, rows: Sequence[sqlite3.Row]
) -> dict[int, WorkNames]:
    """Return what works have by their rows, which have at least their number and the
    IDs of their artist and style. The keys are the numbers."""
    shown = names_of_entries(
        connection,
        {one for row in rows for one in (row["artist_id"], row["style_id"]) if one},
    )
    found = {
        row["number"]: WorkNames(
            shown.get(row["artist_id"]), shown.get(row["style_id"])
        )
        for row in rows
    }
    entries = {
        row["number"]: {row["style_id"]: shown[row["style_id"]]}
        for row in rows
        if row["style_id"]
    }
    for work, entry_id, list_name, name, taken_off, origin in connection.execute(
        "SELECT work, entry_id, list_name, name, taken_off, origin FROM artwork_entries"
        " JOIN list_entries ON list_entries.id = entry_id"
        " WHERE work IN (SELECT value FROM json_each(?))"
        " ORDER BY work, position",
        (json.dumps(list(found)),),
    ):
        names = found[work]
        is_tag = list_name == "tag"
        if taken_off:
            (names.removed_tags if is_tag else names.removed_collections).append(name)
        else:
            hung = names.tags if is_tag else names.collections
            given_by = None if origin is None else origin_from(origin)
            # Of two entries that show the same name, the one that the Curator may not
            # take off again tells where the name is from.
            if name not in hung or (given_by is None or given_by.type != "curator"):
                hung[name] = given_by
            entries.setdefault(work, {})[entry_id] = name
    languages = other_languages(
        connection, {one for own in entries.values() for one in own}
    )
    for work, own in entries.items():
        found[work].in_other_languages = by_name(languages, own)
    return found


def names_on_wall(
    connection: sqlite3.Connection, rows: Sequence[sqlite3.Row]
) -> dict[int, WorkNames]:
    """Return the artist, tags, and collections of works by their rows, without the rest,
    for which the wall has no use. The keys are the numbers."""
    artists = names_of_entries(
        connection, {row["artist_id"] for row in rows if row["artist_id"]}
    )
    found = {row["number"]: WorkNames(artists.get(row["artist_id"])) for row in rows}
    for work, list_name, name in connection.execute(
        "SELECT work, list_name, name FROM artwork_entries"
        " JOIN list_entries ON list_entries.id = entry_id"
        " WHERE work IN (SELECT value FROM json_each(?)) AND taken_off = 0"
        " ORDER BY work, position",
        (json.dumps(list(found)),),
    ):
        names = found[work]
        (names.tags if list_name == "tag" else names.collections)[name] = None
    return found


def all_names(connection: sqlite3.Connection, list_name: EntryType) -> dict[int, str]:
    """Return every name that works can have, in their order and by the IDs of the
    entries: those of the list, and those that no list shows yet."""
    return dict(
        connection.execute(
            "SELECT id, name FROM list_entries WHERE list_name = ? ORDER BY name_key",
            (list_name,),
        ).fetchall()
    )


def entries_of_matches(
    connection: sqlite3.Connection, matching: Condition
) -> Iterator[tuple[int, list[int]]]:
    """Return the tags and collections of every artwork that matches, by its place in the
    catalog order and in that order."""
    # One row for each work, because one for each of its entries takes twice as long.
    for order, entry_ids in connection.execute(
        "SELECT catalog_order, (SELECT group_concat(entry_id) FROM artwork_entries"
        " WHERE work = number AND NOT taken_off)"
        f" FROM artworks WHERE {matching.sql} ORDER BY catalog_order",
        matching.values,
    ):
        yield order, [] if entry_ids is None else list(map(int, entry_ids.split(",")))


def number_of(connection: sqlite3.Connection, artwork_id: str) -> int:
    """Return the number of a work that the catalog has, there or missing."""
    number: int = connection.execute(
        "SELECT number FROM artworks WHERE id = :id"
        " UNION SELECT number FROM missing_artworks WHERE id = :id",
        {"id": artwork_id},
    ).fetchone()[0]
    return number


def next_number(connection: sqlite3.Connection) -> int:
    """Return a number that no work has, there or missing."""
    highest: int = connection.execute(
        "SELECT max((SELECT coalesce(max(number), 0) FROM artworks),"
        " (SELECT coalesce(max(number), 0) FROM missing_artworks),"
        " (SELECT coalesce(max(work), 0) FROM artwork_entries),"
        " (SELECT coalesce(max(work), 0) FROM artwork_texts))"
    ).fetchone()[0]
    return highest + 1


class EntriesInRow(TypedDict):
    """The entries that the row of a work itself has, by their columns."""

    artist_id: int | None
    style_id: int | None


def find_or_add_in_row(record: ArtworkRecord, ids: EntryIds) -> EntriesInRow:
    """Return the artist and the style that a work has, by their IDs. A name that nobody
    has in any language becomes a new one."""
    artist = tidy_name(record.artist or "")
    origin = record.origins.fields.get("artist", FILE)
    return EntriesInRow(
        artist_id=ids.having("artist", artist, origin)[0].id if artist else None,
        style_id=ids.having("style", record.style)[0].id if record.style else None,
    )


def store_names(
    connection: sqlite3.Connection,
    records: Mapping[int, ArtworkRecord],
    ids: EntryIds,
) -> None:
    """Store the tags and collections of new works, by their numbers."""
    connection.executemany(
        "INSERT INTO artwork_entries (work, entry_id, taken_off, position, origin)"
        " VALUES (?, ?, ?, ?, ?)",
        (
            row
            for number, record in records.items()
            for row in _rows_of(number, record, ids)
        ),
    )


def update_names(
    connection: sqlite3.Connection, number: int, record: ArtworkRecord, ids: EntryIds
) -> None:
    """Store the tags and collections of a work in place of those that it had."""
    rows = set(_rows_of(number, record, ids))
    stored = connection.execute(
        "SELECT work, entry_id, taken_off, position, origin FROM artwork_entries"
        " WHERE work = ?",
        (number,),
    ).fetchall()
    if rows != set(map(tuple, stored)):
        connection.execute("DELETE FROM artwork_entries WHERE work = ?", (number,))
        store_names(connection, {number: record}, ids)


def copy_names(
    connection: sqlite3.Connection, copied: Iterable[tuple[int, int]]
) -> None:
    """Give works that copies became the tags and collections of the ones that they were
    copies of, by the numbers of both: first the old one."""
    connection.executemany(
        "INSERT INTO artwork_entries (work, entry_id, taken_off, position, origin)"
        " SELECT ?, entry_id, taken_off, position, origin FROM artwork_entries"
        " WHERE work = ?",
        [(new, old) for old, new in copied],
    )


def _rows_of(number: int, record: ArtworkRecord, ids: EntryIds) -> Iterator[_Row]:
    parts: tuple[tuple[ListName, Sequence[str], NameOrigins, Sequence[str]], ...] = (
        ("tag", record.tags, record.origins.tags, record.removed_tags),
        (
            "collection",
            record.collections,
            record.origins.collections,
            record.removed_collections,
        ),
    )
    hung: dict[int, str | None] = {}
    taken_off: dict[int, None] = {}
    for list_name, names, origins, removed in parts:
        for name in names:
            own = ids.having(list_name, name)
            origin = origins.get(name)
            given_by = None if origin is None else origin_text(origin)
            for one in own:
                # Names that only differ in letter case or spaces are one, the first of
                # them. Two entries that show the same name each keep their own origin.
                hung.setdefault(one.id, given_by if len(own) == 1 else one.origin)
        for name in removed:
            taken_off.update((one.id, None) for one in ids.without(list_name, name))
        for name in names:
            # Another entry that shows the same name stays off.
            taken_off.update((one.id, None) for one in ids.taken_off(list_name, name))
    positions = count()
    for entry_id, given_by in hung.items():
        yield number, entry_id, False, next(positions), given_by
    for entry_id in taken_off:
        if entry_id not in hung:
            yield number, entry_id, True, next(positions), None
