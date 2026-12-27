"""Options that are a name with how many artworks have it, and the counts of the
styles, kinds, and curation statuses."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import get_args

from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.artworks.search_text import name_key
from artwall.catalog.conditions import has_status


@dataclass(frozen=True)
class NameOption:
    """A name to filter by, with the number of artworks.

    It is None for the artworks without one. Periods, kinds, and statuses are codes."""

    name: str | None
    count: int


@dataclass(frozen=True)
class CurationCounts:
    """Every kind and every filter for the status in order, also without works, and the
    unstyled ones."""

    kinds: list[NameOption]
    statuses: list[NameOption]
    unstyled: int


def count_curation(connection: sqlite3.Connection) -> CurationCounts:
    """Count the artworks of every kind and status, and those without a style."""
    kinds, statuses = get_args(ArtworkKind), get_args(StatusFilter)
    of_statuses = [has_status([status]) for status in statuses]
    # One pass, without the sorting that grouping by them would take.
    sums = [
        *("SUM(kind = ?)" for _ in kinds),
        *(f"SUM({one.sql})" for one in of_statuses),
        "SUM(style IS NULL)",
    ]
    row = connection.execute(
        f"SELECT {', '.join(sums)} FROM artworks",
        (*kinds, *(value for one in of_statuses for value in one.values)),
    ).fetchone()
    # Without artworks, every sum is NULL.
    counts = [count or 0 for count in row]
    kind_counts, status_counts = counts[: len(kinds)], counts[len(kinds) : -1]
    return CurationCounts(
        kinds=[
            NameOption(kind, count)
            for kind, count in zip(kinds, kind_counts, strict=True)
        ],
        statuses=[
            NameOption(status, count)
            for status, count in zip(statuses, status_counts, strict=True)
        ],
        unstyled=counts[-1],
    )


def style_options(connection: sqlite3.Connection, unstyled: int) -> list[NameOption]:
    """Return the styles that artworks have, with those without one as the last.

    Those that only differ in letter case or spaces are one, by their most common
    spelling.
    """
    counts: dict[str, int] = {}
    spellings: dict[str, str] = {}
    for name, count in connection.execute(
        "SELECT style, COUNT(*) FROM artworks WHERE style IS NOT NULL"
        " GROUP BY style ORDER BY COUNT(*) DESC, style"
    ):
        spelling = spellings.setdefault(name_key(name), name)
        counts[spelling] = counts.get(spelling, 0) + count
    options = [NameOption(name, counts[name]) for name in sorted(counts, key=name_key)]
    return [*options, *without_name(unstyled)]


def without_name(count: int) -> list[NameOption]:
    """Return the option for the artworks without a name, if there are any."""
    return [NameOption(None, count)] if count else []
