"""The sections that divide the wall, and the folders that directly hold artwork."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import groupby
from typing import TypedDict

from artwall.catalog.files.folders import parent_of
from artwall.catalog.filters.conditions import Condition, all_of
from artwall.catalog.filters.renamed import Renamed

EVERY_WORK = all_of([])


class FolderSection(TypedDict):
    """A folder that directly holds artwork, and how many it holds."""

    folder: str
    count: int


@dataclass(frozen=True)
class WallSection:
    """A stretch of the wall, with what tells it apart from the others."""

    key: str
    # None for what no user named: the periods, the Favorites, and the works without an
    # artist, a style, a tag, or a collection. Their key is a code.
    name: str | None
    count: int


@dataclass(frozen=True)
class WallSections:
    """Every section in the order of the wall, with the snapshot they are from."""

    snapshot: int
    # What the sections are.
    group: str
    sections: list[WallSection]
    # The languages of the names that have none in the one of Artwall.
    names_in_other_languages: Mapping[str, str]
    # What the names in the filters are called now, where that is something else.
    renamed: Renamed


def _sections(paths: Iterable[tuple[str]]) -> list[FolderSection]:
    """Count the paths of each folder, which catalog order keeps together."""
    folders = (parent_of(path) for (path,) in paths)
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
