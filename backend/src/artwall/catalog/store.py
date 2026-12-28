from __future__ import annotations

import json
import random
import sqlite3
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path

from artwall.art_root.known_files import KnownFiles
from artwall.art_root.scanner import ImageFile
from artwall.art_root.stored_records import StoredRecords, is_settled
from artwall.artworks.record import ArtworkRecord, without_path
from artwall.catalog.artists import read_alike_artists, with_known_artist
from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.curation import Curation, apply_curation
from artwall.catalog.curators_art import CuratorsArt
from artwall.catalog.edit import ArtworkEdit, add_to_lists, apply_edit
from artwall.catalog.edit import spelled_as_listed as spelled
from artwall.catalog.emptying import empty_database
from artwall.catalog.exceptions import AfterNotOnWallError
from artwall.catalog.file_names import FileNameStore
from artwall.catalog.files.folders import parent_of
from artwall.catalog.files.publishing import publish_scan
from artwall.catalog.filters.active import NO_FILTERS, ActiveFilters, filter_condition
from artwall.catalog.filters.options import FilterOptions, FilterOptionsReader
from artwall.catalog.folder_mark_store import FolderMarkStore
from artwall.catalog.folder_marks import apply_folder_marks
from artwall.catalog.lists.entries import switched_off
from artwall.catalog.lists.spelling import in_shown_names
from artwall.catalog.lists.store import ListStore
from artwall.catalog.lists.suggestions import suggest_for_work
from artwall.catalog.matcher import match_files
from artwall.catalog.missing import Missing, remove_missing
from artwall.catalog.queries import (
    find_row,
    read_artworks,
    select_orders,
    select_page,
    select_places,
    select_position,
    summarize_matches,
)
from artwall.catalog.queue.entries import (
    add,
    earlier_status,
    leave_queue,
    tidy,
)
from artwall.catalog.queue.store import CuratorQueueStore
from artwall.catalog.records import detailed_record, update_record, wall_records
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import (
    CatalogCommit,
    advance_snapshot,
    committed_at,
    last_commit,
    snapshot_version,
)
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.wall.grouped import GroupedWalls
from artwall.catalog.wall.grouping import REPEATING, Grouping
from artwall.catalog.wall.sections import (
    EVERY_WORK,
    WallSection,
    WallSections,
    folder_sections,
)
from artwall.core.codes import ToldCode
from artwall.core.database import connect_database


@dataclass(frozen=True)
class CatalogPage:
    """One bounded page of the wall, and the size of the whole wall."""

    records: list[ArtworkRecord]
    # How many places the wall has. A work can hang in several.
    total: int
    works: int
    snapshot: int


@dataclass(frozen=True)
class RandomChoice:
    """An artwork chosen from the Active result set, and its position there."""

    record: ArtworkRecord
    position: int


@dataclass(frozen=True)
class ArtworkPlace:
    """Where an artwork hangs on the wall of a catalog snapshot."""

    # Its present Artwork ID, or None when it is gone.
    id: str | None
    # None when it does not match, or is not in the section asked for.
    position: int | None
    # It is somewhere on the wall, also when not in the section asked for.
    matches: bool
    snapshot: int


