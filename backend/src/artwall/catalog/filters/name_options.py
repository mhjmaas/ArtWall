"""Options that are a name with how many artworks have it, and the counts of the
artists, styles, kinds, and curation statuses."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Literal, get_args

from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.catalog.filters.conditions import has_status


@dataclass(frozen=True)
class NameOption:
    """A name to filter by, with the number of artworks.

    It is None for the artworks without one. Periods, kinds, and statuses are codes."""

    name: str | None
    count: int


@dataclass(frozen=True)
class CurationCounts:
    """Every kind and every filter for the status in order, also without works."""

    kinds: list[NameOption]
    statuses: list[NameOption]


def count_curation(connection: sqlite3.Connection) -> CurationCounts:
    """Count the artworks of every kind and status."""
    kinds, statuses = get_args(ArtworkKind), get_args(StatusFilter)
    of_statuses = [has_status([status]) for status in statuses]
    # One pass, without the sorting that grouping by them would take.
    sums = [
        *("SUM(kind = ?)" for _ in kinds),
        *(f"SUM({one.sql})" for one in of_statuses),
    ]
    row = connection.execute(
        f"SELECT {', '.join(sums)} FROM artworks",
        (*kinds, *(value for one in of_statuses for value in one.values)),
    ).fetchone()
    # Without artworks, every sum is NULL.
    counts = [count or 0 for count in row]
    kind_counts, status_counts = counts[: len(kinds)], counts[len(kinds) :]
    return CurationCounts(
        kinds=[
            NameOption(kind, count)
            for kind, count in zip(kinds, kind_counts, strict=True)
        ],
        statuses=[
            NameOption(status, count)
            for status, count in zip(statuses, status_counts, strict=True)
        ],
    )


def entry_options(
    connection: sqlite3.Connection, column: Literal["artist_id", "style_id"]
) -> list[NameOption]:
    """Return the artists or the styles that artworks have, with the works without one as
    the last."""
    options = [
        NameOption(name, count)
        for name, count in connection.execute(
            "SELECT name, COUNT(*) FROM artworks"
            f" JOIN list_entries ON list_entries.id = {column}"
            f" GROUP BY {column} ORDER BY name_key, {column}"
        )
    ]
    (without,) = connection.execute(
        f"SELECT COUNT(*) FROM artworks WHERE {column} IS NULL"
    ).fetchone()
    return [*options, NameOption(None, without)] if without else options
