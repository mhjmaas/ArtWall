"""Whether details are read from the names of files, and reading them for artwork
that is in the catalog already."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from artwall.art_root.file_names import (
    are_a_habit,
    read_file_name,
    with_named_details,
)
from artwall.artworks.record import ArtworkRecord, path_in_id
from artwall.catalog.codec import ARTWORK_TABLES, detail_from_row, update_row
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.core.database import connect_database


@dataclass(frozen=True)
class FileNames:
    """Whether the names of files are read, and how many tell anything."""

    read: bool
    pictures: int
    # Those named with an artist and a title.
    named: int
    # The first of them on the wall.
    example: str | None


class NamesToRead:
    """What a scan reads from the names of the files that it found.

    The first scan that finds art decides whether names are read, by how many of them
    tell the artist and the title. After that, only a user does.
    """

    def __init__(
        self, connection: sqlite3.Connection, records: Sequence[ArtworkRecord]
    ) -> None:
        self._connection = connection
        decided = _is_reading(connection)
        self._decides = decided is None and len(records) > 0
        self.reading = (
            are_a_habit(record.relative_path for record in records)
            if decided is None
            else decided
        )

    def fill_in(self, new: ArtworkRecord) -> ArtworkRecord:
        """Return a new artwork with what its file name tells."""
        return with_named_details(new) if self.reading else new

    def follow_scan(self) -> None:
        """Keep what this scan decided. When names are read from now on, that goes
        for the artwork of an older Artwall too."""
        if self._decides and self.reading:
            _start_reading(self._connection)
        elif self._decides:
            _set_reading(self._connection, False)


def _is_reading(connection: sqlite3.Connection) -> bool | None:
    """Tell whether file names are read, or None while nothing decided that."""
    row = connection.execute("SELECT reading FROM file_names").fetchone()
    return None if row is None else bool(row["reading"])


def _set_reading(connection: sqlite3.Connection, reading: bool) -> None:
    connection.execute(
        "INSERT OR REPLACE INTO file_names (one, reading) VALUES (1, ?)", (reading,)
    )


def _start_reading(connection: sqlite3.Connection) -> None:
    """Read file names from now on, and fill in what the artwork that is there lacks."""
    _set_reading(connection, True)
    works = [
        (table, artwork_id)
        for table in ARTWORK_TABLES
        for artwork_id, path in connection.execute(
            f"SELECT id, relative_path FROM {table}"
        )
        if read_file_name(path) is not None
    ]
    for table, artwork_id in works:
        row = connection.execute(
            f"SELECT * FROM {table} WHERE id = ?", (artwork_id,)
        ).fetchone()
        record = detail_from_row(row)
        former_ids = connection.execute(
            "SELECT former_id FROM former_ids WHERE artwork_id = ?", (artwork_id,)
        )
        filled_in = with_named_details(
            record, [path_in_id(former_id) for (former_id,) in former_ids]
        )
        if filled_in != record:
            update_row(connection, filled_in, table)


class FileNameStore:
    """Keeps whether file names are read, in the same database as the catalog."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    def get(self) -> FileNames:
        """Return whether file names are read, and how many tell anything."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            return _summary(connection)

    def would_read(self, records: Sequence[ArtworkRecord]) -> bool:
        """Tell whether a scan that found these artworks reads their file names."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            return NamesToRead(connection, records).reading

    def switch(self, reading: bool) -> FileNames:
        """Read file names from now on, also those of artwork that is there already,
        or read no more of them. What was read stays."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            if reading:
                _start_reading(connection)
                advance_snapshot(connection)
            else:
                _set_reading(connection, False)
            return _summary(connection)


def _summary(connection: sqlite3.Connection) -> FileNames:
    rows = connection.execute(
        "SELECT relative_path FROM artworks ORDER BY catalog_order"
    ).fetchall()
    named = [path for (path,) in rows if read_file_name(path) is not None]
    return FileNames(
        read=bool(_is_reading(connection)),
        pictures=len(rows),
        named=len(named),
        example=PurePosixPath(named[0]).name if named else None,
    )
