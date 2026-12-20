"""Merge scanned records and publish catalog snapshots with SQLite staging."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import replace

from artwall.artwork_matching import match_previous_records
from artwall.catalog_order import assign_catalog_order
from artwall.scanner import ArtworkRecord


def merge_record(
    record: ArtworkRecord, previous: ArtworkRecord | None
) -> ArtworkRecord:
    """Carry curated fields forward while retaining fresh file fields."""
    if previous is None:
        return record
    return replace(
        record,
        title=previous.title,
        artist=previous.artist,
        year=previous.year,
        tags=previous.tags,
        collections=previous.collections,
        favorite=previous.favorite,
    )


def merge_records(
    previous_records: Sequence[ArtworkRecord],
    scanned_records: Sequence[ArtworkRecord],
) -> list[ArtworkRecord]:
    """Merge records using deterministic path and content matching."""
    matches = match_previous_records(previous_records, scanned_records)
    return [
        merge_record(record, previous)
        for record, previous in zip(scanned_records, matches, strict=True)
    ]


def _stage_record(connection: sqlite3.Connection, record: ArtworkRecord) -> None:
    connection.execute(
        """
        INSERT INTO temp.staged_artworks (
            id, sha256, relative_path, title, artist, year, tags, collections, favorite,
            width, height, orientation, format, file_size, modified_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record.id,
            record.sha256,
            record.relative_path,
            record.title,
            record.artist,
            record.year,
            json.dumps(list(record.tags)),
            json.dumps(list(record.collections)),
            record.favorite,
            record.width,
            record.height,
            record.orientation,
            record.format,
            record.file_size,
            record.modified_at,
        ),
    )


def stage_records(
    connection: sqlite3.Connection,
    records: Sequence[ArtworkRecord],
    previous_ids: Sequence[str | None],
    load_record: Callable[[str], ArtworkRecord | None],
) -> None:
    """Stage merged records while previous catalog rows remain readable."""
    connection.execute("DROP TABLE IF EXISTS temp.staged_artworks")
    connection.execute(
        "CREATE TEMP TABLE staged_artworks AS SELECT * FROM artworks WHERE 0"
    )
    for record, previous_id in zip(records, previous_ids, strict=True):
        previous = load_record(previous_id) if previous_id is not None else None
        _stage_record(connection, merge_record(record, previous))


def publish_staged_records(connection: sqlite3.Connection) -> None:
    """Replace the live catalog from the staged snapshot in one transaction."""
    connection.execute("DELETE FROM artworks")
    connection.execute(
        """
        INSERT INTO artworks (
            id, sha256, relative_path, title, artist, year, tags, collections, favorite,
            width, height, orientation, format, file_size, modified_at
        )
        SELECT
            id, sha256, relative_path, title, artist, year, tags, collections, favorite,
            width, height, orientation, format, file_size, modified_at
        FROM temp.staged_artworks
        """
    )
    assign_catalog_order(connection)
    connection.execute("DROP TABLE temp.staged_artworks")
