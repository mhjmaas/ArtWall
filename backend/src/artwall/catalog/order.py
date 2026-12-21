"""Persistent ordering for the artwork catalog, folder by folder."""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from functools import lru_cache

_NUMBER_TOKEN = re.compile(r"(\d+)")

_NaturalKey = tuple[tuple[int, int | str], ...]


def _natural_key(name: str) -> _NaturalKey:
    """Return a case-insensitive key with numeric runs compared numerically."""
    folded = unicodedata.normalize("NFC", name).casefold()
    key: list[tuple[int, int | str]] = []
    for token in _NUMBER_TOKEN.split(folded):
        if not token:
            continue
        if token.isdecimal():
            key.append((1, int(token)))
        else:
            key.append((0, token))
    return tuple(key)


# Artworks share few folders, so this saves most of the work of a sort.
@lru_cache(maxsize=10_000)
def folder_key(folder: str) -> tuple[tuple[_NaturalKey, ...], str]:
    """Order folders as the wall does, by the natural order of each name."""
    # The exact name keeps folders apart whose names are naturally equal.
    return tuple(_natural_key(name) for name in folder.split("/")), folder


def _catalog_key(path: str, artwork_id: str) -> tuple[object, ...]:
    """Order a folder's own artworks together, before those in its subfolders."""
    folder, _, filename = path.rpartition("/")
    return *folder_key(folder), _natural_key(filename), artwork_id


def assign_catalog_order(connection: sqlite3.Connection) -> None:
    """Assign stable ranks by folder, natural filename, and then Artwork ID."""
    rows = connection.execute("SELECT id, relative_path FROM artworks").fetchall()
    ordered = sorted(
        rows,
        key=lambda row: _catalog_key(row[1], row[0]),
    )
    connection.executemany(
        "UPDATE artworks SET catalog_order = ? WHERE id = ?",
        [(rank, row[0]) for rank, row in enumerate(ordered)],
    )
