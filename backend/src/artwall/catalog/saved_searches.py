"""SQLite persistence for named saved-search collection predicates."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict, TypeVar, get_args

from artwall.artworks.name_filters import present_values
from artwall.artworks.periods import present_periods
from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.catalog.schema import initialize_database
from artwall.core.database import connect_database


class SavedSearch(TypedDict):
    """A named predicate that contributes a live saved-search collection."""

    name: str
    query: str
    folders: list[str]
    collections: list[str]
    artists: list[str]
    years: list[str]
    tags: list[str]
    styles: list[str]
    kinds: list[ArtworkKind]
    statuses: list[StatusFilter]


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


T = TypeVar("T", bound=str)


def _values_of(value: str, allowed: tuple[T, ...]) -> list[T]:
    """Decode a list of values that are each one of those allowed."""
    known = {str(one): one for one in allowed}
    try:
        return [known[one] for one in _string_list(value)]
    except KeyError as error:
        raise ValueError("Invalid value in saved search") from error


def _record_from_row(row: sqlite3.Row) -> SavedSearch:
    return SavedSearch(
        name=row["name"],
        query=row["text_query"],
        folders=_string_list(row["folders"]),
        collections=_string_list(row["collections"]),
        artists=_string_list(row["artists"]),
        years=_string_list(row["years"]),
        tags=_string_list(row["tags"]),
        styles=_string_list(row["styles"]),
        kinds=_values_of(row["kinds"], get_args(ArtworkKind)),
        statuses=_values_of(row["statuses"], get_args(StatusFilter)),
    )


def _in_present_words(search: SavedSearch) -> SavedSearch:
    """Return a search with codes for what an old address has words for."""
    return {
        **search,
        "artists": present_values("artist", search["artists"]),
        "styles": present_values("style", search["styles"]),
        "years": present_periods(search["years"]),
    }


def _row_values(search: SavedSearch) -> dict[str, str]:
    """Return what is bound to the columns of one row."""
    return {
        "name": search["name"],
        "text_query": search["query"],
        "folders": json.dumps(search["folders"]),
        "collections": json.dumps(search["collections"]),
        "artists": json.dumps(search["artists"]),
        "years": json.dumps(search["years"]),
        "tags": json.dumps(search["tags"]),
        "styles": json.dumps(search["styles"]),
        "kinds": json.dumps(search["kinds"]),
        "statuses": json.dumps(search["statuses"]),
    }


class SavedSearchStore:
    """Persist saved searches in the same SQLite database as the catalog."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    def initialize(self) -> None:
        """Create the catalog when it is missing, or refuse one of another version."""
        initialize_database(self.data_dir, self.db_path)

    def list_from(self, connection: sqlite3.Connection) -> list[SavedSearch]:
        """List saved searches within an existing catalog transaction."""
        rows = connection.execute("SELECT * FROM saved_searches").fetchall()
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
        search = _in_present_words(search)
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            try:
                connection.execute(
                    """
                    INSERT INTO saved_searches (
                        name, text_query, folders, collections, artists, years, tags,
                        styles, kinds, statuses
                    ) VALUES (
                        :name, :text_query, :folders, :collections, :artists, :years,
                        :tags, :styles, :kinds, :statuses
                    )
                    """,
                    _row_values(search),
                )
            except sqlite3.IntegrityError as error:
                raise DuplicateSavedSearchError(search["name"]) from error
        return search

    def update(self, name: str, search: SavedSearch) -> SavedSearch:
        """Replace an existing saved search's predicate."""
        search = _in_present_words(search)
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE saved_searches
                SET text_query = :text_query, folders = :folders,
                    collections = :collections, artists = :artists, years = :years,
                    tags = :tags, styles = :styles, kinds = :kinds,
                    statuses = :statuses
                WHERE name = :name
                """,
                {**_row_values(search), "name": name},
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

    def named(
        self, connection: sqlite3.Connection, names: Sequence[str]
    ) -> list[SavedSearch]:
        """Return the saved searches with these names, leaving out unknown ones."""
        return [
            search for search in self.list_from(connection) if search["name"] in names
        ]
