"""The folders that a user chose, and where in them the artworks hang."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence

from artwall.catalog.filters.active import ActiveFilters, saved_filters
from artwall.catalog.filters.collections import parse_collection_filters
from artwall.catalog.filters.conditions import file_is_inside
from artwall.catalog.saved_searches import SavedSearchStore

_COLLECTIONS = frozenset({"sidecar", "saved-search"})


def chosen_folders(
    connection: sqlite3.Connection,
    filters: ActiveFilters,
    saved_searches: SavedSearchStore,
) -> list[str]:
    """Return the folders of the filters, or else those of the one saved search that is
    open. Without any, artworks hang in their normal places."""
    folders = [folder for folder in filters.folders if folder]
    return folders or folders_of_search(connection, filters, saved_searches)


def folders_of_search(
    connection: sqlite3.Connection,
    filters: ActiveFilters,
    saved_searches: SavedSearchStore,
) -> list[str]:
    """Return the folders of a saved search that is open without other collections."""
    chosen = parse_collection_filters(filters.collections, _COLLECTIONS)
    if len(chosen) != 1 or chosen[0]["source"] != "saved-search":
        return []
    return [
        folder
        for search in saved_searches.named(connection, [chosen[0]["name"]])
        for folder in saved_filters(search).folders
        if folder
    ]


def first_places(
    connection: sqlite3.Connection, folders: Sequence[str]
) -> dict[int, str]:
    """Return the path of the first file that each artwork has inside the folders, by
    its catalog order and in the order of these files on the wall."""
    inside = file_is_inside(folders)
    places: dict[int, str] = {}
    for order, path in connection.execute(
        "SELECT catalog_order, artwork_files.relative_path FROM artwork_files"
        f" JOIN artworks ON id = artwork_id WHERE {inside.sql} ORDER BY file_order",
        inside.values,
    ):
        places.setdefault(order, path)
    return places
