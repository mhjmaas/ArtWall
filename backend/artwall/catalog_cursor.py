"""Resolve public cursor values inside one catalog snapshot."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable

from artwall.catalog_page import CatalogCursor, decode_cursor
from artwall.scanner import ArtworkRecord


def resolve_cursor_in_connection(
    connection: sqlite3.Connection,
    after: CatalogCursor | str | None,
    record_factory: Callable[[sqlite3.Row], ArtworkRecord],
) -> CatalogCursor | None:
    """Resolve an anchor using the same connection as the next page query."""
    if after is None or isinstance(after, CatalogCursor):
        return after
    try:
        artwork_id = decode_cursor(after).artwork_id
        encoded = True
    except ValueError:
        artwork_id = after
        encoded = False

    row = connection.execute(
        "SELECT * FROM artworks WHERE id = ?", (artwork_id,)
    ).fetchone()
    if row is None:
        message = (
            "Catalog snapshot changed; restart pagination"
            if encoded
            else "Invalid keyset cursor"
        )
        raise ValueError(message)
    record = record_factory(row)
    return CatalogCursor(record.catalog_order, record.id)
