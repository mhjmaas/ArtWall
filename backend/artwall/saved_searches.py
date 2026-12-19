"""SQLite persistence for named saved-search collection predicates."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict

from artwall.collection_filters import CollectionIdentity, parse_collection_filters
from artwall.database import connect_database

SAVED_SEARCH_SCHEMA = """
CREATE TABLE IF NOT EXISTS saved_searches (
    name TEXT PRIMARY KEY,
    text_query TEXT NOT NULL DEFAULT '',
    folders TEXT NOT NULL DEFAULT '[]',
    collections TEXT NOT NULL DEFAULT '[]'
);
"""


class SavedSearch(TypedDict):
    """A named predicate that contributes a live saved-search collection."""

    name: str
    query: str
    folders: list[str]
    collections: list[str]


class SavedSearchFilterValues(TypedDict):
    """SQL-ready values for one selected saved-search predicate."""

    name: str
    text_terms: list[str]
    folder_values: list[str]
    collection_values: list[CollectionIdentity]


class DuplicateSavedSearchError(ValueError):
    """Raised when creating a saved search with an existing name."""


class SavedSearchNotFoundError(LookupError):
    """Raised when updating or deleting an unknown saved search."""


def _string_list(value: str) -> list[str]:
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid string list in saved search") from error
    if not isinstance(parsed, list) or not all(
        isinstance(item, str) for item in parsed
    ):
        raise ValueError("Invalid string list in saved search")
    return parsed


def _record_from_row(row: sqlite3.Row) -> SavedSearch:
    return SavedSearch(
        name=row["name"],
        query=row["text_query"],
        folders=_string_list(row["folders"]),
        collections=_string_list(row["collections"]),
    )


class SavedSearchStore:
    """Persist saved searches in the same SQLite database as the catalog."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    def initialize(self) -> None:
        """Create the saved-search table without changing artwork metadata."""
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.executescript(SAVED_SEARCH_SCHEMA)

    def list_from(self, connection: sqlite3.Connection) -> list[SavedSearch]:
        """List saved searches within an existing catalog transaction."""
        rows = connection.execute(
            "SELECT name, text_query, folders, collections FROM saved_searches"
        ).fetchall()
        records = [_record_from_row(row) for row in rows]
        return sorted(
            records, key=lambda record: (record["name"].casefold(), record["name"])
        )

    def list(self) -> list[SavedSearch]:
        """List all saved searches through a new database transaction."""
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            return self.list_from(connection)

    def create(self, search: SavedSearch) -> SavedSearch:
        """Create a uniquely named saved search."""
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            try:
                connection.execute(
                    """
                    INSERT INTO saved_searches (
                        name, text_query, folders, collections
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        search["name"],
                        search["query"],
                        json.dumps(search["folders"]),
                        json.dumps(search["collections"]),
                    ),
                )
            except sqlite3.IntegrityError as error:
                raise DuplicateSavedSearchError(search["name"]) from error
        return search

    def update(self, name: str, search: SavedSearch) -> SavedSearch:
        """Replace an existing saved search's predicate."""
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE saved_searches
                SET text_query = ?, folders = ?, collections = ?
                WHERE name = ?
                """,
                (
                    search["query"],
                    json.dumps(search["folders"]),
                    json.dumps(search["collections"]),
                    name,
                ),
            )
            if cursor.rowcount == 0:
                raise SavedSearchNotFoundError(name)
        return search

    def delete(self, name: str) -> None:
        """Delete a saved search by name."""
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            cursor = connection.execute(
                "DELETE FROM saved_searches WHERE name = ?", (name,)
            )
            if cursor.rowcount == 0:
                raise SavedSearchNotFoundError(name)

    def filter_values(
        self, connection: sqlite3.Connection, names: Sequence[str]
    ) -> list[SavedSearchFilterValues]:
        """Build SQL-ready predicates for the selected saved searches."""
        selected_names = set(names)
        return [
            SavedSearchFilterValues(
                name=search["name"],
                text_terms=search["query"].split(),
                folder_values=[folder for folder in search["folders"] if folder],
                collection_values=parse_collection_filters(
                    search["collections"], frozenset({"sidecar"})
                ),
            )
            for search in self.list_from(connection)
            if search["name"] in selected_names
        ]
