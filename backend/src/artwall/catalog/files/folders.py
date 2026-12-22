"""The folders that the files are in, and how many artworks each holds."""

from __future__ import annotations

import sqlite3
from collections import Counter
from functools import lru_cache
from itertools import groupby
from operator import itemgetter

from artwall.artworks.wall_order import folder_key


def parent_of(path: str) -> str:
    """Return the folder around a file or folder, which is "" for the art root."""
    return path.rpartition("/")[0]


# Artworks share few folders.
@lru_cache(maxsize=10_000)
def with_folders_around(folder: str) -> tuple[str, ...]:
    """Return a folder and every one around it, up to the art root."""
    folders = [folder]
    while folder:
        folder = parent_of(folder)
        folders.append(folder)
    return tuple(folders)


def count_folders(connection: sqlite3.Connection) -> list[tuple[str, int]]:
    """Return every folder but the art root in the order of the wall, with the number
    of different artworks in it and below it."""
    counts: Counter[str] = Counter()
    files = connection.execute(
        "SELECT artwork_id, relative_path FROM artwork_files WHERE missing = 0"
        " ORDER BY artwork_id"
    )
    for _, places in groupby(files, key=itemgetter(0)):
        folders = {parent_of(path) for _, path in places}
        counts.update(
            {one for folder in folders for one in with_folders_around(folder)}
        )
    del counts[""]
    return [(folder, counts[folder]) for folder in sorted(counts, key=folder_key)]
