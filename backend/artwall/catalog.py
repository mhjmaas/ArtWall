from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from contextlib import AbstractContextManager
from pathlib import Path

from artwall.catalog_codec import string_list
from artwall.catalog_cursor import resolve_cursor_in_connection
from artwall.catalog_matcher import CatalogMatcher
from artwall.catalog_options import (
    collection_filter_values,
    collection_options_from_connection,
    find_folder_options,
    folder_options_from_connection,
)
from artwall.catalog_order import assign_catalog_order
from artwall.catalog_page import CatalogCursor, CatalogPage
from artwall.catalog_queries import count_page, select_page
from artwall.catalog_snapshot import publish_staged_records, stage_records
from artwall.collection_filters import CollectionIdentity, InvalidCollectionFilter
from artwall.database import connect_database
from artwall.saved_searches import SAVED_SEARCH_SCHEMA, SavedSearchStore
from artwall.scanner import ArtworkRecord

__all__ = ["Catalog", "CollectionIdentity", "InvalidCollectionFilter"]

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
    favorite INTEGER NOT NULL DEFAULT 0,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS artworks_path_order
    ON artworks (relative_path COLLATE NOCASE, id);
CREATE INDEX IF NOT EXISTS artworks_sha256
    ON artworks (sha256);
"""


class Catalog:
    """A small SQLite catalog with atomic snapshot replacement."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self.saved_searches = SavedSearchStore(data_dir)
        self._folder_options: tuple[str, ...] | None = None

    def connect(self) -> AbstractContextManager[sqlite3.Connection]:
        """Open a transactional connection to the catalog database."""
        return connect_database(self.data_dir, self.db_path)

    def initialize(self) -> None:
        """Create or migrate the catalog schema."""
        with self.connect() as connection:
            connection.executescript(SCHEMA + SAVED_SEARCH_SCHEMA)
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(artworks)")
            }
            for column in ("tags", "collections"):
                if column not in columns:
                    connection.execute(
                        f"ALTER TABLE artworks ADD COLUMN {column} "
                        "TEXT NOT NULL DEFAULT '[]'"
                    )
            if "favorite" not in columns:
                connection.execute(
                    "ALTER TABLE artworks ADD COLUMN favorite "
                    "INTEGER NOT NULL DEFAULT 0"
                )
            if "catalog_order" not in columns:
                connection.execute(
                    "ALTER TABLE artworks ADD COLUMN catalog_order "
                    "INTEGER NOT NULL DEFAULT 0"
                )
                assign_catalog_order(connection)
            connection.execute(
                "CREATE INDEX IF NOT EXISTS artworks_favorite "
                "ON artworks (favorite)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS artworks_catalog_order "
                "ON artworks (catalog_order, id)"
            )

    def replace_all(self, records: Sequence[ArtworkRecord]) -> None:
        """Atomically merge and replace the catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            matcher = CatalogMatcher(connection, self.record_from_row)
            previous_ids = matcher.plan(records)
            stage_records(connection, records, previous_ids, matcher.get)
            publish_staged_records(connection)
        self._folder_options = find_folder_options(
            record.relative_path for record in records
        )

    def folder_options(self) -> list[str]:
        """Return all physical folders, including ancestors of nested artwork."""
        options = self._folder_options
        if options is None:
            self.initialize()
            with self.connect() as connection:
                options = folder_options_from_connection(connection)
            self._folder_options = options
        return list(options)

    def list_page(
        self,
        limit: int,
        offset: int,
        query: str = "",
        folders: Sequence[str] = (),
        collections: Sequence[str] = (),
        favorite: bool | None = None,
    ) -> tuple[list[ArtworkRecord], int]:
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            page = self._list_page(
                connection, limit, offset, query, folders, collections, favorite
            )
            return page.records, page.total

    def snapshot_page(
        self,
        limit: int,
        offset: int | None,
        query: str = "",
        folders: Sequence[str] = (),
        collections: Sequence[str] = (),
        favorite: bool | None = None,
        after: CatalogCursor | str | None = None,
    ) -> tuple[CatalogPage, list[str], list[CollectionIdentity]]:
        """Return a page and filter options from one catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            resolved_after = resolve_cursor_in_connection(
                connection, after, self.record_from_row
            )
            page = self._list_page(
                connection,
                limit,
                offset,
                query,
                folders,
                collections,
                favorite,
                resolved_after,
            )
            folder_options = folder_options_from_connection(connection)
            collection_options = collection_options_from_connection(
                connection, self.saved_searches
            )
            return page, list(folder_options), collection_options

    def _list_page(
        self,
        connection: sqlite3.Connection,
        limit: int,
        offset: int | None,
        query: str,
        folders: Sequence[str],
        collections: Sequence[str],
        favorite: bool | None,
        after: CatalogCursor | None = None,
    ) -> CatalogPage:
        text_terms = json.dumps(query.split())
        folder_values = json.dumps([folder for folder in folders if folder])
        selected_collections = collection_filter_values(collections)
        collection_values = json.dumps(selected_collections)
        saved_search_values = json.dumps(
            self.saved_searches.filter_values(
                connection,
                [
                    option["name"]
                    for option in selected_collections
                    if option["source"] == "saved-search"
                ],
            )
        )
        total = count_page(
            connection,
            text_terms,
            folder_values,
            collection_values,
            saved_search_values,
            favorite=favorite,
        )
        rows = select_page(
            connection,
            text_terms,
            folder_values,
            collection_values,
            saved_search_values,
            limit + 1,
            offset if offset is not None else 0,
            favorite=favorite,
            after=after,
        )
        has_more = len(rows) > limit
        records = [self.record_from_row(row) for row in rows[:limit]]
        return CatalogPage(
            records,
            total,
            offset if offset is not None else 0,
            has_more,
            keyset=offset is None or after is not None,
        )

    def get(self, artwork_id: str) -> ArtworkRecord | None:
        self.initialize()
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT
                    id, sha256, relative_path, title, artist, year, tags, collections, favorite,
                    width, height, orientation, format, file_size, modified_at, catalog_order
                FROM artworks
                WHERE id = ?
                """,
                (artwork_id,),
            ).fetchone()
        return self.record_from_row(row) if row is not None else None

    def set_favorite(
        self, artwork_id: str, favorite: bool
    ) -> ArtworkRecord | None:
        """Persist one artwork's favorite attribute and return the updated record."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE artworks SET favorite = ? WHERE id = ?",
                (favorite, artwork_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM artworks WHERE id = ?", (artwork_id,)
            ).fetchone()
        return self.record_from_row(row) if row is not None else None

    @staticmethod
    def record_from_row(row: sqlite3.Row) -> ArtworkRecord:
        """Build an artwork record from a catalog row."""
        return ArtworkRecord(
            id=row["id"],
            sha256=row["sha256"],
            relative_path=row["relative_path"],
            title=row["title"],
            artist=row["artist"],
            year=row["year"],
            tags=string_list(row["tags"]),
            collections=string_list(row["collections"]),
            favorite=bool(row["favorite"]),
            width=row["width"],
            height=row["height"],
            orientation=row["orientation"],
            format=row["format"],
            file_size=row["file_size"],
            modified_at=row["modified_at"],
            catalog_order=row["catalog_order"],
        )