class Catalog:
    """A small SQLite catalog with atomic snapshot replacement."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self.saved_searches = SavedSearchStore(data_dir)
        self.folder_marks = FolderMarkStore(data_dir)
        self.file_names = FileNameStore(data_dir)
        self.lists = ListStore(data_dir)
        self.curators_art = CuratorsArt(data_dir, self.saved_searches)
        self.queue = CuratorQueueStore(data_dir, self.saved_searches)
        self._sections = SnapshotCache(folder_sections)
        self._grouped = GroupedWalls(self.saved_searches)
        self._filter_options = FilterOptionsReader(self.saved_searches)
        self._alike_artists = SnapshotCache(read_alike_artists)

    def connect(self) -> AbstractContextManager[sqlite3.Connection]:
        """Open a transactional connection to the catalog database."""
        return connect_database(self.data_dir, self.db_path)

    def initialize(self) -> None:
        """Create the catalog when it is missing, or refuse one of another version."""
        initialize_database(self.data_dir, self.db_path)

    def start_over(self) -> None:
        """Empty the catalog, and keep a copy. Raises CatalogNotEmptiedError."""
        empty_database(self.data_dir, self.db_path)

    def match(self, records: Sequence[ArtworkRecord]) -> list[str | None]:
        """Return the cataloged artwork whose details each scanned file goes on with,
        or None if it is new, for files in the order of the wall."""
        self.initialize()
        with self.connect() as connection:
            matches = match_files(connection, records)
            return [matches.previous(record.id) for record in records]

    def replace_all(
        self,
        records: Sequence[ArtworkRecord],
        may_lose_all: Callable[[], bool] = lambda: False,
    ) -> None:
        """Atomically merge and replace the catalog snapshot.

        Artwork that is not among the records is missing from then on. No art at all
        more likely means that a drive is not connected than that every artwork was
        deleted, so then the wall stays as it was, unless may_lose_all tells that every
        artwork may go missing.
        """
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            publish_scan(connection, records, may_lose_all)

    def remove_missing(self, told: Missing) -> None:
        """Forget all missing works and copies for good, when there are as many as
        told. Raises OtherWorksMissingError."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            remove_missing(connection, told)
            apply_folder_marks(connection)
            tidy(connection)
            advance_snapshot(connection)

    def last_commit(self) -> CatalogCommit | None:
        """Return when the latest snapshot was published, or None without one."""
        self.initialize()
        with self.connect() as connection:
            return last_commit(connection)

    def known_files(self) -> KnownFiles:
        """Return the files that the current snapshot was made from."""
        self.initialize()
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT relative_path, file_size, modified_at, sha256"
                " FROM artwork_files WHERE missing = 0"
            )
            return KnownFiles((ImageFile(*file), sha256) for *file, sha256 in rows)

    def stored_records(self) -> StoredRecords:
        """Return what a scan can use of files that it does not read again."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            scanned_at = committed_at(connection)
            rows = connection.execute(
                "SELECT id, artworks.sha256, file.relative_path, title, artist, year,"
                " width, height, orientation, format, file.file_size, file.modified_at"
                " FROM artwork_files AS file JOIN artworks ON id = file.artwork_id"
                " WHERE file.missing = 0"
            )
            return StoredRecords(
                (ArtworkRecord(**row) for row in rows),
                scanned_at,
            )

    def vouches_for(self, modified_at: float) -> bool:
        """Tell whether a file that is still from this time has the content that the
        catalog knows."""
        self.initialize()
        with self.connect() as connection:
            return is_settled(modified_at, committed_at(connection))

    def snapshot_page(
        self,
        limit: int,
        offset: int | None,
        filters: ActiveFilters = NO_FILTERS,
        after: str | None = None,
        grouping: Grouping = "folder",
    ) -> CatalogPage:
        """Return a page that starts at an offset, or after a given Artwork ID.

        Raises AfterNotOnWallError unless that one hangs there, in a single place.
        """
        if after is not None and grouping in REPEATING:
            raise AfterNotOnWallError
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            after_order = None
            if after is not None:
                after_order = self._order_of(connection, after)
                if after_order is None:
                    raise AfterNotOnWallError
            snapshot = snapshot_version(connection)
            wall = self._grouped.read(connection, filters, grouping)
            if wall is None:
                matching = filter_condition(connection, filters, self.saved_searches)
                total = works = summarize_matches(connection, matching).count
                rows = select_page(
                    connection, matching, limit, offset or 0, after_order
                )
            else:
                start = offset or 0
                if after_order is not None:
                    place = wall.place_of(after_order)
                    if place is None:
                        raise AfterNotOnWallError
                    start = place + 1
                total, works = len(wall.orders), wall.works
                rows = select_places(connection, wall.orders[start : start + limit])
            records = wall_records(connection, rows)
        return CatalogPage(records, total, works, snapshot)

    def filter_options(self) -> FilterOptions:
        """Return every filter option of the current catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            return self._filter_options.read(connection)

    def artists_like(self, typed: str) -> list[str]:
        """Return the artists whose names are like what somebody typed so far."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            artists = self._alike_artists.read(connection)
        return artists.like_typed(typed)

    def sections(
        self, filters: ActiveFilters = NO_FILTERS, grouping: Grouping = "folder"
    ) -> WallSections:
        """Return the sections of the wall in the current catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            snapshot = snapshot_version(connection)
            wall = self._grouped.read(connection, filters, grouping)
            if wall is not None:
                return WallSections(snapshot, wall.grouping, wall.sections)
            matching = filter_condition(connection, filters, self.saved_searches)
            folders = (
                self._sections.read(connection)
                if matching == EVERY_WORK
                else folder_sections(connection, matching)
            )
            return WallSections(
                snapshot,
                "folder",
                [
                    WallSection(one["folder"], one["folder"], one["count"])
                    for one in folders
                ],
            )

    def place_of(
        self,
        artwork_id: str,
        filters: ActiveFilters,
        grouping: Grouping = "folder",
        section: str | None = None,
    ) -> ArtworkPlace:
        """Find an artwork on the wall, also by a former ID. It is the place in the
        given section, or else the first one."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            row = find_row(connection, artwork_id)
            snapshot = snapshot_version(connection)
            # Also for an artwork that is gone, so that wrong filters are refused.
            matching = filter_condition(connection, filters, self.saved_searches)
            if row is None:
                return ArtworkPlace(None, None, False, snapshot)
            order = row["catalog_order"]
            wall = self._grouped.read(connection, filters, grouping)
            if wall is None:
                place = first = select_position(connection, matching, order)
                if section not in (None, parent_of(row["relative_path"])):
                    place = None
            else:
                place, first = wall.place_of(order, section), wall.place_of(order)
            return ArtworkPlace(row["id"], place, first is not None, snapshot)

    def choose_random(
        self,
        filters: ActiveFilters,
        left_out: str | None = None,
        grouping: Grouping = "folder",
    ) -> RandomChoice | None:
        """Choose any match with the same chance, or None when nothing matches.

        The artwork to leave out is only chosen when it is the only match.
        """
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            matching = filter_condition(connection, filters, self.saved_searches)
            orders = select_orders(connection, matching)
            if not orders:
                return None
            left_out_order = None
            if left_out is not None and len(orders) > 1:
                left_out_order = self._order_of(connection, left_out)
            position = random.randrange(len(orders))
            while orders[position] == left_out_order:
                position = random.randrange(len(orders))
            row = connection.execute(
                "SELECT * FROM artworks WHERE catalog_order = ?", (orders[position],)
            ).fetchone()
            wall = self._grouped.read(connection, filters, grouping)
            place = None if wall is None else wall.place_of(orders[position])
            [record] = wall_records(connection, [row])
        return RandomChoice(record, position if place is None else place)

    def _order_of(self, connection: sqlite3.Connection, artwork_id: str) -> int | None:
        row = find_row(connection, artwork_id)
        return None if row is None else row["catalog_order"]

    def get(self, artwork_id: str) -> ArtworkRecord | None:
        """Return one artwork with everything that is stored about it."""
        self.initialize()
        with self.connect() as connection:
            return _read(connection, without_path(artwork_id))

    def find(self, artwork_id: str) -> ArtworkRecord | None:
        """Return one artwork like get, also by an Artwork ID that it had before."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            row = find_row(connection, artwork_id)
            return None if row is None else _read(connection, row["id"])

    def content_hashes(self) -> set[str]:
        """Return the content hash of every artwork."""
        self.initialize()
        with self.connect() as connection:
            rows = connection.execute("SELECT DISTINCT sha256 FROM artworks")
            return {row["sha256"] for row in rows}

    def known_hashes(self) -> set[str]:
        """Return the content hash of every artwork, also of those that are missing."""
        self.initialize()
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT sha256 FROM artworks UNION SELECT sha256 FROM missing_artworks"
            )
            return {row["sha256"] for row in rows}

    def set_favorite(self, artwork_id: str, favorite: bool) -> ArtworkRecord | None:
        """Persist one artwork's favorite attribute and return the updated record."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE artworks SET favorite = ? WHERE id = ?",
                (favorite, without_path(artwork_id)),
            )
            if cursor.rowcount == 0:
                return None
            return _read(connection, without_path(artwork_id))

    def keep_curator_steps(self, artwork_id: str, steps: Sequence[ToldCode]) -> bool:
        """Keep what the Curator's latest task on an artwork did, in place of what
        an earlier one did. Return False for an artwork that is gone."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = find_row(connection, artwork_id)
            if row is None:
                return False
            connection.execute(
                "UPDATE artworks SET curator_steps = ? WHERE id = ?",
                (json.dumps(list(steps)), row["id"]),
            )
        return True

    def save_edit(self, artwork_id: str, edit: ArtworkEdit) -> ArtworkRecord | None:
        """Save what a user changed, and return the artwork, or None if unknown.

        The file may have changed since, so a former Artwork ID will do. What is kept for each snapshot is worked out again when it is next read.
        """
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = find_row(connection, artwork_id)
            if row is None:
                return None
            record = detailed_record(connection, row)
            record = apply_edit(record, spelled(connection, record, edit))
            add_to_lists(connection, record)
            _write(connection, record)
            tidy(connection, record.id)
            return _read(connection, record.id)

    def save_curation(
        self,
        artwork_id: str,
        curation: Curation,
        *,
        choices: Choices = EVERYTHING,
        publish: bool = True,
    ) -> ArtworkRecord | None:
        """Save what the Curator found, and return the artwork, or None if unknown.

        What the artwork is now decides, so values that a user filled in while the
        Curator was busy stay. Raises NotArtError for what is no art (any more).
        The work leaves the Curator's queue in the same transaction, so that it is
        never curated twice. Without publish, the snapshot stays until publish() is
        called, so that open walls follow many saves at a limited rate.
        """
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = find_row(connection, artwork_id)
            if row is None:
                return None
            earlier = earlier_status(connection, row["id"])
            before = detailed_record(connection, row)
            found = in_shown_names(connection, curation)
            record = apply_curation(
                before,
                with_known_artist(connection, found, before, choices),
                choices,
                earlier=earlier,
                switched_off=switched_off(connection),
            )
            update_record(connection, record)
            if publish:
                advance_snapshot(connection)
            leave_queue(connection, record.id)
            if row["id"] != artwork_id and record.curation_status == "unable-to-match":
                # The Curator saw the picture from before its file changed.
                add(connection, [record.id], "rest", None)
            for one in curation.suggestions:
                suggest_for_work(connection, one, record.id)
        return record

    def publish(self) -> None:
        """Publish what was saved without a new snapshot, as a new snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            advance_snapshot(connection)


def _read(connection: sqlite3.Connection, artwork_id: str) -> ArtworkRecord | None:
    """Return an artwork with everything that is stored about it, and its places."""
    return next(iter(read_artworks(connection, [artwork_id])), None)


def _write(connection: sqlite3.Connection, record: ArtworkRecord) -> None:
    """Store an artwork as it is now, in a new snapshot."""
    update_record(connection, record)
    advance_snapshot(connection)
