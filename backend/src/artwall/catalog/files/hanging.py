"""Hanging one work at its place on the wall, or taking it off, while the others keep
their order."""

from __future__ import annotations

import sqlite3
from bisect import bisect

from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.artworks.search_text import search_paths
from artwall.artworks.wall_order import wall_key
from artwall.catalog.codec import row_from_record
from artwall.catalog.files.table import StoredFile, add_files
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.on_works import find_or_add_in_row, next_number, update_names
from artwall.catalog.records import delete_works
from artwall.catalog.texts.works import update_texts


def hang(
    connection: sqlite3.Connection,
    work: ArtworkRecord,
    mark: ArtworkKind | None,
    known: tuple[int, EntryIds] | None = None,
) -> None:
    """Add a work with its only file, and the mark that this has by its folder. One that
    the catalog knew before keeps its number, and the entries that it had."""
    rank = _make_room(connection, work.relative_path)
    number, ids = known or (
        next_number(connection),
        EntryIds(connection, language=work.shown_in),
    )
    values = {
        **row_from_record(work, find_or_add_in_row(work, ids)),
        "number": number,
        "catalog_order": rank,
        "search_paths": search_paths([work.relative_path]),
    }
    connection.execute(
        f"INSERT INTO artworks ({', '.join(values)})"
        f" VALUES ({', '.join(f':{column}' for column in values)})",
        values,
    )
    update_names(connection, number, work, ids)
    update_texts(connection, number, work)
    file = StoredFile(
        artwork_id=work.id,
        relative_path=work.relative_path,
        sha256=work.sha256,
        file_size=work.file_size,
        modified_at=work.modified_at,
        missing=False,
        mark=mark,
    )
    add_files(connection, [file])
    connection.execute(
        "UPDATE artwork_files SET file_order = ?"
        " WHERE artwork_id = ? AND relative_path = ?",
        (rank, work.id, work.relative_path),
    )


def take_off(connection: sqlite3.Connection, artwork_id: str) -> None:
    """Remove a work, if it hangs, with all its files, those that are missing too."""
    ranks = connection.execute(
        "SELECT file_order FROM artwork_files WHERE artwork_id = ? AND missing = 0"
        " ORDER BY file_order DESC",
        (artwork_id,),
    ).fetchall()
    delete_works(connection, "artworks", artwork_id)
    connection.execute("DELETE FROM artwork_files WHERE artwork_id = ?", (artwork_id,))
    for (rank,) in ranks:
        _move_after(connection, rank, -1)


def _make_room(connection: sqlite3.Connection, relative_path: str) -> int:
    """Let the works after a new file hang one place further, and return its rank."""
    paths = [
        path
        for (path,) in connection.execute(
            "SELECT relative_path FROM artwork_files WHERE missing = 0"
            " ORDER BY file_order"
        )
    ]
    rank = bisect(paths, wall_key(relative_path), key=wall_key)
    _move_after(connection, rank, 1)
    return rank


def _move_after(connection: sqlite3.Connection, rank: int, places: int) -> None:
    connection.execute(
        "UPDATE artwork_files SET file_order = file_order + ?"
        " WHERE missing = 0 AND file_order >= ?",
        (places, rank),
    )
    connection.execute(
        "UPDATE artworks SET catalog_order = catalog_order + ?"
        " WHERE catalog_order >= ?",
        (places, rank),
    )
