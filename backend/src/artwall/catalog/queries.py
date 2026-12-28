"""Queries for the artworks of an Active result set, and for all about some."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, replace

from artwall.artworks.record import ArtworkRecord, without_path
from artwall.catalog.files.table import read_places
from artwall.catalog.filters.conditions import Condition
from artwall.catalog.records import detailed_records

# What wall_records needs.
_WALL_COLUMNS = (
    "number, id, sha256, relative_path, title, artist_id, year, favorite, width, height,"
    " orientation, format, file_size, modified_at"
)


@dataclass(frozen=True)
class MatchSummary:
    """How many artworks match, and the catalog order of the first, if any."""

    count: int
    first_order: int | None


def summarize_matches(
    connection: sqlite3.Connection, matching: Condition
) -> MatchSummary:
    """Count the artworks that match, and find the first."""
    row = connection.execute(
        f"SELECT COUNT(*), MIN(catalog_order) FROM artworks WHERE {matching.sql}",
        matching.values,
    ).fetchone()
    return MatchSummary(*row)


def select_page(
    connection: sqlite3.Connection,
    matching: Condition,
    limit: int,
    offset: int,
    after_order: int | None = None,
) -> list[sqlite3.Row]:
    """Select one page of the matches in catalog order."""
    after = -1 if after_order is None else after_order
    return connection.execute(
        f"""
        SELECT {_WALL_COLUMNS} FROM artworks
        WHERE catalog_order > ? AND {matching.sql}
        ORDER BY catalog_order
        LIMIT ? OFFSET ?
        """,
        (after, *matching.values, limit, offset),
    ).fetchall()


def select_places(
    connection: sqlite3.Connection, orders: Sequence[int]
) -> list[sqlite3.Row]:
    """Select the artworks at these places of the catalog order, which may repeat."""
    rows = connection.execute(
        f"SELECT catalog_order, {_WALL_COLUMNS} FROM artworks WHERE catalog_order IN"
        f" ({', '.join('?' * len(orders))})",
        tuple(orders),
    )
    found = {row["catalog_order"]: row for row in rows}
    return [found[order] for order in orders]


def select_orders(connection: sqlite3.Connection, matching: Condition) -> list[int]:
    """Return the catalog order of every match, from the first to the last."""
    rows = connection.execute(
        f"SELECT catalog_order FROM artworks WHERE {matching.sql}", matching.values
    )
    # With filters on, ordering in the query takes twice as long.
    return sorted(order for (order,) in rows)


def select_position(
    connection: sqlite3.Connection, matching: Condition, order: int
) -> int | None:
    """Return the position of a match by its catalog order, or None if it is none."""
    # One pass over the matches: the artwork itself has to be among them.
    position, last_order = connection.execute(
        f"""
        SELECT COUNT(*) - 1, MAX(catalog_order)
        FROM artworks
        WHERE catalog_order <= ? AND {matching.sql}
        """,
        (order, *matching.values),
    ).fetchone()
    return position if last_order == order else None


def find_row(connection: sqlite3.Connection, artwork_id: str) -> sqlite3.Row | None:
    """Find an artwork by its Artwork ID, or by one that it had before."""
    now = without_path(artwork_id)
    # An ID with a path can also be that of a copy that changed since.
    row: sqlite3.Row | None = connection.execute(
        """
        SELECT * FROM artworks WHERE id = coalesce(
            (SELECT artwork_id FROM former_ids WHERE former_id = ?),
            (SELECT artwork_id FROM former_ids WHERE former_id = ?),
            ?
        )
        """,
        (artwork_id, now, now),
    ).fetchone()
    return row


def read_artworks(
    connection: sqlite3.Connection, artwork_ids: Sequence[str]
) -> list[ArtworkRecord]:
    """Return artworks with everything that is stored about them, and their places,
    without those that are gone."""
    places = read_places(connection, artwork_ids)
    rows = connection.execute(
        "SELECT * FROM artworks WHERE id IN (SELECT value FROM json_each(?))",
        (json.dumps(list(places)),),
    ).fetchall()
    found = {record.id: record for record in detailed_records(connection, rows)}
    return [
        replace(found[one], places=places[one]) for one in artwork_ids if one in found
    ]


def read_artwork(
    connection: sqlite3.Connection, artwork_id: str
) -> ArtworkRecord | None:
    """Return an artwork with everything that is stored about it, and its places."""
    return next(iter(read_artworks(connection, [artwork_id])), None)
