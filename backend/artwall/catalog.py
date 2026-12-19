from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from artwall.scanner import ArtworkRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS artworks (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    artist TEXT,
    year INTEGER,
    tags TEXT NOT NULL DEFAULT '[]',
    collections TEXT NOT NULL DEFAULT '[]',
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


def _string_list(value: str) -> tuple[str, ...]:
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid string list in catalog") from error
    if not isinstance(parsed, list) or not all(
        isinstance(item, str) for item in parsed
    ):
        raise ValueError("Invalid string list in catalog")
    return tuple(parsed)


class Catalog:
    """A small SQLite catalog with atomic snapshot replacement."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._folder_options: tuple[str, ...] | None = None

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
        """Create or migrate the catalog schema."""
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(artworks)")
            }
            for column in ("tags", "collections"):
                if column not in columns:
                    connection.execute(
                        f"ALTER TABLE artworks ADD COLUMN {column} "
                        "TEXT NOT NULL DEFAULT '[]'"
                    )

    def replace_all(self, records: Sequence[ArtworkRecord]) -> None:
        """Atomically replace all catalog entries with scanned records."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM artworks")
            for record in records:
                connection.execute(
                    "INSERT INTO artworks (id, sha256, relative_path, title, artist, year, tags, collections, width, height, orientation, format, file_size, modified_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.id,
                        record.sha256,
                        record.relative_path,
                        record.title,
                        record.artist,
                        record.year,
                        json.dumps(list(record.tags)),
                        json.dumps(list(record.collections)),
                        record.width,
                        record.height,
                        record.orientation,
                        record.format,
                        record.file_size,
                        record.modified_at,
                    ),
                )
        self._folder_options = self._find_folder_options(
            record.relative_path for record in records
        )

    @staticmethod
    def _find_folder_options(paths: Iterable[str]) -> tuple[str, ...]:
        folders = {
            parent.as_posix()
            for path in paths
            for parent in PurePosixPath(path).parents
            if parent != PurePosixPath(".")
        }
        return tuple(sorted(folders, key=lambda folder: (folder.casefold(), folder)))

    def _folder_options_from_connection(
        self, connection: sqlite3.Connection
    ) -> tuple[str, ...]:
        rows = connection.execute("SELECT relative_path FROM artworks").fetchall()
        return self._find_folder_options(row["relative_path"] for row in rows)

    def folder_options(self) -> list[str]:
        """Return all physical folders, including ancestors of nested artwork."""
        options = self._folder_options
        if options is None:
            self.initialize()
            with self.connect() as connection:
                options = self._folder_options_from_connection(connection)
            self._folder_options = options
        return list(options)

    def list_page(
        self,
        limit: int,
        offset: int,
        query: str = "",
        folders: Sequence[str] = (),
    ) -> tuple[list[ArtworkRecord], int]:
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            return self._list_page(connection, limit, offset, query, folders)

    def snapshot_page(
        self,
        limit: int,
        offset: int,
        query: str = "",
        folders: Sequence[str] = (),
    ) -> tuple[list[ArtworkRecord], int, list[str]]:
        """Return a page and folder options from one catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            records, total = self._list_page(
                connection, limit, offset, query, folders
            )
            folder_options = self._folder_options_from_connection(connection)
            return records, total, list(folder_options)

    def _list_page(
        self,
        connection: sqlite3.Connection,
        limit: int,
        offset: int,
        query: str,
        folders: Sequence[str],
    ) -> tuple[list[ArtworkRecord], int]:
        text_terms = json.dumps(query.split())
        folder_values = json.dumps([folder for folder in folders if folder])
        total = connection.execute(
            """
            WITH text_terms(term) AS (
                SELECT value FROM json_each(?)
            ), folder_values(selected_folder) AS (
                SELECT value FROM json_each(?)
            )
            SELECT COUNT(*)
            FROM artworks
            WHERE NOT EXISTS (
                SELECT 1
                FROM text_terms
                WHERE instr(lower(title), lower(text_terms.term)) = 0
                  AND instr(lower(coalesce(artist, '')), lower(text_terms.term)) = 0
                  AND instr(lower(relative_path), lower(text_terms.term)) = 0
            )
            AND (
                NOT EXISTS (SELECT 1 FROM folder_values)
                OR EXISTS (
                    SELECT 1 FROM folder_values
                    WHERE substr(relative_path, 1, length(selected_folder) + 1)
                          = selected_folder || '/'
                )
            )
            """,
            (text_terms, folder_values),
        ).fetchone()[0]
        rows = connection.execute(
            """
            WITH text_terms(term) AS (
                SELECT value FROM json_each(?)
            ), folder_values(selected_folder) AS (
                SELECT value FROM json_each(?)
            )
            SELECT
                id, sha256, relative_path, title, artist, year, tags, collections,
                width, height, orientation, format, file_size, modified_at
            FROM artworks
            WHERE NOT EXISTS (
                SELECT 1
                FROM text_terms
                WHERE instr(lower(title), lower(text_terms.term)) = 0
                  AND instr(lower(coalesce(artist, '')), lower(text_terms.term)) = 0
                  AND instr(lower(relative_path), lower(text_terms.term)) = 0
            )
            AND (
                NOT EXISTS (SELECT 1 FROM folder_values)
                OR EXISTS (
                    SELECT 1 FROM folder_values
                    WHERE substr(relative_path, 1, length(selected_folder) + 1)
                          = selected_folder || '/'
                )
            )
            ORDER BY relative_path COLLATE NOCASE, relative_path, id
            LIMIT ? OFFSET ?
            """,
            (text_terms, folder_values, limit, offset),
        ).fetchall()
        return [self._from_row(row) for row in rows], int(total)

    def get(self, artwork_id: str) -> ArtworkRecord | None:
        self.initialize()
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT
                    id, sha256, relative_path, title, artist, year, tags, collections,
                    width, height, orientation, format, file_size, modified_at
                FROM artworks
                WHERE id = ?
                """,
                (artwork_id,),
            ).fetchone()
        return self._from_row(row) if row is not None else None

    @staticmethod
    def _from_row(row: sqlite3.Row) -> ArtworkRecord:
        """Build an artwork record from a catalog row."""
        return ArtworkRecord(
            id=row["id"],
            sha256=row["sha256"],
            relative_path=row["relative_path"],
            title=row["title"],
            artist=row["artist"],
            year=row["year"],
            tags=_string_list(row["tags"]),
            collections=_string_list(row["collections"]),
            width=row["width"],
            height=row["height"],
            orientation=row["orientation"],
            format=row["format"],
            file_size=row["file_size"],
            modified_at=row["modified_at"],
        )
