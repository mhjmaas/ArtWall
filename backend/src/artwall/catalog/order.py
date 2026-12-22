"""Hanging every artwork in the first of its present folders, in the order of the
wall."""

from __future__ import annotations

import sqlite3

from artwall.artworks.search_text import search_paths
from artwall.artworks.wall_order import wall_key


def hang_in_order(connection: sqlite3.Connection) -> None:
    """Rank the present files by folder and natural file name, and give every artwork
    the path, the rank, and the facts of its first one, with all its paths to search."""
    files = sorted(
        connection.execute(
            "SELECT rowid, artwork_id, relative_path, file_size, modified_at"
            " FROM artwork_files WHERE missing = 0"
        ).fetchall(),
        key=lambda file: wall_key(file["relative_path"]),
    )
    connection.executemany(
        "UPDATE artwork_files SET file_order = ? WHERE rowid = ?",
        [(rank, file["rowid"]) for rank, file in enumerate(files)],
    )
    first: dict[str, tuple[int, sqlite3.Row]] = {}
    paths: dict[str, list[str]] = {}
    for rank, file in enumerate(files):
        first.setdefault(file["artwork_id"], (rank, file))
        paths.setdefault(file["artwork_id"], []).append(file["relative_path"])
    connection.executemany(
        "UPDATE artworks SET catalog_order = ?, relative_path = ?, file_size = ?,"
        " modified_at = ?, search_paths = ? WHERE id = ?",
        [
            (
                rank,
                file["relative_path"],
                file["file_size"],
                file["modified_at"],
                search_paths(paths[artwork_id]),
                artwork_id,
            )
            for artwork_id, (rank, file) in first.items()
        ],
    )
