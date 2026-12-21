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
from artwall.catalog.folder_mark_store import FolderMarkStore
from artwall.catalog.folder_marks import apply_folder_marks, follow_moved_folders
from artwall.catalog.lists.changes import following_lists
from artwall.catalog.lists.entries import add_names_from_files, switched_off
from artwall.catalog.lists.store import ListStore
from artwall.catalog.lists.suggestions import suggest_for_work
from artwall.catalog.matcher import CatalogMatcher
from artwall.catalog.options import FilterOptions, FilterOptionsReader
from artwall.catalog.queries import (
    select_orders,
    select_page,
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
    FolderSection,
    FolderSections,
    art_folders,
    folder_sections,
)
from artwall.catalog.snapshot import (
    CatalogCommit,
    NoArtFoundError,
    advance_snapshot,
    last_commit,
    moved_paths,
    publish_staged_records,
    remember_former_ids,
    snapshot_version,
    stage_records,
)
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.core.database import connect_database


@dataclass(frozen=True)
class CatalogPage:
    """One bounded page of the Active result set, and the size of the whole set."""

    records: list[ArtworkRecord]
    total: int
    snapshot: int


@dataclass(frozen=True)
class RandomChoice:
    """An artwork chosen from the Active result set, and its position there."""

    record: ArtworkRecord
    position: int


@dataclass(frozen=True)
class ArtworkPlace:
    """Where an artwork is in the Active result set of a catalog snapshot."""

    # Its present Artwork ID, or None when it is gone.
    id: str | None
    # None when it does not match.
    position: int | None
    snapshot: int


class Catalog:
    """A small SQLite catalog with atomic snapshot replacement."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self.saved_searches = SavedSearchStore(data_dir)
        self.folder_marks = FolderMarkStore(data_dir)
        self.lists = ListStore(data_dir, self.saved_searches)
        self.queue = CuratorQueueStore(data_dir, self.saved_searches)
        self._sections = SnapshotCache(folder_sections)
        self._filter_options = FilterOptionsReader(self.saved_searches, self._sections)

    def connect(self) -> AbstractContextManager[sqlite3.Connection]:
        """Open a transactional connection to the catalog database."""
        return connect_database(self.data_dir, self.db_path)

    def initialize(self) -> None:
        """Create the catalog when it is missing, or refuse one of another version."""
        initialize_database(self.data_dir, self.db_path)

    def match(self, records: Sequence[ArtworkRecord]) -> list[str | None]:
        """Return the cataloged Artwork ID of each scanned record, or None if new."""
        self.initialize()
        with self.connect() as connection:
            return CatalogMatcher(connection).plan(records)

    def replace_all(self, records: Sequence[ArtworkRecord]) -> None:
        """Atomically merge and replace the catalog snapshot.

        No art at all more likely means that a drive is not connected than that
        every artwork was deleted, so then the Favorites and edits stay.
        """
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if not records and connection.execute("SELECT 1 FROM artworks").fetchone():
                raise NoArtFoundError
            matcher = CatalogMatcher(connection)
            previous_ids = matcher.plan(records)
            follow = following_lists(connection)
            stage_records(connection, records, previous_ids, matcher.get, follow)
            moves = moved_paths(connection, records, previous_ids)
            publish_staged_records(connection)
            follow_moved_folders(connection, moves)
            apply_folder_marks(connection)
            add_names_from_files(connection)
            follow_scan(connection, [record.id for record in records], previous_ids)
            remember_former_ids(connection, records, previous_ids)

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
    ) -> CatalogPage:
        """Return a page that starts at an offset, or after a given Artwork ID."""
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
            matching = filter_condition(connection, filters, self.saved_searches)
            total = summarize_matches(connection, matching).count
            rows = select_page(connection, matching, limit, offset or 0, after_order)
            snapshot = snapshot_version(connection)
        return CatalogPage(
            records=[record_from_row(row) for row in rows],
            total=total,
            snapshot=snapshot,
        )

    def filter_options(self) -> FilterOptions:
        """Return every filter option of the current catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            return self._filter_options.read(connection)

    def sections(self) -> FolderSections:
        """Return the folder sections of the current catalog snapshot."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            return FolderSections(
                snapshot=snapshot_version(connection),
                sections=self._sections.read(connection),
            )

    def art_folders(self) -> list[FolderSection]:
        """Return the folders that hold art, in catalog order, with their art."""
        self.initialize()
        with self.connect() as connection:
            return art_folders(connection)

    def place_of(self, artwork_id: str, filters: ActiveFilters) -> ArtworkPlace:
        """Find an artwork in the Active result set, also by a former ID."""
        self.initialize()
        with self.connect() as connection:
            connection.execute("BEGIN")
            matching = filter_condition(connection, filters, self.saved_searches)
            row = self._find(connection, artwork_id)
            snapshot = snapshot_version(connection)
            if row is None:
                return ArtworkPlace(None, None, snapshot)
            position = select_position(connection, matching, row["catalog_order"])
            return ArtworkPlace(row["id"], position, snapshot)

    def choose_random(
        self, filters: ActiveFilters, left_out: str | None = None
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
        return RandomChoice(record_from_row(row), position)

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
