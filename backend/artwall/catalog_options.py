"""Folder and collection options derived from a catalog snapshot."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from pathlib import PurePosixPath

from artwall.catalog_codec import string_list
from artwall.collection_filters import CollectionIdentity, parse_collection_filters
from artwall.saved_searches import SavedSearchStore


def find_folder_options(paths: Iterable[str]) -> tuple[str, ...]:
    """Return direct and ancestor physical folders in deterministic order."""
    folders = {
        parent.as_posix()
        for path in paths
        for parent in PurePosixPath(path).parents
        if parent != PurePosixPath(".")
    }
    return tuple(sorted(folders, key=lambda folder: (folder.casefold(), folder)))


def folder_options_from_connection(
    connection: sqlite3.Connection,
) -> tuple[str, ...]:
    """Read physical folder choices from one database snapshot."""
    rows = connection.execute("SELECT relative_path FROM artworks").fetchall()
    return find_folder_options(row["relative_path"] for row in rows)


def collection_options_from_connection(
    connection: sqlite3.Connection,
    saved_searches: SavedSearchStore,
) -> list[CollectionIdentity]:
    """Read sidecar and saved-search collection choices from one snapshot."""
    rows = connection.execute("SELECT collections FROM artworks").fetchall()
    names = {name for row in rows for name in string_list(row["collections"])}
    options: list[CollectionIdentity] = [
        {"source": "sidecar", "name": name} for name in names
    ]
    options.extend(
        {"source": "saved-search", "name": search["name"]}
        for search in saved_searches.list_from(connection)
    )
    return sorted(
        options,
        key=lambda option: (
            option["source"],
            option["name"].casefold(),
            option["name"],
        ),
    )


def collection_filter_values(
    collections: Sequence[str],
) -> list[CollectionIdentity]:
    """Validate and normalize public collection filter values."""
    return parse_collection_filters(
        collections, frozenset({"sidecar", "saved-search"})
    )
