"""Persistent natural ordering for the artwork catalog."""

from __future__ import annotations

import re
import sqlite3
import unicodedata

_NUMBER_TOKEN = re.compile(r"(\d+)")


def natural_sort_key(path: str) -> tuple[tuple[int, int | str], ...]:
    """Return a case-insensitive key with numeric path runs compared numerically."""
    folded = unicodedata.normalize("NFC", path).casefold()
    key: list[tuple[int, int | str]] = []
    for token in _NUMBER_TOKEN.split(folded):
        if not token:
            continue
        if token.isdigit():
            key.append((1, int(token)))
        else:
            key.append((0, token))
    return tuple(key)


def assign_catalog_order(connection: sqlite3.Connection) -> None:
    """Assign stable ranks using natural path order and Artwork ID tie-breaking."""
    rows = connection.execute("SELECT id, relative_path FROM artworks").fetchall()
    ordered = sorted(
        rows,
        key=lambda row: (natural_sort_key(row[1]), row[0]),
    )
    connection.executemany(
        "UPDATE artworks SET catalog_order = ? WHERE id = ?",
        [(rank, row[0]) for rank, row in enumerate(ordered)],
    )
