"""Counting what all works and names lack in a language, which goes through all of them,
so only once for as long as nothing changes."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from dataclasses import replace

from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.texts.language import has_switched
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.lacking import Lacking, count_lacking
from artwall.catalog.translating.making_again import has_any_to_make_again
from artwall.catalog.translating.names.of_works import names_of_all


class LackingCounter:
    """Keeps the latest count."""

    def __init__(
        self, hidden: SnapshotCache[HiddenNames], list_changes: Callable[[], int]
    ) -> None:
        self._hidden = hidden
        # What changes in the lists without a new snapshot, such as a sentence.
        self._list_changes = list_changes
        self._lock = threading.Lock()
        self._counted: tuple[object, Lacking] | None = None
        self._changes = 0

    def count_again(self) -> None:
        """Forget the count, because an order started or ended. That changes what can be
        asked without a new snapshot. What it finds counts once that is published."""
        self._changes += 1

    def count(
        self,
        connection: sqlite3.Connection,
        language: str,
        can_ask: CanAsk,
        *,
        waits: bool,
    ) -> Lacking:
        """Return what is lacking. Waits tells whether any work waits for the language
        by itself: once none does any more, it is counted anew. Who asks while somebody
        counts waits for that."""
        with self._lock:
            of = (
                snapshot_version(connection),
                self._changes,
                self._list_changes(),
                language,
                can_ask,
                waits,
            )
            if self._counted is None or self._counted[0] != of:
                self._counted = of, self._of_all(connection, language, can_ask)
            return self._counted[1]

    def _of_all(
        self, connection: sqlite3.Connection, language: str, can_ask: CanAsk
    ) -> Lacking:
        works = count_lacking(connection, language, can_ask)
        # An artist without a name counts with the works.
        names = [
            one
            for one in names_of_all(connection, language, self._hidden)
            if one.kind != "artist"
        ]
        lacking = replace(works, names=len(names))
        if lacking.is_nothing and has_switched(connection):
            again = has_any_to_make_again(connection, language)
            lacking = replace(lacking, can_make_again=again)
        return lacking
