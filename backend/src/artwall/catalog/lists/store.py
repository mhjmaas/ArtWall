"""Reading and changing the lists, in the catalog's database."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path

from artwall.artworks.origins import USER
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.artworks.texts import text_to_show
from artwall.catalog.lists.changes import combine_entries, remove_entry, rename_entry
from artwall.catalog.lists.counts import count_searches, count_works
from artwall.catalog.lists.entries import (
    add_entry,
    describe_entry,
    entry_names,
    entry_with_id,
    find_entry,
    switched_off,
)
from artwall.catalog.lists.exceptions import (
    EntryExistsError,
    NoProposalError,
    UnknownEntryError,
)
from artwall.catalog.lists.ids import Entry, find_named, find_shown, forget_unlisted
from artwall.catalog.lists.proposing.proposal import (
    Proposal,
    dismiss_proposal,
    keep_proposal,
    waiting_proposal,
)
from artwall.catalog.lists.proposing.replacing import (
    ChosenLists,
    Replacement,
    plan_replacement,
    replace_lists,
)
from artwall.catalog.lists.proposing.suggested_before import (
    SuggestedBefore,
    suggested_before,
)
from artwall.catalog.lists.proposing.suggestions import (
    ShownSuggestions,
    add_suggestion,
    dismiss_suggestion,
    shown_suggestions,
)
from artwall.catalog.lists.same_names import keep_apart
from artwall.catalog.lists.shown import ListEntry, read_entries, read_in
from artwall.catalog.lists.spelling import shown_names
from artwall.catalog.lists.starters import add_starter_entries
from artwall.catalog.lists.texts import read_texts
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.texts.language import shown_language
from artwall.core.database import connect_database

Lists = dict[ListName, list[ListEntry]]


class ListStore:
    """Keep the styles, tags, and collections in the same database as the catalog."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        # A pass over all that artworks have, which only a new snapshot changes.
        self._works = SnapshotCache(count_works)
        # Goes up with every write, for what is worked out from the lists and does not
        # follow a snapshot: open walls need not hear of a sentence.
        self.changes = 0

    @contextmanager
    def _connect(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
        self.changes += write

    def _read(self, connection: sqlite3.Connection) -> Lists:
        return read_entries(
            connection, self._works.read(connection), count_searches(connection)
        )

    def lists(self) -> Lists:
        """Return every list with how many artworks and saved searches use each."""
        with self._connect() as connection:
            return self._read(connection)

    def for_curator(self, language: str) -> Lists:
        """Return the lists as the Curator reads them when it writes in a language,
        whichever one the lists show."""
        with self._connect() as connection:
            return read_in(connection, self._read(connection), language)

    def language(self) -> str:
        """Return the code of the language that the lists show their names in."""
        with self._connect() as connection:
            return shown_language(connection)

    def switched_off(self) -> dict[ListName, set[str]]:
        """Return the keys of the names that the Curator may not use, by list."""
        with self._connect() as connection:
            return switched_off(connection)

    def spelling(self, list_name: ListName, name: str) -> str | None:
        """Return the name that the entry shows which a name means in any language, or
        None if it is not there."""
        with self._connect() as connection:
            found = find_entry(connection, list_name, name)
            return None if found is None else found.name

    def spellings(self, list_name: ListName, names: Iterable[str]) -> dict[str, str]:
        """Return the same for several names, where one that is not there stays as it
        is."""
        with self._connect() as connection:
            return shown_names(connection, list_name, names)

    def add(self, list_name: ListName, name: str) -> Lists:
        """Add a name of the user's to a list, also without any artwork."""
        with self._connect(write=True) as connection:
            if not add_entry(
                connection,
                list_name,
                name,
                language=shown_language(connection),
                origin=USER,
                by_user=True,
                beside_hidden=True,
            ):
                listed = find_shown(connection, list_name, name)
                raise EntryExistsError(list_name, listed.name if listed else name)
            # The edit form offers the lists with the options of the snapshot.
            advance_snapshot(connection)
            return self._read(connection)

    def describe(
        self,
        list_name: ListName,
        entry_id: int,
        description: str | None = None,
        curator_may_use: bool | None = None,
        language: str | None = None,
    ) -> Lists:
        """Change what belongs in an entry, and whether the Curator may use it. The
        language is that of the page where it was typed, or else the chosen one."""
        with self._connect(write=True) as connection:
            entry = _entry(connection, list_name, entry_id)
            describe_entry(connection, entry, description, curator_may_use, language)
            return self._read(connection)

    def rename(
        self,
        list_name: ListName,
        entry_id: int,
        to: str,
        language: str | None = None,
    ) -> Lists:
        """Rename an entry, which every artwork and saved search with it follows. The
        language is as in describe. Raises EntryExistsError for a name that another
        entry shows."""
        with self._connect(write=True) as connection:
            entry = _entry(connection, list_name, entry_id)
            language = language or shown_language(connection)
            own = read_texts(connection, [entry_id])[entry_id].names
            # Its own name can be spelled anew, also beside another entry of that name.
            if name_key(to) != name_key(text_to_show(own, language)):
                other = find_named(connection, list_name, to, language)
                if other is not None:
                    raise EntryExistsError(list_name, other.name)
            rename_entry(connection, list_name, entry, to, language)
            advance_snapshot(connection)
            return self._read(connection)

    def combine(self, list_name: ListName, entry_id: int, into: int) -> Lists:
        """Let an entry go on as another one, for every artwork and saved search."""
        with self._connect(write=True) as connection:
            entry = _entry(connection, list_name, entry_id)
            target = _entry(connection, list_name, into)
            combine_entries(connection, list_name, entry, target)
            advance_snapshot(connection)
            return self._read(connection)

    def keep_both(self, list_name: ListName, one: int, other: int) -> Lists:
        """Never suggest again to combine two entries that show the same name."""
        with self._connect(write=True) as connection:
            for entry_id in (one, other):
                _entry(connection, list_name, entry_id)
            keep_apart(connection, one, other)
            return self._read(connection)

    def remove(self, list_name: ListName, entry_id: int) -> Lists:
        """Remove an entry, and take it off every artwork and saved search."""
        with self._connect(write=True) as connection:
            entry = _entry(connection, list_name, entry_id)
            remove_entry(connection, list_name, entry)
            advance_snapshot(connection)
            return self._read(connection)

    def remove_unused(self, list_name: ListName) -> Lists:
        """Remove the entries of a list that no artwork has.

        Nothing else changes, so newly scanned files can bring them back.
        """
        with self._connect(write=True) as connection:
            used = self._works.read(connection)
            connection.executemany(
                "UPDATE list_entries SET listed = 0 WHERE id = ?",
                [
                    (entry_id,)
                    for entry_id in entry_names(connection, list_name)
                    if not used[entry_id]
                ],
            )
            forget_unlisted(connection)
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

    def suggestions(self) -> ShownSuggestions:
        """Return the Curator's suggestions that wait for the user, as they show, each
        with the name that it had first."""
        with self._connect() as connection:
            return shown_suggestions(connection, shown_language(connection))

    def suggested_before(self, language: str) -> SuggestedBefore:
        """Return what the Curator has to know that it suggested before, when it writes
        in this language."""
        with self._connect() as connection:
            return suggested_before(connection, language)

    def dismiss_proposal(self) -> None:
        """Be done with the Curator's proposal, and leave the lists as they are."""
        with self._connect(write=True) as connection:
            dismiss_proposal(connection)

    def proposal(self) -> Proposal | None:
        """Return the proposal that waits for the user, if one does, as it shows."""
        with self._connect() as connection:
            waiting = waiting_proposal(connection)
            return waiting and waiting.shown_in(shown_language(connection))

    def _plan(
        self, connection: sqlite3.Connection, chosen: ChosenLists, page: str | None
    ) -> Replacement:
        return plan_replacement(
            connection,
            chosen,
            self._works.read(connection),
            count_searches(connection),
            page,
        )

    def replacement(self, chosen: ChosenLists, page: str | None = None) -> Replacement:
        """Return what confirming the proposal would change. Page is the language in
        which the user saw it, or else that in which it was made."""
        with self._connect() as connection:
            return self._plan(connection, chosen, page)

    def confirm(self, chosen: ChosenLists, page: str | None = None) -> Lists:
        """Replace the lists with what the user chose of the Curator's proposal."""
        with self._connect(write=True) as connection:
            if waiting_proposal(connection) is None:
                raise NoProposalError
            replace_lists(connection, self._plan(connection, chosen, page))
            advance_snapshot(connection)
            return self._read(connection)


def _entry(connection: sqlite3.Connection, list_name: ListName, entry_id: int) -> Entry:
    """Return the entry of a list with this ID. Raises UnknownEntryError."""
    found = entry_with_id(connection, list_name, entry_id)
    if found is None:
        raise UnknownEntryError(entry_id)
    return found
