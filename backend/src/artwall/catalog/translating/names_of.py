"""Which names go with an order for translations, in SQL that runs in the caller's
transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection

from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.translating.names import (
    LackingName,
    entries_known,
    texts_lacking,
)
from artwall.catalog.translating.proposed import has_proposed, proposed_lacking


def names_of_all(
    connection: sqlite3.Connection, language: str, hidden: SnapshotCache[HiddenNames]
) -> list[LackingName]:
    """Return all that is lacking in a language of the artists and the lists, and of the
    suggestions and the proposal that wait, as far as the Curator may hear of it."""
    entries = [one for (one,) in connection.execute("SELECT id FROM list_entries")]
    found = _known(connection, texts_lacking(connection, language, entries))
    if has_proposed(connection):
        found += proposed_lacking(connection, language, hidden.read(connection))
    return found


def names_of_works(
    connection: sqlite3.Connection, language: str, works: Collection[int]
) -> list[LackingName]:
    """Return what is lacking of the artists, styles, tags, and collections of some
    works, by their numbers."""
    entries = [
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
    return _known(connection, texts_lacking(connection, language, entries))


def _known(
    connection: sqlite3.Connection, lacking: list[LackingName]
) -> list[LackingName]:
    known = entries_known(
        connection, [one.key for one in lacking if isinstance(one.key, int)]
    )
    return [one for one in lacking if one.key in known]
