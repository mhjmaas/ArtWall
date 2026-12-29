"""Reading and changing the Curator's queue, in the catalog's database."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Collection, Hashable, Sequence
from contextlib import AbstractContextManager
from pathlib import Path

from artwall.catalog.filters.active import ActiveFilters, filter_condition
from artwall.catalog.queue import entries, giving_up, taking
from artwall.catalog.queue.entries import Queued
from artwall.catalog.queue.places import Place
from artwall.catalog.queue.progress import QueueProgress, read_progress
from artwall.catalog.queue.selection import (
    Selection,
    art_from_each_folder,
    count_selection,
    selected_art,
)
from artwall.catalog.queue.taking import Taken
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.saving.choices import Choices
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.translating.names.queue import (
    TranslatingNames,
    any_waits,
    release_all_names,
    release_names,
)
from artwall.catalog.translating.queue import (
    Translating,
    release,
    release_all,
    waits,
)
from artwall.catalog.translating.untranslated import UntranslatedReader
from artwall.core.codes import ToldCode
from artwall.core.database import change_mark, connect_database


class CuratorQueueStore:
    """Keep the works that wait for the Curator in the same SQLite database as the
    catalog, so that they survive restarts and follow scans in one transaction."""

    def __init__(
        self,
        data_dir: Path,
        saved_searches: SavedSearchStore,
        untranslated: UntranslatedReader,
    ) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._saved_searches = saved_searches
        self._untranslated = untranslated
        self._lock = threading.Lock()
        self._counted: tuple[object, QueueProgress] | None = None

    def _connect(self) -> AbstractContextManager[sqlite3.Connection]:
        initialize_database(self.data_dir, self.db_path)
        return connect_database(self.data_dir, self.db_path)

    def start_run(self) -> int:
        """Start the first run: queue all art that is not curated, and from now on
        new art that a scan finds. Return how many works were added."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("UPDATE curator_run SET started = 1")
            added = entries.add_not_curated(connection)
            advance_snapshot(connection)
        return added

    def start_without_art(self) -> None:
        """Count the first run as started while there is no art to curate, so that the
        first work of art joins the queue by itself. With art, nothing changes: only
        the user starts that."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "UPDATE curator_run SET started = 1"
                " WHERE NOT EXISTS (SELECT 1 FROM artworks WHERE kind = 'art')"
            )

    def take(
        self,
        most: int,
        leave_out: Collection[str] = (),
        running: Collection[str] = (),
    ) -> list[Taken]:
        """Return the next works to curate or to translate, at most this many and
        without some that wait for something else, or that the Curator is still at, and
        keep them busy until they are done or released."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            return taking.take(connection, most, leave_out, running)

    def still_waiting(self, artwork_ids: Collection[str]) -> set[str]:
        """Return those of the works that are in the queue."""
        with self._connect() as connection:
            return entries.still_waiting(connection, artwork_ids)

    def those_waiting(self, things: Collection[Hashable]) -> set[Hashable]:
        """Return those that wait still: works to curate, by their Artwork IDs, works to
        translate, and names of which any waits."""
        with self._connect() as connection:
            connection.execute("BEGIN")
            to_curate = [one for one in things if isinstance(one, str)]
            found: set[Hashable] = {*entries.still_waiting(connection, to_curate)}
            for one in things:
                if isinstance(one, Translating):
                    is_there = waits(connection, one.work, one.language)
                else:
                    is_there = isinstance(one, TranslatingNames) and any_waits(
                        connection, one
                    )
                if is_there:
                    found.add(one)
            return found

    def add(
        self,
        artwork_ids: Sequence[str],
        place: Place,
        choices: Choices | None = None,
    ) -> int:
        """Queue works of art at a place in the queue, with what the Curator is to
        look at, or everything. Return how many of them are art, and wait now."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            count = entries.add(connection, artwork_ids, place, choices)
            advance_snapshot(connection)
        return count

    def add_from_each_folder(self, most: int) -> list[str]:
        """Queue art that is not curated from as many folders as there are, at most
        this many works, before the rest, as for works that a user chose. Return
        their IDs."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            chosen = art_from_each_folder(connection, most)
            entries.add(connection, chosen, "chosen", None)
            advance_snapshot(connection)
        return chosen

    def selection(self, filters: ActiveFilters) -> Selection:
        """Count the works that the search and filters choose, and of them, the
        art, and the art that the user checked."""
        with self._connect() as connection:
            connection.execute("BEGIN")
            matching = filter_condition(connection, filters, self._saved_searches)
            return count_selection(connection, matching)

    def add_selection(
        self, filters: ActiveFilters, choices: Choices, *, checked: bool
    ) -> int:
        """Queue the art that the search and filters choose now, after the works to
        curate again, with what the Curator is to look at. Art that the user checked
        is left out, unless asked. Return how many works wait now."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            matching = filter_condition(connection, filters, self._saved_searches)
            chosen = selected_art(connection, matching, checked=checked)
            count = entries.add(connection, chosen, "chosen", choices)
            advance_snapshot(connection)
        return count

    def release(self, artwork_id: str) -> None:
        """Let a busy work wait again, as it was, such as when the model did not
        answer."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            entries.release(connection, artwork_id)

    def release_these(self, taken: Sequence[Taken]) -> None:
        """Let works that were just taken wait again, as they were."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            for work in taken:
                if isinstance(work, Queued):
                    entries.release(connection, work.artwork_id)
                elif isinstance(work, TranslatingNames):
                    release_names(connection, work)
                else:
                    release(connection, work)

    def failed(self, artwork_id: str, reason: ToldCode) -> bool:
        """Count a failed try of a busy work. After three, it is Unable to match,
        with the reason below its notes. Return whether it gave up."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            gave_up = giving_up.fail(connection, artwork_id, reason)
            if gave_up:
                advance_snapshot(connection)
        return gave_up

    def release_all(self) -> None:
        """Let every busy work wait again, as Artwall starts: nothing is busy then."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("UPDATE curator_queue SET busy = 0 WHERE busy = 1")
            release_all(connection)
            release_all_names(connection)

    def add_more(self) -> int:
        """Queue the art that is not curated and waits for nothing, such as works
        marked as art after the first run started. Return how many."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            added = entries.add_not_curated(connection)
            advance_snapshot(connection)
        return added

    def progress(self, leave_out: Collection[str] = ()) -> QueueProgress:
        """Return the works of art by status, and how the queue runs, while some of the
        works wait for something else. That goes through all works, and is asked for
        every few seconds, so it is only counted again once anything was written."""
        with self._lock:
            # Before counting: what is written meanwhile is counted the next time.
            of = change_mark(self.db_path), frozenset(leave_out)
            if of[0] is None or self._counted is None or self._counted[0] != of:
                with self._connect() as connection:
                    connection.execute("BEGIN")
                    untranslated = self._untranslated.read(connection)
                    progress = read_progress(connection, untranslated, leave_out)
                self._counted = of, progress
            return self._counted[1]

    def set_paused(self, paused: bool) -> None:
        """Pause the queue, or let it go on, also after a restart."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("UPDATE curator_run SET paused = ?", (paused,))

    def leave(self, artwork_id: str) -> None:
        """Take a work out of the queue, such as one that is gone."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            entries.leave_queue(connection, artwork_id)
            entries.tidy(connection)
