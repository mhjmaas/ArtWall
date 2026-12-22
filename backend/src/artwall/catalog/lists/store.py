"""Reading and changing the lists, in the catalog's database."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.changes import change_name
from artwall.catalog.lists.counts import count_names, count_searches
from artwall.catalog.lists.entries import (
    ListEntry,
    add_entry,
    add_starter_entries,
    describe_entry,
    find_entry,
    read_entries,
    switched_off,
)
from artwall.catalog.lists.proposal import (
    ChosenLists,
    Proposal,
    Replacement,
    dismiss_proposal,
    keep_proposal,
    plan_replacement,
    replace_lists,
    waiting_proposal,
)
from artwall.catalog.lists.suggestions import (
    ProposedLists,
    add_suggestion,
    dismiss_suggestion,
    waiting_suggestions,
)
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.core.database import connect_database

Lists = dict[ListName, list[ListEntry]]


class EntryExistsError(ValueError):
    """Raised for a name that a list has already, in some spelling."""

    def __init__(self, list_name: ListName, name: str) -> None:
        super().__init__(name)
        self.list_name = list_name
        self.name = name


class UnknownEntryError(LookupError):
    """Raised for a name that a list does not have."""


class NoProposalError(LookupError):
    """Raised when no proposal of the Curator waits for the user."""


class ListStore:
    """Keep the styles, tags, and collections in the same database as the catalog."""

    def __init__(self, data_dir: Path, saved_searches: SavedSearchStore) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._saved_searches = saved_searches
        # A pass over every artwork, which only a new snapshot changes.
        self._works = SnapshotCache(count_names)

    @contextmanager
    def _connect(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection

    def _read(self, connection: sqlite3.Connection) -> Lists:
        searches = count_searches(self._saved_searches.list_from(connection))
        return read_entries(connection, self._works.read(connection), searches)

    def lists(self) -> Lists:
        """Return every list with how many artworks and saved searches use each."""
        with self._connect() as connection:
            return self._read(connection)

    def switched_off(self) -> dict[ListName, set[str]]:
        """Return the keys of the names that the Curator may not use, by list."""
        with self._connect() as connection:
            return switched_off(connection)

    def spelling(self, list_name: ListName, name: str) -> str | None:
        """Return a name as the list spells it, or None if it is not there."""
        with self._connect() as connection:
            return find_entry(connection, list_name, name)

    def add(self, list_name: ListName, name: str) -> Lists:
        """Add a name of the user's to a list, also without any artwork."""
        with self._connect(write=True) as connection:
            if not add_entry(connection, list_name, name, by_user=True):
                listed = find_entry(connection, list_name, name)
                raise EntryExistsError(list_name, listed or name)
            # The edit form offers the lists with the options of the snapshot.
            advance_snapshot(connection)
            return self._read(connection)

    def describe(
        self,
        list_name: ListName,
        name: str,
        description: str | None = None,
        curator_may_use: bool | None = None,
    ) -> Lists:
        """Change what belongs in an entry, and whether the Curator may use it."""
        with self._connect(write=True) as connection:
            if not describe_entry(
                connection, list_name, name, description, curator_may_use
            ):
                raise UnknownEntryError(name)
            return self._read(connection)

    def rename(
        self, list_name: ListName, name: str, to: str, combine: bool = False
    ) -> Lists:
        """Rename an entry on every artwork and saved search. A name that the list
        has already combines the two, when asked to."""
        with self._connect(write=True) as connection:
            listed = find_entry(connection, list_name, name)
            if listed is None:
                raise UnknownEntryError(name)
            target = find_entry(connection, list_name, to)
            if target is not None and name_key(target) != name_key(listed):
                if not combine:
                    raise EntryExistsError(list_name, target)
                to = target
            change_name(connection, list_name, listed, to)
            advance_snapshot(connection)
            return self._read(connection)

    def remove(self, list_name: ListName, name: str) -> Lists:
        """Remove an entry, and take it off every artwork and saved search."""
        with self._connect(write=True) as connection:
            listed = find_entry(connection, list_name, name)
            if listed is None:
                raise UnknownEntryError(name)
            change_name(connection, list_name, listed, None)
            advance_snapshot(connection)
            return self._read(connection)

    def remove_unused(self, list_name: ListName) -> Lists:
        """Remove the entries of a list that no artwork has.

        Nothing else changes, so newly scanned files can bring them back.
        """
        with self._connect(write=True) as connection:
            used = self._works.read(connection)[list_name]
            connection.executemany(
                "DELETE FROM list_entries WHERE list_name = ? AND name_key = ?",
                [
                    (list_name, key)
                    for (key,) in connection.execute(
                        "SELECT name_key FROM list_entries WHERE list_name = ?",
                        (list_name,),
                    ).fetchall()
                    if not used[key]
                ],
            )
            advance_snapshot(connection)
            return self._read(connection)

    def bring_back_starter_entries(self) -> Lists:
        """Add the starter entries that are missing, and leave the others."""
        with self._connect(write=True) as connection:
            add_starter_entries(connection)
            advance_snapshot(connection)
            return self._read(connection)

    def keep_proposal(self, proposal: Proposal) -> int | None:
        """Keep what the Curator proposed until the user decides, and return None;
        or, after a user confirmed a proposal, the number of new suggestions."""
        with self._connect(write=True) as connection:
            return keep_proposal(connection, proposal)

    def add_suggestion(self, list_name: ListName, name: str) -> Lists:
        """Add one of the Curator's suggestions to its list."""
        with self._connect(write=True) as connection:
            if not add_suggestion(connection, list_name, name):
                raise UnknownEntryError(name)
            # The edit form offers the lists with the options of the snapshot.
            advance_snapshot(connection)
            return self._read(connection)

    def dismiss_suggestion(self, list_name: ListName, name: str) -> None:
        """Dismiss one of the Curator's suggestions, which it does not make again."""
        with self._connect(write=True) as connection:
            if not dismiss_suggestion(connection, list_name, name):
                raise UnknownEntryError(name)

    def suggestions(self) -> ProposedLists:
        """Return the Curator's suggestions that wait for the user."""
        with self._connect() as connection:
            return waiting_suggestions(connection)

    def dismiss_proposal(self) -> None:
        """Be done with the Curator's proposal, and leave the lists as they are."""
        with self._connect(write=True) as connection:
            dismiss_proposal(connection)

    def proposal(self) -> Proposal | None:
        """Return the proposal that waits for the user, if one does."""
        with self._connect() as connection:
            return waiting_proposal(connection)

    def _plan(self, connection: sqlite3.Connection, chosen: ChosenLists) -> Replacement:
        searches = count_searches(self._saved_searches.list_from(connection))
        return plan_replacement(
            connection, chosen, self._works.read(connection), searches
        )

    def replacement(self, chosen: ChosenLists) -> Replacement:
        """Return what confirming the Curator's proposal would change."""
        with self._connect() as connection:
            return self._plan(connection, chosen)

    def confirm(self, chosen: ChosenLists) -> Lists:
        """Replace the lists with what the user chose of the Curator's proposal."""
        with self._connect(write=True) as connection:
            if waiting_proposal(connection) is None:
                raise NoProposalError
            replace_lists(connection, self._plan(connection, chosen))
            advance_snapshot(connection)
            return self._read(connection)
