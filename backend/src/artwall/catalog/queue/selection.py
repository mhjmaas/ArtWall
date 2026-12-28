"""Choosing the works on the wall for the Curator: how many of them it would
curate, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import posixpath
import sqlite3
from collections import deque
from dataclasses import dataclass

from artwall.catalog.filters.conditions import Condition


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


def art_from_each_folder(connection: sqlite3.Connection, most: int) -> list[str]:
    """Return the IDs of art that is not curated, at most this many: the first of
    each folder in the order of the wall, then the second of each, and so on, so
    that they show how the Curator does with different art."""
    folders: dict[str, deque[str]] = {}
    for artwork_id, relative_path in connection.execute(
        "SELECT id, relative_path FROM artworks"
        " WHERE kind = 'art' AND curation_status = 'not-curated'"
        " ORDER BY catalog_order"
    ):
        folder = posixpath.dirname(relative_path)
        folders.setdefault(folder, deque()).append(artwork_id)
    chosen: list[str] = []
    while folders and len(chosen) < most:
        for folder, works in list(folders.items()):
            if len(chosen) == most:
                break
            chosen.append(works.popleft())
            if not works:
                del folders[folder]
    return chosen
