"""The names that the Curator translates for orders, in the catalog's database: what they
lack when they have their turn, and keeping what came of it."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Sequence
from pathlib import Path

from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.schema import open_catalog
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.translating.again import note_entries_made, parts_of_entries
from artwall.catalog.translating.gained import entries_gained, names_gained
from artwall.catalog.translating.names import queue as names_queue
from artwall.catalog.translating.names.keeping import keep_given_names
from artwall.catalog.translating.names.lacking import (
    of_entries,
    of_proposed,
    texts_lacking,
)
from artwall.catalog.translating.names.named import (
    EntryKey,
    GivenName,
    LackingName,
    ListedKey,
    ProposedKey,
)
from artwall.catalog.translating.names.proposed import (
    hides_proposed,
    keep_proposed,
    proposed_lacking,
)
from artwall.catalog.translating.names.queue import TranslatingNames


class NamesInOrders:
    """Reads and keeps the names of artists, styles, tags, and collections, and those
    that the Curator proposes."""

    def __init__(self, data_dir: Path, hidden: SnapshotCache[HiddenNames]) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._hidden = hidden

    def lacking(self, language: str, keys: Collection[EntryKey]) -> list[LackingName]:
        """Return what these lack in a language now, without what the Curator may not
        hear of. An artist about whom a source did not answer is left to the works,
        which ask it once more."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            entries = [one.entry_id for one in keys if isinstance(one, ListedKey)]
            silent = _artists_without_answer(connection, language, entries)
            asked = [one for one in entries if one not in silent]
            again = parts_of_entries(connection, language, asked)
            found = texts_lacking(connection, language, asked, again=again)
            if len(entries) < len(keys):
                hidden = self._hidden.read(connection)
                proposed = proposed_lacking(connection, language, hidden)
                found += [one for one in proposed if one.key in keys]
            return found

    def hides(self, told: dict[ProposedKey, frozenset[str]]) -> bool:
        """Tell whether the Curator may not hear any more of what it was told of its own
        suggestions."""
        if not told:
            return False
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            return hides_proposed(connection, told, self._hidden.read(connection))

    def keep(
        self,
        names: TranslatingNames,
        given: Sequence[GivenName],
        left: Sequence[EntryKey],
    ) -> bool:
        """Keep what the Curator made of names, and count a failed try of those that it
        left. All of it is one transaction, so that nothing is asked for again. Return
        whether anything changed."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            changed = _keep(connection, names, given)
            names_queue.settle_names(connection, names, left)
            return changed

    def keep_and_release(
        self,
        names: TranslatingNames,
        given: Sequence[GivenName],
        *,
        put_off: bool = False,
    ) -> bool:
        """Keep the same, and let all of the names wait again without a failed try. Put
        off, they go after the others. Return whether anything changed."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            changed = _keep(connection, names, given)
            names_queue.release_names(connection, names, put_off=put_off)
            return changed


def _keep(
    connection: sqlite3.Connection, names: TranslatingNames, given: Sequence[GivenName]
) -> bool:
    language, entries, proposed = names.language, of_entries(given), of_proposed(given)
    kept = keep_given_names(connection, language, entries)
    has_proposed = keep_proposed(connection, language, proposed)
    note_entries_made(connection, language, kept.made)
    if kept.made or has_proposed:
        named = [one for one, parts in kept.made.items() if "name" in parts]
        entries_gained(connection, named, language)
        names_gained(connection, (one.of.key for one in given), language)
    return kept.changed or has_proposed


def _artists_without_answer(
    connection: sqlite3.Connection, language: str, entry_ids: Sequence[int]
) -> set[int]:
    return {
        artist_id
        for (artist_id,) in connection.execute(
            "SELECT DISTINCT artist_id FROM names_unanswered JOIN artworks"
            " ON number = work WHERE language = ? AND NOT asked_again"
            " AND artist_id IN (SELECT value FROM json_each(?))",
            (language, json.dumps(list(entry_ids))),
        )
    }
