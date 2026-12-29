"""Which names go with an order for translations, in SQL that runs in the caller's
transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection

from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.translating.lacking import Among
from artwall.catalog.translating.names.lacking import texts_lacking
from artwall.catalog.translating.names.named import LackingName, ListedKey
from artwall.catalog.translating.names.proposed import has_proposed, proposed_lacking


def names_of_all(
    connection: sqlite3.Connection, language: str, hidden: SnapshotCache[HiddenNames]
) -> list[LackingName]:
    """Return all that is lacking in a language of the artists and the lists, and of the
    suggestions and the proposal that wait, as far as the Curator may hear of it."""
    entries = [one for (one,) in connection.execute("SELECT id FROM list_entries")]
    found = texts_lacking(connection, language, entries)
    if has_proposed(connection):
        found += proposed_lacking(connection, language, hidden.read(connection))
    return found


def names_of_works(
    connection: sqlite3.Connection, language: str, works: Collection[int]
) -> list[LackingName]:
    """Return what is lacking of the artists, styles, tags, and collections of some
    works, by their numbers."""
    return texts_lacking(connection, language, entries_on_works(connection, works))


def entries_on_works(
    connection: sqlite3.Connection, works: Collection[int]
) -> list[int]:
    """Return the IDs of the artists, styles, tags, and collections of some works."""
    return [
        entry_id
        for (entry_id,) in connection.execute(
            "WITH chosen AS (SELECT value AS work FROM json_each(?))"
            " SELECT artist_id FROM artworks WHERE number IN chosen"
            " AND artist_id IS NOT NULL"
            " UNION SELECT style_id FROM artworks WHERE number IN chosen"
            " AND style_id IS NOT NULL"
            " UNION SELECT entry_id FROM artwork_entries WHERE work IN chosen"
            " AND NOT taken_off",
            (json.dumps(list(works)),),
        )
    ]


def among_with_names(
    connection: sqlite3.Connection, language: str, works: Collection[int]
) -> tuple[Among, list[LackingName]]:
    """Return some works with the entries on them that lack a name, by which they lack
    something too, and all that is lacking of the names on them."""
    names = names_of_works(connection, language, works)
    lacking = [
        one.key.entry_id
        for one in names
        if one.lacks_name and one.kind != "artist" and isinstance(one.key, ListedKey)
    ]
    return Among(works, lacking), names
