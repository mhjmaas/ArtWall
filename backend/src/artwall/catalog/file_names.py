"""Whether details are read from the names of files, and reading them for artwork
that is in the catalog already."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby
from operator import itemgetter
from pathlib import Path, PurePosixPath

from artwall.art_root.file_names import (
    are_a_habit,
    read_file_name,
    read_file_names,
    with_named_details,
)
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.codec import ARTWORK_TABLES, ArtworkTable
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.core.database import connect_database


@dataclass(frozen=True)
class FileNames:
    """Whether the names of files are read, and how many tell anything."""

    read: bool
    pictures: int
    # Those with a file that is named with an artist and a title.
    named: int
    # The first of those files on the wall.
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
        # The paths of each artwork, in the order of the wall as the records are.
        self._paths: dict[str, list[str]] = {}
        for record in records:
            self._paths.setdefault(record.id, []).append(record.relative_path)
        decided = is_reading(connection)
        self._decides = decided is None and len(records) > 0
        self.reading = are_a_habit(self._paths.values()) if decided is None else decided

    def fill_in(self, new: ArtworkRecord) -> ArtworkRecord:
        """Return a new artwork with what the names of its files tell."""
        return with_named_details(new, self._paths[new.id]) if self.reading else new

    def follow_scan(self) -> None:
        """Keep what this scan decided. When names are read from now on, that goes
        for the artwork of an older Artwall too."""
        if self._decides and self.reading:
            _start_reading(self._connection)
        elif self._decides:
            _set_reading(self._connection, False)


def is_reading(connection: sqlite3.Connection) -> bool | None:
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
    for table in ARTWORK_TABLES:
        # Of a work that is there, a copy that is missing tells nothing.
        for artwork_id, paths in _paths_of_works(connection, table):
            if read_file_names(paths) is None:
                continue
            row = connection.execute(
                f"SELECT * FROM {table} WHERE id = ?", (artwork_id,)
            ).fetchone()
            record = detailed_record(connection, row)
            filled_in = with_named_details(record, paths)
            if filled_in != record:
                update_record(connection, filled_in, table)


def _paths_of_works(
    connection: sqlite3.Connection, table: ArtworkTable
) -> list[tuple[str, list[str]]]:
    """Return each work with the paths of its files, in the order of the wall."""
    files = connection.execute(
        "SELECT file.artwork_id, file.relative_path FROM artwork_files AS file"
        f" JOIN {table} ON {table}.id = file.artwork_id WHERE file.missing = ?"
        " ORDER BY file.artwork_id, file.file_order, file.relative_path",
        (table == "missing_artworks",),
    )
    return [
        (artwork_id, [path for _, path in those])
        for artwork_id, those in groupby(files.fetchall(), key=itemgetter(0))
    ]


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
    pictures = connection.execute("SELECT count(*) FROM artworks").fetchone()[0]
    named: dict[str, str] = {}
    for artwork_id, path in connection.execute(
        "SELECT artwork_id, relative_path FROM artwork_files WHERE missing = 0"
        " ORDER BY file_order"
    ):
        if artwork_id not in named and read_file_name(path) is not None:
            named[artwork_id] = path
    example = next(iter(named.values()), None)
    return FileNames(
        read=bool(is_reading(connection)),
        pictures=pictures,
        named=len(named),
        example=None if example is None else PurePosixPath(example).name,
    )
