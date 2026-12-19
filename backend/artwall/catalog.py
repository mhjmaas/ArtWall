from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from artwall.scanner import ArtworkRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS artworks (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    artist TEXT,
    year INTEGER,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS artworks_path_order
    ON artworks (relative_path COLLATE NOCASE, id);
"""

class Catalog:
    """A small SQLite catalog with atomic snapshot replacement."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def replace_all(self, records: Sequence[ArtworkRecord]) -> None:
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM artworks")
            for record in records:
                connection.execute(
                    "INSERT INTO artworks (id, sha256, relative_path, title, artist, year, width, height, orientation, format, file_size, modified_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.id,
                        record.sha256,
                        record.relative_path,
                        record.title,
                        record.artist,
                        record.year,
                        record.width,
                        record.height,
                        record.orientation,
                        record.format,
                        record.file_size,
                        record.modified_at,
                    ),
                )

    def list_page(self, limit: int, offset: int) -> tuple[list[ArtworkRecord], int]:
        self.initialize()
        with self.connect() as connection:
            total = connection.execute("SELECT COUNT(*) FROM artworks").fetchone()[0]
            rows = connection.execute(
                """
                SELECT
                    id, sha256, relative_path, title, artist, year, width, height,
                    orientation, format, file_size, modified_at
                FROM artworks
                ORDER BY relative_path COLLATE NOCASE, relative_path, id
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
        return [self._from_row(row) for row in rows], int(total)

    def get(self, artwork_id: str) -> ArtworkRecord | None:
        self.initialize()
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT
                    id, sha256, relative_path, title, artist, year, width, height,
                    orientation, format, file_size, modified_at
                FROM artworks
                WHERE id = ?
                """,
                (artwork_id,),
            ).fetchone()
        return self._from_row(row) if row is not None else None

    @staticmethod
    def _from_row(row: sqlite3.Row) -> ArtworkRecord:
        return ArtworkRecord(
            id=row["id"],
            sha256=row["sha256"],
            relative_path=row["relative_path"],
            title=row["title"],
            artist=row["artist"],
            year=row["year"],
            width=row["width"],
            height=row["height"],
            orientation=row["orientation"],
            format=row["format"],
            file_size=row["file_size"],
            modified_at=row["modified_at"],
        )
