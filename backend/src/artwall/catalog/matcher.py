"""SQLite-backed matching without loading the previous catalog into memory."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.codec import detail_from_row


class CatalogMatcher:
    """Match scanned records to catalog IDs using indexed SQLite lookups."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._matched_ids: set[str] = set()

    def plan(self, scanned_records: Sequence[ArtworkRecord]) -> list[str | None]:
        """Return previous artwork IDs aligned with scanned records."""
        self._matched_ids = set()
        self.connection.execute("DROP TABLE IF EXISTS temp.matched_artwork_ids")
        self.connection.execute(
            "CREATE TEMP TABLE matched_artwork_ids (id TEXT PRIMARY KEY)"
        )
        matches: list[str | None] = [None] * len(scanned_records)

        for index, record in enumerate(scanned_records):
            row = self.connection.execute(
                "SELECT id FROM artworks WHERE relative_path = ?",
                (record.relative_path,),
            ).fetchone()
            if row is not None and row["id"] not in self._matched_ids:
                previous_id = row["id"]
                matches[index] = previous_id
                self._mark_matched(previous_id)

        scanned_by_hash: dict[str, list[int]] = {}
        for index, record in enumerate(scanned_records):
            if matches[index] is None:
                scanned_by_hash.setdefault(record.sha256, []).append(index)

        for sha256, scanned_group in scanned_by_hash.items():
            if len(scanned_group) != 1:
                continue
            rows = self.connection.execute(
                """
                SELECT id FROM artworks
                WHERE sha256 = ?
                  AND id NOT IN (SELECT id FROM temp.matched_artwork_ids)
                LIMIT 2
                """,
                (sha256,),
            ).fetchall()
            if len(rows) != 1:
                continue
            previous_id = rows[0]["id"]
            index = scanned_group[0]
            matches[index] = previous_id
            self._mark_matched(previous_id)

        return matches

    def get(self, artwork_id: str) -> ArtworkRecord | None:
        """Load one previous record for metadata merging."""
        row = self.connection.execute(
            "SELECT * FROM artworks WHERE id = ?", (artwork_id,)
        ).fetchone()
        return detail_from_row(row) if row is not None else None

    def _mark_matched(self, artwork_id: str) -> None:
        self._matched_ids.add(artwork_id)
        self.connection.execute(
            "INSERT INTO temp.matched_artwork_ids (id) VALUES (?)",
            (artwork_id,),
        )
