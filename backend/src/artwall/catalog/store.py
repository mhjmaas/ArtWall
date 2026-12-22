from __future__ import annotations

import json
import random
import sqlite3
from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path

from artwall.art_root.known_files import KnownFiles
from artwall.art_root.scanner import ImageFile
from artwall.art_root.stored_records import StoredRecords, is_settled
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.active_filters import NO_FILTERS, ActiveFilters, filter_condition
from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.codec import detail_from_row, record_from_row, update_row
from artwall.catalog.curation import Curation, apply_curation
from artwall.catalog.edit import ArtworkEdit, add_to_lists, apply_edit
from artwall.catalog.edit import spelled_as_listed as spelled
from artwall.catalog.emptying import empty_database
from artwall.catalog.file_names import FileNameStore, NamesToRead
from artwall.catalog.folder_mark_store import FolderMarkStore
from artwall.catalog.folder_marks import apply_folder_marks, follow_moved_folders
from artwall.catalog.grouped_wall import GroupedWalls
from artwall.catalog.grouping import REPEATING, Grouping
from artwall.catalog.lists.changes import following_lists
from artwall.catalog.lists.entries import add_names_of_artworks, switched_off
from artwall.catalog.lists.store import ListStore
from artwall.catalog.lists.suggestions import follow_new_ids, suggest_for_work
from artwall.catalog.matcher import CatalogMatcher
from artwall.catalog.missing import follow_missing, remove_missing
from artwall.catalog.options import FilterOptions, FilterOptionsReader
from artwall.catalog.queries import (
    select_orders,
    select_page,
    select_places,
    select_position,
    summarize_matches,
)
from artwall.catalog.queue.entries import (
    earlier_status,
    follow_scan,
    leave_queue,
    tidy,
)
from artwall.catalog.queue.store import CuratorQueueStore
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.schema import initialize_database
from artwall.catalog.sections import (
    EVERY_WORK,
    FolderSection,
    WallSection,
    WallSections,
    art_folders,
    folder_sections,
)
from artwall.catalog.snapshot import (
    CatalogCommit,
    NoArtFoundError,
    advance_snapshot,
    find_moves,
    last_commit,
    publish_staged_records,
    remember_former_ids,
    snapshot_version,
    stage_records,
)
from artwall.catalog.snapshot_cache import SnapshotCache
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
        self.lists = ListStore(data_dir, self.saved_searches)
        self.queue = CuratorQueueStore(data_dir, self.saved_searches)
        self._sections = SnapshotCache(folder_sections)
        self._grouped = GroupedWalls(self.saved_searches)
        self._filter_options = FilterOptionsReader(self.saved_searches, self._sections)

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
        """Return the cataloged Artwork ID of each scanned record, or None if new."""
        self.initialize()
        with self.connect() as connection:
            return CatalogMatcher(connection).plan(records)

    def replace_all(self, records: Sequence[ArtworkRecord]) -> None:
        """Atomically merge and replace the catalog snapshot.

        Artwork that is not among the records is missing from then on. No art at all
        more likely means that a drive is not connected than that every artwork was
        deleted, so then the wall stays as it was.
        """
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if not records and connection.execute("SELECT 1 FROM artworks").fetchone():
                raise NoArtFoundError
            matcher = CatalogMatcher(connection)
            previous_ids = matcher.plan(records)
            follow_lists = following_lists(connection)
            names = NamesToRead(connection, records)
            stage_records(
                connection,
                records,
                previous_ids,
                matcher.get,
                lambda new: follow_lists(names.fill_in(new)),
            )
            moves = find_moves(records, previous_ids, matcher.returned)
            follow_missing(connection, matcher.displaced)
            publish_staged_records(connection)
            names.follow_scan()
            follow_moved_folders(connection, moves)
            apply_folder_marks(connection)
            add_names_of_artworks(connection)
            new_ids = [record.id for record in records]
            follow_scan(connection, new_ids, previous_ids, matcher.returned)
            remember_former_ids(connection, records, previous_ids)
            follow_new_ids(connection)

    def remove_missing(self, count: int) -> None:
        """Forget all missing works for good, when there are this many. Raises
        OtherWorksMissingError."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            remove_missing(connection, count)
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
                "SELECT relative_path, file_size, modified_at, sha256 FROM artworks"
            )
            return KnownFiles((ImageFile(*file), sha256) for *file, sha256 in rows)

    def stored_records(self) -> StoredRecords:
        """Return what a scan can use of files that it does not read again."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            commit = last_commit(connection)
            rows = connection.execute(
                "SELECT id, sha256, relative_path, title, artist, year, width, height,"
                " orientation, format, file_size, modified_at FROM artworks"
            )
            return StoredRecords(
                (ArtworkRecord(**row) for row in rows),
                commit.committed_at if commit else None,
            )

    def vouches_for(self, record: ArtworkRecord) -> bool:
        """Tell whether a file that still looks like its record has its content."""
        commit = self.last_commit()
        return is_settled(record.modified_at, commit.committed_at if commit else None)

    def snapshot_page(
        self,
        limit: int,
        offset: int | None,
        filters: ActiveFilters = NO_FILTERS,
        after: str | None = None,
        grouping: Grouping = "folder",
    ) -> CatalogPage:
        """Return a page that starts at an offset, or after a given Artwork ID."""
        if after is not None and grouping in REPEATING:
            raise ValueError("A work can hang in several places here, so use an offset")
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            after_order = None
            if after is not None:
                after_order = self._order_of(connection, after)
                if after_order is None:
                    raise ValueError(
                        "The artwork to continue after is not in the catalog"
                    )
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
                        raise ValueError("The artwork to continue after does not match")
                    start = place + 1
                total, works = len(wall.orders), wall.works
                rows = select_places(connection, wall.orders[start : start + limit])
        return CatalogPage(
            records=[record_from_row(row) for row in rows],
            total=total,
            works=works,
            snapshot=snapshot,
        )

    def filter_options(self) -> FilterOptions:
        """Return every filter option of the current catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            return self._filter_options.read(connection)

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
                return WallSections(snapshot, wall.sections)
            matching = filter_condition(connection, filters, self.saved_searches)
            folders = (
                self._sections.read(connection)
                if matching == EVERY_WORK
                else folder_sections(connection, matching)
            )
            return WallSections(
                snapshot,
                [
                    WallSection(one["folder"], one["folder"], one["count"])
                    for one in folders
                ],
            )

    def art_folders(self) -> list[FolderSection]:
        """Return the folders that hold art, in catalog order, with their art."""
        self.initialize()
        with self.connect() as connection:
            return art_folders(connection)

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
            row = self._find(connection, artwork_id)
            snapshot = snapshot_version(connection)
            # Also for an artwork that is gone, so that wrong filters are refused.
            matching = filter_condition(connection, filters, self.saved_searches)
            if row is None:
                return ArtworkPlace(None, None, False, snapshot)
            order = row["catalog_order"]
            wall = self._grouped.read(connection, filters, grouping)
            if wall is None:
                place = first = select_position(connection, matching, order)
                if section not in (None, row["relative_path"].rpartition("/")[0]):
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
        return RandomChoice(record_from_row(row), position if place is None else place)

    @staticmethod
    def _find(connection: sqlite3.Connection, artwork_id: str) -> sqlite3.Row | None:
        """Find an artwork by its Artwork ID, or by one that it had before."""
        row: sqlite3.Row | None = connection.execute(
            """
            SELECT * FROM artworks WHERE id = coalesce(
                (SELECT artwork_id FROM former_ids WHERE former_id = ?), ?
            )
            """,
            (artwork_id, artwork_id),
        ).fetchone()
        return row

    def _order_of(self, connection: sqlite3.Connection, artwork_id: str) -> int | None:
        row = self._find(connection, artwork_id)
        return None if row is None else row["catalog_order"]

    def get(self, artwork_id: str) -> ArtworkRecord | None:
        """Return one artwork with everything that is stored about it."""
        self.initialize()
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM artworks WHERE id = ?", (artwork_id,)
            ).fetchone()
        return detail_from_row(row) if row is not None else None

    def find(self, artwork_id: str) -> ArtworkRecord | None:
        """Return one artwork like get, also by an Artwork ID that it had before."""
        self.initialize()
        with self.connect() as connection:
            row = self._find(connection, artwork_id)
        return detail_from_row(row) if row is not None else None

    def content_hashes(self) -> set[str]:
        """Return the content hash of every artwork, once for duplicates."""
        self.initialize()
        with self.connect() as connection:
            rows = connection.execute("SELECT DISTINCT sha256 FROM artworks")
            return {row["sha256"] for row in rows}

    def set_favorite(self, artwork_id: str, favorite: bool) -> ArtworkRecord | None:
        """Persist one artwork's favorite attribute and return the updated record."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE artworks SET favorite = ? WHERE id = ?",
                (favorite, artwork_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM artworks WHERE id = ?", (artwork_id,)
            ).fetchone()
        return detail_from_row(row) if row is not None else None

    def keep_curator_steps(self, artwork_id: str, steps: Sequence[str]) -> bool:
        """Keep what the Curator's latest task on an artwork did, in place of what
        an earlier one did. Return False for an artwork that is gone."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self._find(connection, artwork_id)
            if row is None:
                return False
            connection.execute(
                "UPDATE artworks SET curator_steps = ? WHERE id = ?",
                (json.dumps(list(steps)), row["id"]),
            )
        return True

    def save_edit(self, artwork_id: str, edit: ArtworkEdit) -> ArtworkRecord | None:
        """Save what a user changed, and return the artwork, or None if unknown.

        The file may have been renamed or changed since, so a former Artwork ID will
        do. What is kept for each snapshot is worked out again when it is next read.
        """
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self._find(connection, artwork_id)
            if row is None:
                return None
            record = detail_from_row(row)
            record = apply_edit(record, spelled(connection, record, edit))
            add_to_lists(connection, record)
            _write(connection, record)
            tidy(connection, record.id)
        return record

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
            row = self._find(connection, artwork_id)
            if row is None:
                return None
            earlier = earlier_status(connection, row["id"])
            record = apply_curation(
                detail_from_row(row),
                curation,
                choices,
                earlier=earlier,
                switched_off=switched_off(connection),
            )
            update_row(connection, record)
            if publish:
                advance_snapshot(connection)
            leave_queue(connection, record.id)
            for one in curation.suggestions:
                suggest_for_work(connection, one, record.id)
        return record

    def publish(self) -> None:
        """Publish what was saved without a new snapshot, as a new snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            advance_snapshot(connection)


def _write(connection: sqlite3.Connection, record: ArtworkRecord) -> None:
    """Store an artwork as it is now, in a new snapshot."""
    update_row(connection, record)
    advance_snapshot(connection)
