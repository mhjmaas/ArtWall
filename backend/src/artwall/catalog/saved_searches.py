"""SQLite persistence for named saved-search collection predicates."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, TypeVar, get_args

from artwall.artworks.name_filters import (
    NONE,
    STORED,
    NameField,
    filtered_name,
    present_values,
)
from artwall.artworks.name_order import name_order
from artwall.artworks.periods import present_periods
from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.catalog.filters.spellings import (
    Spellings,
    alike_words,
    is_known,
    read_words,
)
from artwall.catalog.lists.artists.entries import forget_unused_artists
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.ids import Entry
from artwall.catalog.lists.in_filters import find_in_filter, values_of_entries
from artwall.catalog.lists.in_searches import (
    EntriesToFilter,
    all_in_searches,
    encode_ids,
    entries_of_search,
)
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot_cache import SnapshotCache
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


@dataclass(frozen=True)
class StoredSearch:
    """A saved search as an address has its filters, with the very entries that it filters
    by."""

    search: SavedSearch
    entries: EntriesToFilter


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


def _stored_search(row: sqlite3.Row, values: Mapping[int, str]) -> StoredSearch:
    entries = entries_of_search(row)

    def filters_by(ids: Iterable[int | None] | None) -> list[str]:
        return [NONE if one is None else values[one] for one in ids or ()]

    search = SavedSearch(
        name=row["name"],
        query=row["text_query"],
        folders=_string_list(row["folders"]),
        collections=filters_by(entries.collections),
        artists=filters_by(entries.artists),
        years=_string_list(row["years"]),
        tags=filters_by(entries.tags),
        styles=filters_by(entries.styles),
        kinds=_values_of(row["kinds"], get_args(ArtworkKind)),
        statuses=_values_of(row["statuses"], get_args(StatusFilter)),
    )
    return StoredSearch(search, entries)


def _entries_of(connection: sqlite3.Connection, search: SavedSearch) -> dict[str, str]:
    """Return what is stored for the artists, styles, tags, and collections of a search:
    the IDs of their entries, each once. A name that nothing has gets one too."""

    def find(list_name: EntryType, given: str) -> Entry | None:
        return find_in_filter(connection, list_name, [given]).get(name_key(given))

    ids = EntryIds(connection, find=find)

    def entries(list_name: EntryType, names: Iterable[str]) -> list[int]:
        return [
            one.id
            for name in names
            if name_key(name)
            for one in ids.having(list_name, name)
        ]

    def with_none(field: NameField, values: Iterable[str]) -> list[int | None]:
        found: list[int | None] = []
        for name in map(filtered_name, values):
            found += [None] if name is None else entries(field, [name])
        return found

    collections = (value.removeprefix(STORED) for value in search["collections"])
    return {
        "artists": encode_ids(with_none("artist", search["artists"])),
        "styles": encode_ids(with_none("style", search["styles"])),
        "tags": encode_ids(entries("tag", search["tags"])),
        "collections": encode_ids(entries("collection", collections)),
    }


def _in_present_words(search: SavedSearch) -> SavedSearch:
    """Return a search with codes for what an old address has words for."""
    return {
        **search,
        "artists": present_values("artist", search["artists"]),
        "styles": present_values("style", search["styles"]),
        "years": present_periods(search["years"]),
    }


def _row_values(connection: sqlite3.Connection, search: SavedSearch) -> dict[str, str]:
    """Return what is bound to the columns of one row."""
    return {
        "name": search["name"],
        "text_query": search["query"],
        "folders": json.dumps(search["folders"]),
        "years": json.dumps(search["years"]),
        "kinds": json.dumps(search["kinds"]),
        "statuses": json.dumps(search["statuses"]),
        **_entries_of(connection, search),
    }


class SavedSearchStore:
    """Persist saved searches in the same SQLite database as the catalog."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        # Here, because whatever filters the art has this store at hand.
        self._words = SnapshotCache(read_words)

    def spellings_of(
        self, connection: sqlite3.Connection, terms: Iterable[str]
    ) -> dict[str, Spellings]:
        """Return what each word of a search is looked for as. One that something has is
        only itself, so that Monet never finds Manet."""
        return {
            term: (term,)
            if is_known(connection, term)
            else alike_words(term, self._words.read(connection)) or (term,)
            for term in terms
        }

    def initialize(self) -> None:
        """Create the catalog when it is missing, or refuse one of another version."""
        initialize_database(self.data_dir, self.db_path)

    def stored(self, connection: sqlite3.Connection) -> list[StoredSearch]:
        """Return the saved searches within an existing catalog transaction."""
        rows = connection.execute("SELECT * FROM saved_searches").fetchall()
        values = values_of_entries(connection, all_in_searches(connection))
        return sorted(
            (_stored_search(row, values) for row in rows),
            key=lambda one: name_order(one.search["name"]),
        )

    def list(self) -> list[SavedSearch]:
        """List all saved searches through a new database transaction."""
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            return [one.search for one in self.stored(connection)]

    def create(self, search: SavedSearch) -> SavedSearch:
        """Create a uniquely named saved search."""
        search = _in_present_words(search)
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            # The entries of its names have to be there until it is saved.
            connection.execute("BEGIN IMMEDIATE")
            values = _row_values(connection, search)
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
                    values,
                )
            except sqlite3.IntegrityError as error:
                raise DuplicateSavedSearchError(search["name"]) from error
            return self.named(connection, [search["name"]])[0].search

    def update(self, name: str, search: SavedSearch) -> SavedSearch:
        """Replace an existing saved search's predicate."""
        search = _in_present_words(search)
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE saved_searches
                SET text_query = :text_query, folders = :folders,
                    collections = :collections, artists = :artists, years = :years,
                    tags = :tags, styles = :styles, kinds = :kinds,
                    statuses = :statuses
                WHERE name = :name
                """,
                {**_row_values(connection, {**search, "name": name}), "name": name},
            )
            if cursor.rowcount == 0:
                raise SavedSearchNotFoundError(name)
            forget_unused_artists(connection)
            return self.named(connection, [name])[0].search

    def delete(self, name: str) -> None:
        """Delete a saved search by name."""
        self.initialize()
        with connect_database(self.data_dir, self.db_path) as connection:
            cursor = connection.execute(
                "DELETE FROM saved_searches WHERE name = ?", (name,)
            )
            if cursor.rowcount == 0:
                raise SavedSearchNotFoundError(name)
            forget_unused_artists(connection)

    def named(
        self, connection: sqlite3.Connection, names: Sequence[str]
    ) -> list[StoredSearch]:
        """Return the saved searches with these names, leaving out unknown ones."""
        return [one for one in self.stored(connection) if one.search["name"] in names]
