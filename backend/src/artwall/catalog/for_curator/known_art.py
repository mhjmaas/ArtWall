"""The works of art as the Curator may know them, and matching them by only that.

Of most works it may know everything. For the others, a search looks in tables of its own,
with what the Curator may know in place of what is stored."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from functools import lru_cache

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key, search_paths
from artwall.catalog.codec import row_from_record
from artwall.catalog.files.folders import parent_of
from artwall.catalog.filters.conditions import Condition, all_of, any_of
from artwall.catalog.folder_marks import mark_of, read_marks
from artwall.catalog.for_curator.known_details import MarkIn, known_to_curator
from artwall.catalog.lists.ids import find_entries
from artwall.catalog.lists.on_works import EntriesInRow
from artwall.catalog.queries import read_artworks


def marks_of_folders(connection: sqlite3.Connection) -> MarkIn:
    """Return what tells the mark of a folder."""
    marks = read_marks(connection)
    return lru_cache(maxsize=None)(lambda folder: mark_of(folder, marks))


def read_known(
    connection: sqlite3.Connection, ids: Sequence[str]
) -> list[ArtworkRecord]:
    """Return works of art by their IDs, with only what the Curator may know."""
    return [known for _, known in read_with_known(connection, ids)]


def read_with_known(
    connection: sqlite3.Connection, ids: Sequence[str]
) -> list[tuple[ArtworkRecord, ArtworkRecord]]:
    """Return the same works, each as it is stored and as the Curator may know it."""
    mark_in = marks_of_folders(connection)
    return [
        (record, known_to_curator(record, mark_in))
        for record in read_artworks(connection, ids)
    ]


def narrowed_art(connection: sqlite3.Connection) -> list[ArtworkRecord]:
    """Return the art of which the Curator may not know everything, as it knows it."""
    mark_in = marks_of_folders(connection)
    ids = [
        artwork_id
        for artwork_id, names_read, elsewhere in connection.execute(
            "SELECT id, names_read, id IN (SELECT artwork_id FROM artwork_files"
            " WHERE missing = 0 AND mark IS NOT 'art') FROM artworks WHERE kind = 'art'"
        )
        if elsewhere
        or any(
            mark_in(parent_of(path)) != "art"
            for path in json.loads(names_read).values()
        )
    ]
    return read_known(connection, ids)


def artists_known(
    connection: sqlite3.Connection, works: Sequence[ArtworkRecord]
) -> dict[str, int]:
    """Return the IDs of the artists as the Curator knows them in the works of which it
    may not know everything, by the keys of their names. One who is no entry, because the
    user sees another file's, has a number of their own."""
    names = {work.artist for work in works if work.artist}
    found = find_entries(connection, "artist", names)
    without = sorted({name_key(name) for name in names} - found.keys())
    return {key: one.id for key, one in found.items()} | {
        key: -number for number, key in enumerate(without, 1)
    }


def by_what_it_knows(
    connection: sqlite3.Connection,
    chosen: Condition,
    works: Sequence[ArtworkRecord],
    artists: Mapping[str, int],
) -> Condition:
    """Match the works by what the Curator may know of them.

    For those of which it may not know everything, the condition applies to tables with
    only what it may know, which have the names of the real ones. Artists has the IDs."""
    if not works:
        return chosen
    for table in ("artworks", "artwork_files"):
        connection.execute(
            f"CREATE TEMP TABLE known_{table} AS SELECT * FROM {table} WHERE 0"
        )
    # What they have of the lists is that of the real ones, by the same numbers.
    real = {
        row["id"]: row
        for row in connection.execute(
            "SELECT artworks.id, number, style_id, artist_id, name AS artist"
            " FROM artworks LEFT JOIN list_entries ON list_entries.id = artist_id"
        )
    }

    def entries_of(work: ArtworkRecord) -> EntriesInRow:
        row = real[work.id]
        artist_id = row["artist_id"]
        if work.artist != row["artist"]:
            artist_id = artists.get(name_key(work.artist or ""))
        return {"artist_id": artist_id, "style_id": row["style_id"]}

    _insert(
        connection,
        "known_artworks",
        (
            {
                **row_from_record(work, entries_of(work)),
                "number": real[work.id]["number"],
                "catalog_order": 0,
                "search_paths": search_paths(
                    place.relative_path for place in work.places
                ),
            }
            for work in works
        ),
    )
    _insert(
        connection,
        "known_artwork_files",
        (
            {
                "artwork_id": work.id,
                "relative_path": place.relative_path,
                "missing": False,
            }
            for work in works
            for place in work.places
        ),
    )
    return any_of(
        [
            all_of([Condition("id NOT IN (SELECT id FROM known_artworks)"), chosen]),
            Condition(
                "id IN (WITH artworks AS (SELECT * FROM temp.known_artworks),"
                " artwork_files AS (SELECT * FROM temp.known_artwork_files)"
                f" SELECT id FROM artworks WHERE {chosen.sql})",
                chosen.values,
            ),
        ]
    )


def _insert(
    connection: sqlite3.Connection, table: str, rows: Iterable[dict[str, object]]
) -> None:
    for row in rows:
        connection.execute(
            f"INSERT INTO temp.{table} ({', '.join(row)})"
            f" VALUES ({', '.join('?' * len(row))})",
            tuple(row.values()),
        )
