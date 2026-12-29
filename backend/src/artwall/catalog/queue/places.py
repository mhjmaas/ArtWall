"""Where works go in the Curator's queue, whether they wait to be curated or
translated."""

from __future__ import annotations

import sqlite3
from typing import Literal

Place = Literal["first", "chosen", "rest"]

# First the works for which a user asked on their page, then those that a user chose,
# then the rest in the order of the wall.
FIRST, CHOSEN, REST = 0, 1, 2
PLACES: dict[Place, int] = {"first": FIRST, "chosen": CHOSEN, "rest": REST}


def next_added(connection: sqlite3.Connection, place: int) -> int:
    """Return when works that are added to a place now were added, counted over all that
    waits there. The rest goes in the order of the wall alone."""
    if place == REST:
        return 0
    added: int = connection.execute(
        "SELECT 1 + max("
        " (SELECT coalesce(max(added), 0) FROM curator_queue WHERE place = :rank),"
        " (SELECT coalesce(max(added), 0) FROM translation_queue WHERE place = :rank))",
        {"rank": place},
    ).fetchone()[0]
    return added
