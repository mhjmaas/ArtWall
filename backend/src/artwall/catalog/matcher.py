"""SQLite-backed matching without loading the previous catalog into memory.

A scanned file is matched with an artwork of the catalog, or with one that is missing
and returns. Missing artwork only returns for the same content, because other artwork
may have taken its path.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.codec import ArtworkTable, detail_from_row


class CatalogMatcher:
    """Match scanned records to catalog IDs using indexed SQLite lookups."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._matched_ids: set[str] = set()
        # Of the matched ones, those that were missing.
        self.returned: set[str] = set()
        # Missing ones whose path an equal artwork moved to, by the ID that it left.
        self.displaced: dict[str, str] = {}

    def plan(self, scanned_records: Sequence[ArtworkRecord]) -> list[str | None]:
        """Return previous artwork IDs aligned with scanned records."""
        self._matched_ids = set()
        self.returned = set()
        self.displaced = {}
        self.connection.execute("DROP TABLE IF EXISTS temp.matched_artwork_ids")
        self.connection.execute(
            "CREATE TEMP TABLE matched_artwork_ids (id TEXT PRIMARY KEY)"
        )
        matches: list[str | None] = [None] * len(scanned_records)
        # Files that are what is missing from their path.
        back: set[int] = set()

        for index, record in enumerate(scanned_records):
            row = self.connection.execute(
                "SELECT id FROM artworks WHERE relative_path = ?",
                (record.relative_path,),
            ).fetchone()
            if (row is None or row["id"] != record.id) and self._is_missing(record.id):
                # What was there meanwhile was other artwork, and not this one with a
                # change.
                back.add(index)
            elif row is not None and row["id"] not in self._matched_ids:
                previous_id = row["id"]
                matches[index] = previous_id
                self._mark_matched(previous_id)

        scanned_by_hash: dict[str, list[int]] = {}
        for index, record in enumerate(scanned_records):
            if matches[index] is None:
                scanned_by_hash.setdefault(record.sha256, []).append(index)

        for sha256, scanned_group in scanned_by_hash.items():
            left = self._unmatched("artworks", sha256)
            if len(scanned_group) > 1 or len(left) != 1:
                for index in back.intersection(scanned_group):
                    matches[index] = scanned_records[index].id
                    self._mark_matched(scanned_records[index].id, returned=True)
                scanned_group = [one for one in scanned_group if matches[one] is None]
            if len(scanned_group) != 1:
                continue
            [index] = scanned_group
            # Only without one that just left its path does a missing one return.
            candidates = left or self._unmatched("missing_artworks", sha256)
            if len(candidates) == 1:
                matches[index] = candidates[0]
                self._mark_matched(candidates[0], returned=not left)
                if index in back:
                    self.displaced[scanned_records[index].id] = candidates[0]

        return matches

    def _is_missing(self, artwork_id: str) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM missing_artworks WHERE id = ?", (artwork_id,)
        ).fetchone()
        return row is not None

    def _unmatched(self, table: ArtworkTable, sha256: str) -> list[str]:
        """Return the unmatched artworks with some content, or two of them."""
        rows = self.connection.execute(
            f"""
            SELECT id FROM {table}
            WHERE sha256 = ?
              AND id NOT IN (SELECT id FROM temp.matched_artwork_ids)
            LIMIT 2
            """,
            (sha256,),
        )
        return [row["id"] for row in rows]

    def get(self, artwork_id: str) -> ArtworkRecord | None:
        """Load one previous record for metadata merging."""
        table: ArtworkTable = (
            "missing_artworks" if artwork_id in self.returned else "artworks"
        )
        row = self.connection.execute(
            f"SELECT * FROM {table} WHERE id = ?", (artwork_id,)
        ).fetchone()
        return detail_from_row(row) if row is not None else None

    def _mark_matched(self, artwork_id: str, *, returned: bool = False) -> None:
        self._matched_ids.add(artwork_id)
        if returned:
            self.returned.add(artwork_id)
        self.connection.execute(
            "INSERT INTO temp.matched_artwork_ids (id) VALUES (?)",
            (artwork_id,),
        )
