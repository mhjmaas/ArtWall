from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import TypedDict

from artwall.catalog_queries import count_page, select_page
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


class CollectionIdentity(TypedDict):
    """A source-qualified collection available as a filter option."""

    source: str
    name: str


class InvalidCollectionFilter(ValueError):
    """Raised when a collection filter is not explicitly source-qualified."""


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
        collections: Sequence[str] = (),
    ) -> tuple[list[ArtworkRecord], int]:
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            return self._list_page(
                connection, limit, offset, query, folders, collections
            )

    @staticmethod
    def _collection_options_from_connection(
        connection: sqlite3.Connection,
    ) -> list[CollectionIdentity]:
        rows = connection.execute("SELECT collections FROM artworks").fetchall()
        names = {
            name
            for row in rows
            for name in _string_list(row["collections"])
        }
        return [
            {"source": "sidecar", "name": name}
            for name in sorted(names, key=lambda name: (name.casefold(), name))
        ]

    @staticmethod
    def _collection_filter_values(
        collections: Sequence[str],
    ) -> list[CollectionIdentity]:
        values: set[tuple[str, str]] = set()
        for value in collections:
            if not value:
                continue
            source, separator, name = value.partition(":")
            if not separator or not source or not name:
                raise InvalidCollectionFilter(
                    "Collection filters must use source:name with nonempty source and name"
                )
            if source != "sidecar":
                raise InvalidCollectionFilter(
                    f"Unsupported collection source: {source}"
                )
            values.add((source, name))
        return [
            {"source": source, "name": name}
            for source, name in sorted(values)
        ]

    def snapshot_page(
        self,
        limit: int,
        offset: int,
        query: str = "",
        folders: Sequence[str] = (),
        collections: Sequence[str] = (),
    ) -> tuple[
        list[ArtworkRecord], int, list[str], list[CollectionIdentity]
    ]:
        """Return a page and filter options from one catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            records, total = self._list_page(
                connection, limit, offset, query, folders, collections
            )
            folder_options = self._folder_options_from_connection(connection)
            collection_options = self._collection_options_from_connection(connection)
            return records, total, list(folder_options), collection_options

    def _list_page(
        self,
        connection: sqlite3.Connection,
        limit: int,
        offset: int,
        query: str,
        folders: Sequence[str],
        collections: Sequence[str],
    ) -> tuple[list[ArtworkRecord], int]:
        text_terms = json.dumps(query.split())
        folder_values = json.dumps([folder for folder in folders if folder])
        collection_values = json.dumps(self._collection_filter_values(collections))
        total = count_page(
            connection, text_terms, folder_values, collection_values
        )
        rows = select_page(
            connection,
            text_terms,
            folder_values,
            collection_values,
            limit,
            offset,
        )
        return [self._from_row(row) for row in rows], total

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
