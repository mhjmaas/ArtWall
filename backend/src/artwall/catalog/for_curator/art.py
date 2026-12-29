"""What the Curator may know of the art, which is less than what the user sees.

A work of art can also be in folders with other pictures or without a mark. The Curator
gets the names of files in folders that count as art alone, and no title, artist, or
year from the name of another file. What it wrote itself before is left out when it
names something that is hidden now (hidden_names.py). Its searches use no more than that
either, because finding a work by a hidden name confirms that name.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Texts
from artwall.artworks.work_reasons import curators_words
from artwall.catalog.files.folders import parent_of
from artwall.catalog.filters.active import ActiveFilters, filter_condition
from artwall.catalog.filters.conditions import Condition, all_of
from artwall.catalog.folder_marks import OWN_KIND
from artwall.catalog.for_curator.hidden_names import (
    read_hidden_names,
    without_hidden_names,
)
from artwall.catalog.for_curator.known_art import (
    artists_known,
    by_what_it_knows,
    marks_of_folders,
    narrowed_art,
    read_known,
    read_with_known,
)
from artwall.catalog.for_curator.known_details import files_told_by
from artwall.catalog.lists.artists.known_names import (
    names_of_artist,
    with_artist_names,
)
from artwall.catalog.queries import (
    find_row,
    select_page,
    summarize_matches,
)
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.saving.artists import KnownArtists, read_known_artists
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.wall.sections import FolderSection
from artwall.core.database import connect_database


@dataclass(frozen=True)
class ArtPage:
    """Some of the art that the Curator found, and how much it found."""

    records: list[ArtworkRecord]
    total: int


class CuratorsArt:
    """Reads art for the Curator. What it may not know is not in the records: without
    a title that it may know, that is empty, and without a file, so is the path."""

    def __init__(self, data_dir: Path, saved_searches: SavedSearchStore) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._saved_searches = saved_searches
        self._narrowed = SnapshotCache(narrowed_art)
        self.hidden_names = SnapshotCache(read_hidden_names)

    def find(self, artwork_id: str) -> ArtworkRecord | None:
        """Return a work, also by an Artwork ID that it had before, or None when there
        is none or when it is no art."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            row = find_row(connection, artwork_id)
            if row is None or row["kind"] != "art":
                return None
            [found] = self._as_told(connection, [row["id"]])
            return with_artist_names(connection, found)

    def page(self, limit: int, offset: int, filters: ActiveFilters) -> ArtPage:
        """Return some of the art that matches, in the order of the wall."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            works = self._narrowed.read(connection)
            artists = artists_known(connection, works)
            chosen = filter_condition(
                connection, filters, self._saved_searches, artists
            )
            matching = all_of(
                [
                    Condition("kind = 'art'"),
                    by_what_it_knows(connection, chosen, works, artists),
                ]
            )
            rows = select_page(connection, matching, limit, offset)
            return ArtPage(
                self._as_told(connection, [row["id"] for row in rows]),
                summarize_matches(connection, matching).count,
            )

    def _as_told(
        self, connection: sqlite3.Connection, ids: Sequence[str]
    ) -> list[ArtworkRecord]:
        """Return works of art with only what may be told of them, also in what the
        Curator wrote about them before."""
        return [
            without_hidden_names(
                record, known, lambda: self.hidden_names.read(connection)
            )
            for record, known in read_with_known(connection, ids)
        ]

    def forgot(self, artwork_id: str, words: Collection[str]) -> bool:
        """Tell whether the Curator may not hear of some of its own words about a work
        any more, which were among its notes and reasons before."""
        known = self.find(artwork_id)
        return known is None or not curators_words(known).issuperset(words)

    def hides(
        self, works: Mapping[str, Collection[str]], folders: Collection[str]
    ) -> bool:
        """Tell whether a user hid any of this from the Curator since: a work, by its
        ID with the files that told its details, or a folder. A deleted work counts."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            mark_in = marks_of_folders(connection)
            kinds = _kinds(connection, works)
            for artwork_id, files in works.items():
                if kinds.get(artwork_id) != "art":
                    return True
                outside = {one for one in files if mark_in(parent_of(one)) != "art"}
                if outside and not outside <= _files_known(connection, artwork_id):
                    return True
            others = {folder for folder in folders if mark_in(folder) != "art"}
            known = _folders(connection) if others else []
            return not others <= {one["folder"] for one in known}

    def folders(self) -> list[FolderSection]:
        """Return the folders that directly hold art and count as art, in the order of
        the wall, with their number of works.

        A work that is in none of those, because a user chose its kind, counts in the
        one where it hangs."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            return _folders(connection)

    def names_of_artist(self, name: str) -> Texts:
        """Return what the artist whom a name means is called in every language, or
        nothing when the art does not have them."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            return names_of_artist(connection, name)

    def artists(self, without: str) -> KnownArtists:
        """Return the artists of the art but for one work, as they are now: works that
        were just saved count before there is a snapshot with them."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            return read_known_artists(connection, without)


def _kinds(
    connection: sqlite3.Connection, artwork_ids: Iterable[str]
) -> dict[str, str]:
    """Return the kinds of works by their IDs, or by former ones, also of missing
    ones."""
    ids = list(artwork_ids)
    kinds = dict(
        connection.execute(
            "SELECT id, kind FROM artworks WHERE id IN (SELECT value FROM"
            " json_each(:ids)) UNION ALL SELECT id, kind FROM missing_artworks"
            " WHERE id IN (SELECT value FROM json_each(:ids))",
            {"ids": json.dumps(ids)},
        ).fetchall()
    )
    for former_id in set(ids) - kinds.keys():
        if row := find_row(connection, former_id):
            kinds[former_id] = row["kind"]
    return kinds


def _files_known(connection: sqlite3.Connection, artwork_id: str) -> set[str]:
    """Return the files of a work that the Curator may know now."""
    row = find_row(connection, artwork_id)
    known = [] if row is None else read_known(connection, [row["id"]])
    return {path for work in known for path in files_told_by(work)}


def _folders(connection: sqlite3.Connection) -> list[FolderSection]:
    works: dict[str, set[str]] = {}
    for artwork_id, path in connection.execute(
        "SELECT id, artwork_files.relative_path FROM artworks JOIN artwork_files"
        " ON artwork_id = id WHERE kind = 'art' AND missing = 0 AND (mark = 'art'"
        f" OR ({OWN_KIND} AND file_order = catalog_order AND NOT EXISTS (SELECT 1"
        " FROM artwork_files AS other WHERE other.artwork_id = id"
        " AND other.missing = 0 AND other.mark = 'art')))"
        " ORDER BY file_order"
    ):
        works.setdefault(parent_of(path), set()).add(artwork_id)
    return [
        FolderSection(folder=folder, count=len(those))
        for folder, those in works.items()
    ]
