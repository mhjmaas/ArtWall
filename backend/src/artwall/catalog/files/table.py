"""The table with every file of the artworks, and where one is missing from."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable
from typing import NamedTuple

from artwall.artworks.record import ArtworkKind, Place
from artwall.catalog.files.folders import parent_of
from artwall.catalog.filters.conditions import Condition, file_is_inside


class StoredFile(NamedTuple):
    """A file of an artwork as the latest scan left it."""

    artwork_id: str
    relative_path: str
    sha256: str
    file_size: int
    modified_at: float
    missing: bool
    # What its folder is marked as, or the nearest one around it that has a mark.
    mark: ArtworkKind | None


def read_files(connection: sqlite3.Connection) -> list[StoredFile]:
    """Return every file, those that are there first, in the order of the wall."""
    return [
        StoredFile(*row)
        for row in connection.execute(
            f"SELECT {', '.join(StoredFile._fields)} FROM artwork_files"
            " ORDER BY missing, file_order, relative_path"
        )
    ]


def store_files(connection: sqlite3.Connection, files: Iterable[StoredFile]) -> None:
    """Replace all files. They get their marks and their order after that."""
    connection.execute("DELETE FROM artwork_files")
    add_files(connection, files)


def add_files(connection: sqlite3.Connection, files: Iterable[StoredFile]) -> None:
    """Add files that the table does not have."""
    connection.executemany(
        f"INSERT INTO artwork_files ({', '.join(StoredFile._fields)})"
        f" VALUES ({', '.join('?' * len(StoredFile._fields))})",
        files,
    )


def read_places(
    connection: sqlite3.Connection, artwork_ids: Collection[str]
) -> dict[str, tuple[Place, ...]]:
    """Return all files of some artworks, by Artwork ID: those that are there in the
    order of the wall, and then the missing ones."""
    found: dict[str, list[Place]] = {artwork_id: [] for artwork_id in artwork_ids}
    for artwork_id, path, size, modified_at, missing, mark in connection.execute(
        "SELECT artwork_id, relative_path, file_size, modified_at, missing, mark"
        " FROM artwork_files WHERE artwork_id IN (SELECT value FROM json_each(?))"
        " ORDER BY missing, file_order, relative_path",
        (json.dumps(list(found)),),
    ):
        found[artwork_id].append(Place(path, size, modified_at, bool(missing), mark))
    return {artwork_id: tuple(places) for artwork_id, places in found.items()}


def known_names(
    connection: sqlite3.Connection, folder: str, but_of: str | None
) -> set[str]:
    """Return the names of the files that the catalog knows in a folder, but not of one
    artwork, by its Artwork ID."""
    # A file that was just deleted is still a work until the next scan.
    inside = (
        file_is_inside([folder])
        if folder
        else Condition("missing = 0 AND instr(relative_path, '/') = 0")
    )
    paths = connection.execute(
        f"SELECT relative_path FROM artwork_files WHERE {inside.sql}"
        " AND artwork_id IS NOT ?",
        (*inside.values, but_of),
    )
    return {path.rpartition("/")[2] for (path,) in paths if parent_of(path) == folder}
