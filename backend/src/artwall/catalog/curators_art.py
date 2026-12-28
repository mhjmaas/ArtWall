"""What the Curator may know of the art, which is less than what the user sees.

A work of art can also be in folders with other pictures or without a mark. The Curator
gets the names of files in folders that count as art alone, and no title, artist, or
year from the name of another file. Its searches use no more than that either, because
finding a work by a hidden name confirms that name.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from artwall.art_root.file_names import NamedWork, read_file_names, title_fallback
from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.artworks.search_text import search_paths
from artwall.catalog.active_filters import ActiveFilters, filter_condition
from artwall.catalog.artists import KnownArtists, read_known_artists
from artwall.catalog.codec import row_from_record
from artwall.catalog.conditions import Condition, all_of, any_of
from artwall.catalog.files.folders import parent_of
from artwall.catalog.folder_marks import OWN_KIND, mark_of, read_marks
from artwall.catalog.queries import (
    find_row,
    read_artworks,
    select_page,
    summarize_matches,
)
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.schema import initialize_database
from artwall.catalog.sections import FolderSection
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.core.database import connect_database

MarkIn = Callable[[str], ArtworkKind | None]
"""Returns what a folder is marked as, or the nearest one around it."""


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
        self._narrowed = SnapshotCache(_narrowed_art)

    def find(self, artwork_id: str) -> ArtworkRecord | None:
        """Return a work, also by an Artwork ID that it had before, or None when there
        is none or when it is no art."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            row = find_row(connection, artwork_id)
            if row is None or row["kind"] != "art":
                return None
            [found] = _read(connection, [row["id"]])
            return found

    def page(self, limit: int, offset: int, filters: ActiveFilters) -> ArtPage:
        """Return some of the art that matches, in the order of the wall."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            chosen = filter_condition(connection, filters, self._saved_searches)
            matching = all_of(
                [
                    Condition("kind = 'art'"),
                    _by_what_it_knows(connection, chosen, self._narrowed),
                ]
            )
            rows = select_page(connection, matching, limit, offset)
            return ArtPage(
                _read(connection, [row["id"] for row in rows]),
                summarize_matches(connection, matching).count,
            )

    def hides(
        self, works: Mapping[str, Collection[str]], folders: Collection[str]
    ) -> bool:
        """Tell whether a user hid any of this from the Curator since: a work, by its
        ID with the files that told its details, or a folder. A deleted work counts."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            mark_in = _marks(connection)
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

    def artists(self, without: str) -> KnownArtists:
        """Return the artists of the art but for one work, as they are now: works that
        were just saved count before there is a snapshot with them."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            return read_known_artists(connection, without)


def known_to_curator(record: ArtworkRecord, mark_in: MarkIn) -> ArtworkRecord:
    """Return a work of art with only what the Curator may know of it.

    When no present file is in an art folder, it gets the place where the work hangs if
    the user chose the kind of the work itself, and otherwise none."""
    present = [place for place in record.places if not place.missing]
    places = [place for place in present if place.mark == "art"]
    if not places and "kind" in record.origins.fields:
        places = present[:1]
    paths = [place.relative_path for place in places]
    told = read_file_names(paths)

    def may_know(field: OriginField) -> bool:
        path = record.names_read.get(field)
        return (
            path is None
            # Somebody filled it in since.
            or field in record.origins.fields
            or path in paths
            or mark_in(parent_of(path)) == "art"
        )

    known = replace(
        record, places=tuple(places), relative_path=paths[0] if paths else ""
    )
    # What takes the place of a hidden detail was read from the name of a file as well.
    instead = told.read_from if told else {}
    known = replace(
        known,
        names_read={
            **{one: path for one, path in instead.items() if not may_know(one)},
            **{one: path for one, path in record.names_read.items() if may_know(one)},
        },
    )
    if not may_know("title"):
        known = _with_title(known, told)
    if not may_know("artist"):
        known = replace(known, artist=told.artist if told else None)
    if not may_know("year"):
        known = replace(known, year=told.year if told else None)
    return known


def files_told_by(known: ArtworkRecord) -> set[str]:
    """Return the files whose names or folders are in what the Curator knows of a work:
    those that it has, and those that told its details."""
    told = {
        path
        for field, path in known.names_read.items()
        # Otherwise somebody filled it in since.
        if field not in known.origins.fields
    }
    return told | {place.relative_path for place in known.places}


def _with_title(record: ArtworkRecord, told: NamedWork | None) -> ArtworkRecord:
    """Return a work with the title that the names of its known files tell."""
    if told is not None:
        return replace(record, title=told.title, title_from_name=False)
    first = title_fallback(record.relative_path) if record.places else ""
    return replace(record, title=first, title_from_name=True)


def _marks(connection: sqlite3.Connection) -> MarkIn:
    marks = read_marks(connection)
    return lru_cache(maxsize=None)(lambda folder: mark_of(folder, marks))


def _kinds(
    connection: sqlite3.Connection, artwork_ids: Iterable[str]
) -> dict[str, str]:
    """Return the kinds of works by their IDs, or by former ones, also of missing ones."""
    ids = list(artwork_ids)
    kinds = dict(
        connection.execute(
            "SELECT id, kind FROM artworks WHERE id IN (SELECT value FROM json_each(:ids))"
            " UNION ALL SELECT id, kind FROM missing_artworks"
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
    known = [] if row is None else _read(connection, [row["id"]])
    return {path for work in known for path in files_told_by(work)}


def _read(connection: sqlite3.Connection, ids: Sequence[str]) -> list[ArtworkRecord]:
    mark_in = _marks(connection)
    return [
        known_to_curator(record, mark_in) for record in read_artworks(connection, ids)
    ]


def _narrowed_art(connection: sqlite3.Connection) -> list[ArtworkRecord]:
    """Return the art of which the Curator may not know everything, as it knows it."""
    mark_in = _marks(connection)
    ids = [
        artwork_id
        for artwork_id, names_read, elsewhere in connection.execute(
            "SELECT id, names_read, id IN (SELECT artwork_id FROM artwork_files"
            " WHERE missing = 0 AND mark IS NOT 'art') FROM artworks WHERE kind = 'art'"
        )
        if elsewhere
        or any(
            mark_in(parent_of(path)) != "art"
            for path in json.loads(names_read).values()
        )
    ]
    return _read(connection, ids)


def _by_what_it_knows(
    connection: sqlite3.Connection,
    chosen: Condition,
    narrowed: SnapshotCache[list[ArtworkRecord]],
) -> Condition:
    """Match the works by what the Curator may know of them.

    For those of which it may not know everything, the condition applies to tables with
    only what it may know, which have the names of the real ones."""
    works = narrowed.read(connection)
    if not works:
        return chosen
    for table in ("artworks", "artwork_files"):
        connection.execute(
            f"CREATE TEMP TABLE known_{table} AS SELECT * FROM {table} WHERE 0"
        )
    _insert(
        connection,
        "known_artworks",
        (
            {
                **row_from_record(work),
                "catalog_order": 0,
                "search_paths": search_paths(
                    place.relative_path for place in work.places
                ),
            }
            for work in works
        ),
    )
    _insert(
        connection,
        "known_artwork_files",
        (
            {
                "artwork_id": work.id,
                "relative_path": place.relative_path,
                "missing": False,
            }
            for work in works
            for place in work.places
        ),
    )
    return any_of(
        [
            all_of([Condition("id NOT IN (SELECT id FROM known_artworks)"), chosen]),
            Condition(
                "id IN (WITH artworks AS (SELECT * FROM temp.known_artworks),"
                " artwork_files AS (SELECT * FROM temp.known_artwork_files)"
                f" SELECT id FROM artworks WHERE {chosen.sql})",
                chosen.values,
            ),
        ]
    )


def _insert(
    connection: sqlite3.Connection, table: str, rows: Iterable[dict[str, object]]
) -> None:
    for row in rows:
        connection.execute(
            f"INSERT INTO temp.{table} ({', '.join(row)})"
            f" VALUES ({', '.join('?' * len(row))})",
            tuple(row.values()),
        )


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
