"""The folder sections that divide the wall of the whole catalog."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import groupby
from typing import TypedDict


class FolderSection(TypedDict):
    """A folder that directly holds artwork, and how many it holds."""

    folder: str
    count: int


@dataclass(frozen=True)
class FolderSections:
    """Every folder section in catalog order, with the snapshot they are from."""

    snapshot: int
    sections: list[FolderSection]


def _sections(paths: Iterable[tuple[str]]) -> list[FolderSection]:
    """Count the paths of each folder, which catalog order keeps together."""
    folders = (path.rpartition("/")[0] for (path,) in paths)
    return [
        FolderSection(folder=folder, count=sum(1 for _ in artworks))
        for folder, artworks in groupby(folders)
    ]


def folder_sections(connection: sqlite3.Connection) -> list[FolderSection]:
    """Return the sections; catalog order keeps the artworks of each together."""
    return _sections(
        connection.execute("SELECT relative_path FROM artworks ORDER BY catalog_order")
    )


def art_folders(connection: sqlite3.Connection) -> list[FolderSection]:
    """Return the folders that directly hold art, counting only their art."""
    return _sections(
        connection.execute(
            "SELECT relative_path FROM artworks WHERE kind = 'art'"
            " ORDER BY catalog_order"
        )
    )
