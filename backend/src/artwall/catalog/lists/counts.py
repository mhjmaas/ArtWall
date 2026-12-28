"""How many artworks and saved searches have each entry of the lists, by its ID."""

from __future__ import annotations

import sqlite3
from collections import Counter

from artwall.catalog.lists.in_searches import ids_in_searches


def count_works(connection: sqlite3.Connection) -> Counter[int]:
    """Count the artworks of every style, tag, and collection."""
    counts = Counter[int](
        dict(
            connection.execute(
                "SELECT style_id, COUNT(*) FROM artworks WHERE style_id IS NOT NULL"
                " GROUP BY style_id"
            ).fetchall()
        )
    )
    # Of all works, through the index alone, and then without the missing ones, which
    # are few. Looking up for each row whether its work is there takes much longer.
    counts.update(
        dict(
            connection.execute(
                "SELECT entry_id, COUNT(*) FROM artwork_entries WHERE NOT taken_off"
                " GROUP BY entry_id"
            ).fetchall()
        )
    )
    counts.subtract(
        dict(
            connection.execute(
                "SELECT entry_id, COUNT(*) FROM missing_artworks"
                " JOIN artwork_entries ON work = number"
                " WHERE NOT taken_off GROUP BY entry_id"
            ).fetchall()
        )
    )
    return counts


def count_searches(connection: sqlite3.Connection) -> Counter[int]:
    """Count the saved searches that filter by each entry."""
    return Counter(one for ids in ids_in_searches(connection) for one in ids)
