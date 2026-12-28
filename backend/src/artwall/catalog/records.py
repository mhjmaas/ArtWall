"""Reading artworks from the catalog as records, and storing one as it is now, together
with what they have of the lists."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.codec import (
    ArtworkTable,
    detail_from_row,
    record_from_row,
    row_from_record,
)
from artwall.catalog.lists.artists import forget_unused_artists
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.on_works import (
    entries_in_row,
    names_of_works,
    names_on_wall,
    update_names,
)


def wall_records(
    connection: sqlite3.Connection, rows: Sequence[sqlite3.Row]
) -> list[ArtworkRecord]:
    """Return artworks by their rows, with only the fields that the wall uses."""
    names = names_on_wall(connection, rows)
    return [record_from_row(row, names[row["number"]]) for row in rows]


def detailed_records(
    connection: sqlite3.Connection, rows: Sequence[sqlite3.Row]
) -> list[ArtworkRecord]:
    """Return artworks by their rows, with everything but their places."""
    names = names_of_works(connection, rows)
    return [detail_from_row(row, names[row["number"]]) for row in rows]


def detailed_record(connection: sqlite3.Connection, row: sqlite3.Row) -> ArtworkRecord:
    """Return one artwork by its row, with everything but its places."""
    return detailed_records(connection, [row])[0]


def update_record(
    connection: sqlite3.Connection,
    record: ArtworkRecord,
    table: ArtworkTable = "artworks",
) -> None:
    """Store everything about an artwork as it is now. The artist that it had is
    forgotten when nothing else has them."""
    number, artist_id = connection.execute(
        f"SELECT number, artist_id FROM {table} WHERE id = ?", (record.id,)
    ).fetchone()
    ids = EntryIds.of_work(connection, number)
    values = row_from_record(record, entries_in_row(connection, record, ids))
    columns = ", ".join(f"{column} = :{column}" for column in values)
    connection.execute(f"UPDATE {table} SET {columns} WHERE id = :id", values)
    update_names(connection, number, record, ids)
    if values["artist_id"] != artist_id:
        forget_unused_artists(connection, [artist_id])


def delete_works(
    connection: sqlite3.Connection, table: ArtworkTable, artwork_id: str | None = None
) -> None:
    """Delete a work of a table, or all of them, with everything that is kept by its
    number. Its files and what else has its Artwork ID are up to the caller."""
    which = "" if artwork_id is None else " WHERE id = ?"
    values = () if artwork_id is None else (artwork_id,)
    connection.execute(
        f"DELETE FROM artwork_entries WHERE work IN (SELECT number FROM {table}{which})",
        values,
    )
    connection.execute(f"DELETE FROM {table}{which}", values)
