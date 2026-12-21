"""Choosing the works on the wall for the Curator: how many of them it would
curate, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from artwall.catalog.conditions import Condition


@dataclass(frozen=True)
class Selection:
    """The works that a search and filters choose, and how many of them are art,
    and art that the user checked."""

    works: int
    art: int
    checked: int


def count_selection(connection: sqlite3.Connection, matching: Condition) -> Selection:
    """Count the works that match, their art, and the art that the user checked."""
    row = connection.execute(
        f"""
        SELECT
            COUNT(*),
            COALESCE(SUM(kind = 'art'), 0),
            COALESCE(SUM(kind = 'art' AND curation_status = 'checked-by-you'), 0)
        FROM artworks WHERE {matching.sql}
        """,
        matching.values,
    ).fetchone()
    return Selection(*row)


def selected_art(
    connection: sqlite3.Connection, matching: Condition, *, checked: bool
) -> list[str]:
    """Return the IDs of the art that matches in the order of the wall, with the
    art that the user checked only when asked."""
    leave_out = "" if checked else " AND curation_status != 'checked-by-you'"
    return [
        artwork_id
        for (artwork_id,) in connection.execute(
            f"SELECT id FROM artworks WHERE kind = 'art'{leave_out}"
            f" AND {matching.sql} ORDER BY catalog_order",
            matching.values,
        )
    ]
