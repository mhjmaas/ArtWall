"""How many artworks and saved searches use each name of the lists."""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable

from artwall.artworks.name_filters import filtered_name
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.codec import string_list
from artwall.catalog.lists.entries import LIST_NAMES, NameCounts
from artwall.catalog.saved_searches import SavedSearch

# How saved searches name a collection of the lists.
COLLECTION_SOURCE = "sidecar:"


def count_names(connection: sqlite3.Connection) -> NameCounts:
    """Count the artworks of every style, tag, and collection by its key."""
    counts: NameCounts = {list_name: Counter() for list_name in LIST_NAMES}
    for style_key, tags, collections in connection.execute(
        "SELECT style_key, tags, collections FROM artworks"
    ):
        counts["style"][style_key] += 1
        counts["tag"].update({name_key(name) for name in string_list(tags)})
        counts["collection"].update(
            {name_key(name) for name in string_list(collections)}
        )
    return counts


def saved_search_names(search: SavedSearch, list_name: ListName) -> list[str]:
    """Return the names of one list that a saved search filters by."""
    if list_name == "style":
        names = map(filtered_name, search["styles"])
        return [name for name in names if name is not None]
    if list_name == "tag":
        return search["tags"]
    values = search["collections"]
    return [
        value.removeprefix(COLLECTION_SOURCE)
        for value in values
        if value.startswith(COLLECTION_SOURCE)
    ]


def count_searches(searches: Iterable[SavedSearch]) -> NameCounts:
    """Count the saved searches that use every name of the lists, by its key."""
    counts: NameCounts = {list_name: Counter() for list_name in LIST_NAMES}
    for search in searches:
        for list_name in LIST_NAMES:
            counts[list_name].update(
                {name_key(name) for name in saved_search_names(search, list_name)}
            )
    return counts
