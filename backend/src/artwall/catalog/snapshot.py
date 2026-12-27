"""Merge scanned records and publish catalog snapshots with SQLite staging."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.codec import ARTWORK_TABLES, detail_from_row, row_from_record
from artwall.catalog.missing import Missing, count_missing
from artwall.core.codes import ToldError, told


@dataclass(frozen=True)
class CatalogCommit:
    """When the latest scan was published, and the number of artworks in it."""

    committed_at: float
    count: int
    missing: Missing
    # Goes up with every edit since then, too.
    snapshot: int


class NoArtFoundError(ToldError):
    """Raised instead of replacing a catalog with artwork by an empty one."""

    def __init__(self) -> None:
        super().__init__(
            told("no-art-found"), "No art was found, so the last catalog is kept"
        )


def merge_record(
    record: ArtworkRecord,
    previous: ArtworkRecord | None,
    complete: Callable[[ArtworkRecord], ArtworkRecord],
) -> ArtworkRecord:
    """Keep everything that is stored about an artwork but the facts about its file.

    A new one is completed, such as with the names of the lists as a user changed them.
    """
    if previous is None:
        return complete(record)
    return replace(
        previous,
        id=record.id,
        sha256=record.sha256,
        relative_path=record.relative_path,
        width=record.width,
        height=record.height,
        orientation=record.orientation,
        format=record.format,
        file_size=record.file_size,
        modified_at=record.modified_at,
    )


def load_details(
    connection: sqlite3.Connection, artwork_id: str | None
) -> ArtworkRecord | None:
    """Return what is stored about an artwork, also about one that is missing."""
    for table in ARTWORK_TABLES if artwork_id is not None else ():
        row = connection.execute(
            f"SELECT * FROM {table} WHERE id = ?", (artwork_id,)
        ).fetchone()
        if row is not None:
            return detail_from_row(row)
    return None


def _stage_record(connection: sqlite3.Connection, record: ArtworkRecord) -> None:
    values = {
        **row_from_record(record),
        # Worked out for all artworks together, once their files are in the catalog.
        "catalog_order": 0,
        "search_paths": "",
    }
    connection.execute(
        f"INSERT INTO temp.staged_artworks ({', '.join(values)})"
        f" VALUES ({', '.join(f':{column}' for column in values)})",
        values,
    )


def stage_records(
    connection: sqlite3.Connection,
    records: Iterable[ArtworkRecord],
    load_previous: Callable[[str], ArtworkRecord | None],
    complete: Callable[[ArtworkRecord], ArtworkRecord],
) -> None:
    """Stage one merged record of each artwork while previous catalog rows remain
    readable. A new one is completed first."""
    connection.execute("DROP TABLE IF EXISTS temp.staged_artworks")
    connection.execute(
        "CREATE TEMP TABLE staged_artworks AS SELECT * FROM artworks WHERE 0"
    )
    for record in records:
        previous = load_previous(record.id)
        _stage_record(connection, merge_record(record, previous, complete))


def remember_former_ids(
    connection: sqlite3.Connection, goes_on: Mapping[str, str]
) -> None:
    """Keep every former Artwork ID of the published artworks findable."""
    changes = [(new, old) for old, new in goes_on.items()]
    connection.executemany(
        "UPDATE former_ids SET artwork_id = ? WHERE artwork_id = ?", changes
    )
    connection.executemany(
        "INSERT OR REPLACE INTO former_ids (artwork_id, former_id) VALUES (?, ?)",
        changes,
    )
    connection.execute(
        "DELETE FROM former_ids WHERE former_id IN (SELECT id FROM artworks)"
        " OR (artwork_id NOT IN (SELECT id FROM artworks)"
        " AND artwork_id NOT IN (SELECT id FROM missing_artworks))"
    )


def snapshot_version(connection: sqlite3.Connection) -> int:
    """Return a number that changes with every published scan and every saved edit.

    It is read in the caller's transaction, so it always belongs to the artworks
    that the caller sees.
    """
    version: int = connection.execute("PRAGMA user_version").fetchone()[0]
    return version


def advance_snapshot(connection: sqlite3.Connection) -> None:
    """Change the snapshot number, after the artworks in this transaction."""
    connection.execute(f"PRAGMA user_version = {snapshot_version(connection) + 1}")


def committed_at(connection: sqlite3.Connection) -> float | None:
    """Return when the latest scan was published, or None before the first one."""
    row = connection.execute("SELECT committed_at FROM catalog_commit").fetchone()
    return None if row is None else float(row[0])


def last_commit(connection: sqlite3.Connection) -> CatalogCommit | None:
    """Return the latest commit, or None before the first one."""
    row = connection.execute(
        "SELECT committed_at, count FROM catalog_commit"
    ).fetchone()
    if row is None:
        return None
    return CatalogCommit(*row, count_missing(connection), snapshot_version(connection))


def publish_staged_records(connection: sqlite3.Connection) -> None:
    """Replace the live artworks with the staged ones."""
    connection.execute("DELETE FROM artworks")
    connection.execute("INSERT INTO artworks SELECT * FROM temp.staged_artworks")
    connection.execute("DROP TABLE temp.staged_artworks")


def note_commit(connection: sqlite3.Connection) -> None:
    """Keep when this scan was published, and with how many artworks."""
    connection.execute("DELETE FROM catalog_commit")
    connection.execute(
        "INSERT INTO catalog_commit SELECT ?, COUNT(*) FROM artworks", (time.time(),)
    )
    advance_snapshot(connection)
