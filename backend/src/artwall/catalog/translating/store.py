"""The orders for translations in the catalog's database."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from artwall.catalog.filters.active import ActiveFilters, filter_condition
from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.schema import open_catalog
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.texts.language import has_switched, shown_language
from artwall.catalog.translating import orders, turns
from artwall.catalog.translating.by_curator import CuratorsTranslations
from artwall.catalog.translating.by_itself import ByItself, read_by_itself
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.lacking import (
    CAN_BE_TRANSLATED,
    Among,
    Lacking,
    count_lacking,
    count_works_lacking,
)
from artwall.catalog.translating.making_again import has_any_to_make_again
from artwall.catalog.translating.names.named import LackingName
from artwall.catalog.translating.names.of_works import among_with_names, names_of_all
from artwall.catalog.translating.names.store import NamesInOrders
from artwall.catalog.translating.orders import Order, is_only_fetched
from artwall.catalog.translating.queue import CURATORS_STEP
from artwall.catalog.translating.saving import (
    FoundArtist,
    FoundNames,
    SavedNames,
    save_found_artist,
    save_found_names,
)
from artwall.catalog.translating.turns import Turn
from artwall.catalog.translating.untranslated import (
    unanswered_works,
    untranslated_names,
    untranslated_works,
)

RetryWhat = Literal["failed", "names", "unanswered"]
"""What did not work: works or names that could not be translated, or works for which a
source did not answer."""


@dataclass(frozen=True)
class Translations:
    """What is lacking in the language of Artwall, and which orders are not done."""

    language: str
    orders: tuple[Order, ...]
    has_switched: bool
    is_only_fetched: bool
    """The sources were asked for all works, and the Curator did not translate the rest
    since."""
    lacking: Lacking | None
    """None while an order for this language is not done, because then it changes all
    the time, and counting goes through all works."""
    by_itself: ByItself
    """What waits without an order, after another match."""


class TranslationStore:
    """Keeps the orders beside the works, so that they survive restarts."""

    def __init__(
        self,
        data_dir: Path,
        saved_searches: SavedSearchStore,
        hidden: SnapshotCache[HiddenNames],
        list_changes: Callable[[], int],
    ) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self.by_curator = CuratorsTranslations(data_dir)
        self.names = NamesInOrders(data_dir, hidden)
        self._saved_searches = saved_searches
        self._hidden = hidden
        # What changes in the lists without a new snapshot, such as a sentence.
        self._list_changes = list_changes
        self._lock = threading.Lock()
        self._counted: tuple[object, Lacking] | None = None
        # Goes up once an order starts or ends, which changes what can be asked without
        # a new snapshot. What it finds counts once that is published.
        self._changes = 0

    def _reading(self) -> AbstractContextManager[sqlite3.Connection]:
        return open_catalog(self.data_dir, self.db_path, "BEGIN")

    def _writing(self) -> AbstractContextManager[sqlite3.Connection]:
        return open_catalog(self.data_dir, self.db_path)

    def read(self, can_ask: CanAsk) -> Translations:
        """Return what is lacking and what is ordered. The works are only counted again
        after something changed."""
        with self._reading() as connection:
            language = shown_language(connection)
            waiting = tuple(orders.read_orders(connection, can_ask))
            is_ordered = any(one.language == language for one in waiting)
            by_itself = read_by_itself(connection)
            lacking = None
            if not is_ordered:
                waits = language in by_itself.by_language
                lacking = self._count(connection, language, can_ask, waits=waits)
            return Translations(
                language,
                waiting,
                has_switched(connection),
                is_only_fetched(connection, language),
                lacking,
                by_itself,
            )

    def _count(
        self,
        connection: sqlite3.Connection,
        language: str,
        can_ask: CanAsk,
        *,
        waits: bool,
    ) -> Lacking:
        """Count what is lacking, once for each snapshot, and once more when no work
        waits for the language by itself any more. Who asks while somebody counts waits
        for that."""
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
                self._counted = of, lacking
            return self._counted[1]

    def order(self, language: str, can_ask: CanAsk) -> None:
        """Order what the works lack in a language, as far as sources can tell."""
        with self._writing() as connection:
            orders.order(connection, language, can_ask)
        self._changes += 1

    def order_from_curator(
        self, language: str, can_ask: CanAsk, *, again: bool = False
    ) -> bool:
        """Have the Curator translate all that lacks something in a language: the works,
        and the artists, the lists, and what it proposes for those. Again tells to make
        again what it translated before as well. Return whether there is a new snapshot
        for that."""
        with self._writing() as connection:
            names = names_of_all(connection, language, self._hidden)
            has_new = orders.order_from_curator(
                connection, language, can_ask, names, again=again
            )
        self._changes += 1
        return has_new

    def retry(
        self, language: str, what: RetryWhat, source: str | None, can_ask: CanAsk
    ) -> tuple[int, bool]:
        """Have the Curator translate once more what did not work, as untranslated.py
        counts it. Of the works for which a source did not answer, it can be only those
        of one. Return how many works or names that are, and whether there is a new
        snapshot, likewise."""
        with self._writing() as connection:
            works: list[int] = []
            if what == "failed":
                works = untranslated_works(connection, language)
            elif what == "unanswered":
                silent = unanswered_works(connection, language)
                works = [
                    work
                    for name, those in silent.items()
                    if source in (None, name)
                    for work in those
                ]
            among, names = among_with_names(connection, language, works)
            if what == "names":
                names = untranslated_names(connection, language, self._hidden)
            count = len(names) if what == "names" else len(works)
            has_new = count > 0 and orders.order_from_curator(
                connection, language, can_ask, names, among
            )
        self._changes += 1
        return count, has_new

    def count_selection(self, filters: ActiveFilters) -> tuple[str, int]:
        """Return the language of Artwall, and how many of the works that a search and
        filters choose lack something in it. That is none for who never switched."""
        with self._reading() as connection:
            language = shown_language(connection)
            if not has_switched(connection):
                return language, 0
            among, _ = self._selected(connection, language, filters)
            return language, count_works_lacking(connection, language, among)

    def order_selection(
        self, language: str, filters: ActiveFilters, can_ask: CanAsk
    ) -> tuple[int, bool]:
        """Have the Curator translate the works that a search and filters choose now, as
        far as they lack something, with the names on them. Return how many works that
        are, and whether there is a new snapshot, as for all works."""
        with self._writing() as connection:
            among, names = self._selected(connection, language, filters)
            count = count_works_lacking(connection, language, among)
            has_new = count > 0 and orders.order_from_curator(
                connection, language, can_ask, names, among
            )
        self._changes += 1
        return count, has_new

    def _selected(
        self, connection: sqlite3.Connection, language: str, filters: ActiveFilters
    ) -> tuple[Among, list[LackingName]]:
        """Return the works that can be translated among those that match, and the names
        on them that are lacking."""
        matching = filter_condition(connection, filters, self._saved_searches)
        works = [
            number
            for (number,) in connection.execute(
                f"SELECT number FROM artworks WHERE {CAN_BE_TRANSLATED}"
                f" AND ({matching.sql})",
                matching.values,
            )
        ]
        return among_with_names(connection, language, works)

    def stop(self) -> bool:
        """Forget every order. What was found stays. Return whether there is a new
        snapshot, likewise."""
        with self._writing() as connection:
            has_new = orders.stop(connection)
        self._changes += 1
        return has_new

    def has_switched(self) -> bool:
        """Tell whether anybody ever switched the language of works that were there."""
        with self._reading() as connection:
            return has_switched(connection)

    def has_orders(self) -> bool:
        """Tell whether any order is not done, or any work waits for a source."""
        with self._reading() as connection:
            return orders.has_orders(connection)

    def next_turn(self, can_ask: CanAsk, could_ask: CanAsk, most: int) -> Turn | None:
        """Return what to ask next, for at most so many works, or None when nothing can
        be asked now. Could_ask is what can be asked with every source on."""
        with self._writing() as connection:
            had_orders = orders.has_orders(connection)
            turn = turns.next_turn(connection, can_ask, could_ask, most)
            has_ended = had_orders and not orders.has_orders(connection)
        if has_ended:
            self._changes += 1
        return turn

    def may_ask(self, turn: Turn) -> bool:
        """Tell whether all works of a turn are still in the order, and still art that
        sources may hear of."""
        works = {one.work for one in turn.to_ask}
        marks = ", ".join("?" * len(works))
        with self._reading() as connection:
            [count] = connection.execute(
                "SELECT count(*) FROM artworks JOIN translation_queue ON work = number"
                f" WHERE language = ? AND step <= {CURATORS_STEP}"
                f" AND number IN ({marks}) AND {CAN_BE_TRANSLATED}",
                (turn.language, *works),
            ).fetchone()
        return bool(count == len(works))

    def artist_of(self, turn: Turn) -> str | None:
        """Return the artist of the one work of a turn, by the name that shows in the
        language of the order, or None when they have one in it by now."""
        with self._reading() as connection:
            return turns.artist_of(connection, turn)

    def keep_names(self, found: Sequence[FoundNames]) -> SavedNames:
        """Save what sources tell about works, without a new snapshot."""
        with self._writing() as connection:
            return save_found_names(connection, found)

    def keep_artist(self, found: FoundArtist) -> bool:
        """Save what came of asking for an artist by name, likewise."""
        with self._writing() as connection:
            return save_found_artist(connection, found)

    def note_failed(
        self,
        language: str,
        works: Sequence[int],
        source: str | None,
        could_ask: CanAsk,
        *,
        all_of_step: bool = False,
    ) -> None:
        """Keep that some works were asked for in vain, by the source that did not
        answer, or None when something else went wrong."""
        with self._writing() as connection:
            turns.note_failed(
                connection,
                language,
                works,
                source,
                could_ask,
                all_of_step=all_of_step,
            )
