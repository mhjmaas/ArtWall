"""Merge scanned records and publish catalog snapshots with SQLite staging."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.codec import row_from_record
from artwall.catalog.order import assign_catalog_order


@dataclass(frozen=True)
class CatalogCommit:
    """When the latest scan was published, and the number of artworks in it."""

    committed_at: float
    count: int
    # Goes up with every edit since then, too.
    snapshot: int


class NoArtFoundError(RuntimeError):
    """Raised instead of replacing a catalog with artwork by an empty one."""

    def __init__(self) -> None:
        super().__init__(
            "No art was found in your art folder, so the last catalog is kept."
        )


def merge_record(
    record: ArtworkRecord,
    previous: ArtworkRecord | None,
    follow_lists: Callable[[ArtworkRecord], ArtworkRecord],
) -> ArtworkRecord:
    """Keep everything that is stored about an artwork but the facts about its file.

    A new one gets the names of the lists, as a user changed them.
    """
    if previous is None:
        return follow_lists(record)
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


def _stage_record(connection: sqlite3.Connection, record: ArtworkRecord) -> None:
    values = {
        **row_from_record(record),
        # Worked out for all artworks together, once they are in the catalog.
        "catalog_order": 0,
    }
    connection.execute(
        f"INSERT INTO temp.staged_artworks ({', '.join(values)})"
        f" VALUES ({', '.join(f':{column}' for column in values)})",
        values,
    )


def stage_records(
    connection: sqlite3.Connection,
    records: Sequence[ArtworkRecord],
    previous_ids: Sequence[str | None],
    load_record: Callable[[str], ArtworkRecord | None],
    follow_lists: Callable[[ArtworkRecord], ArtworkRecord],
) -> None:
    """Stage merged records while previous catalog rows remain readable."""
    connection.execute("DROP TABLE IF EXISTS temp.staged_artworks")
    connection.execute(
        "CREATE TEMP TABLE staged_artworks AS SELECT * FROM artworks WHERE 0"
    )
    for record, previous_id in zip(records, previous_ids, strict=True):
        previous = load_record(previous_id) if previous_id is not None else None
        _stage_record(connection, merge_record(record, previous, follow_lists))


def moved_paths(
    connection: sqlite3.Connection,
    records: Sequence[ArtworkRecord],
    previous_ids: Sequence[str | None],
) -> list[tuple[str, str]]:
    """Return the old and new path of every artwork that moved, before publishing."""
    moves = []
    for record, previous_id in zip(records, previous_ids, strict=True):
        if previous_id is None or previous_id == record.id:
            continue
        row = connection.execute(
            "SELECT relative_path FROM artworks WHERE id = ?", (previous_id,)
        ).fetchone()
        if row["relative_path"] != record.relative_path:
            moves.append((row["relative_path"], record.relative_path))
    return moves


def remember_former_ids(
    connection: sqlite3.Connection,
    records: Sequence[ArtworkRecord],
    previous_ids: Sequence[str | None],
) -> None:
    """Keep every former Artwork ID of the published artworks findable."""
    changes = [
        (record.id, previous_id)
        for record, previous_id in zip(records, previous_ids, strict=True)
        if previous_id is not None and previous_id != record.id
    ]
    connection.executemany(
        "UPDATE former_ids SET artwork_id = ? WHERE artwork_id = ?", changes
    )
    connection.executemany(
        "INSERT OR REPLACE INTO former_ids (artwork_id, former_id) VALUES (?, ?)",
        changes,
    )
    connection.execute(
        "DELETE FROM former_ids WHERE former_id IN (SELECT id FROM artworks)"
        " OR artwork_id NOT IN (SELECT id FROM artworks)"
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


def last_commit(connection: sqlite3.Connection) -> CatalogCommit | None:
    """Return the latest commit, or None before the first one."""
    row = connection.execute(
        "SELECT committed_at, count FROM catalog_commit"
    ).fetchone()
    return None if row is None else CatalogCommit(*row, snapshot_version(connection))


def publish_staged_records(connection: sqlite3.Connection) -> None:
    """Replace the live catalog from the staged snapshot in one transaction."""
    connection.execute("DELETE FROM artworks")
    connection.execute("INSERT INTO artworks SELECT * FROM temp.staged_artworks")
    assign_catalog_order(connection)
    connection.execute("DROP TABLE temp.staged_artworks")
    connection.execute("DELETE FROM catalog_commit")
    connection.execute(
        "INSERT INTO catalog_commit SELECT ?, COUNT(*) FROM artworks", (time.time(),)
    )
    advance_snapshot(connection)
