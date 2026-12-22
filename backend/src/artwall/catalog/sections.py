"""The sections that divide the wall, and the folders that directly hold artwork."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import groupby
from typing import TypedDict

from artwall.catalog.conditions import Condition, all_of

EVERY_WORK = all_of([])


class FolderSection(TypedDict):
    """A folder that directly holds artwork, and how many it holds."""

    folder: str
    count: int


@dataclass(frozen=True)
class WallSection:
    """A stretch of the wall, with what tells it apart from the others."""

    key: str
    name: str
    count: int


@dataclass(frozen=True)
class WallSections:
    """Every section in the order of the wall, with the snapshot they are from."""

    snapshot: int
    sections: list[WallSection]


def _sections(paths: Iterable[tuple[str]]) -> list[FolderSection]:
    """Count the paths of each folder, which catalog order keeps together."""
    folders = (path.rpartition("/")[0] for (path,) in paths)
    return [
        FolderSection(folder=folder, count=sum(1 for _ in artworks))
        for folder, artworks in groupby(folders)
    ]


def folder_sections(
    connection: sqlite3.Connection, matching: Condition = EVERY_WORK
) -> list[FolderSection]:
    """Return the folders that directly hold a match; catalog order keeps the
    artworks of each together."""
    return _sections(
        connection.execute(
            f"SELECT relative_path FROM artworks WHERE {matching.sql}"
            " ORDER BY catalog_order",
            matching.values,
        )
    )


def art_folders(connection: sqlite3.Connection) -> list[FolderSection]:
    """Return the folders that directly hold art, counting only their art."""
    return _sections(
        connection.execute(
            "SELECT relative_path FROM artworks WHERE kind = 'art'"
            " ORDER BY catalog_order"
        )
    )
