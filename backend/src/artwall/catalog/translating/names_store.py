"""The names that the Curator translates for orders, in the catalog's database: what they
lack when they have their turn, and keeping what came of it."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.translating import names_queue
from artwall.catalog.translating.names import (
    EntryKey,
    GivenName,
    LackingName,
    ProposedKey,
    entries_known,
    keep_given_names,
    texts_lacking,
)
from artwall.catalog.translating.names_queue import TranslatingNames
from artwall.catalog.translating.proposed import (
    hides_proposed,
    keep_proposed,
    proposed_lacking,
)
from artwall.core.database import connect_database


class NamesInOrders:
    """Reads and keeps the names of artists, styles, tags, and collections, and those
    that the Curator proposes."""

    def __init__(self, data_dir: Path, hidden: SnapshotCache[HiddenNames]) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._hidden = hidden

    @contextmanager
    def _open(self, begin: str = "BEGIN IMMEDIATE") -> Iterator[sqlite3.Connection]:
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute(begin)
            yield connection

    def lacking(self, language: str, keys: Collection[EntryKey]) -> list[LackingName]:
        """Return what these lack in a language now, without what the Curator may not
        hear of. An artist about whom a source did not answer is left to the works,
        which ask it once more."""
        with self._open("BEGIN") as connection:
            entries = [one for one in keys if isinstance(one, int)]
            silent = _artists_without_answer(connection, language, entries)
            known = entries_known(connection, entries) - silent
            found = texts_lacking(
                connection, language, [one for one in entries if one in known]
            )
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
        with self._open("BEGIN") as connection:
            return hides_proposed(connection, told, self._hidden.read(connection))

    def keep(
        self,
        names: TranslatingNames,
        given: Sequence[GivenName],
        left: Sequence[EntryKey] | None,
        *,
        put_off: bool = False,
    ) -> bool:
        """Keep what the Curator made of names, and count a failed try of those that it
        left. Without left, all of them wait on, or go after the others when put off.
        All of it is one transaction, so that nothing is asked for again. Return whether
        anything changed."""
        with self._open() as connection:
            entries = [one for one in given if isinstance(one.of.key, int)]
            proposed = [one for one in given if not isinstance(one.of.key, int)]
            changed = keep_given_names(connection, names.language, entries)
            changed |= keep_proposed(connection, names.language, proposed)
            if left is None:
                names_queue.release_names(connection, names, put_off=put_off)
            else:
                names_queue.settle_names(connection, names, left)
            return changed


def _artists_without_answer(
    connection: sqlite3.Connection, language: str, entry_ids: Sequence[int]
) -> set[int]:
    return {
        artist_id
        for (artist_id,) in connection.execute(
            "SELECT DISTINCT artist_id FROM names_unanswered JOIN artworks"
            " ON number = work WHERE language = ?"
            " AND artist_id IN (SELECT value FROM json_each(?))",
            (language, json.dumps(list(entry_ids))),
        )
    }
