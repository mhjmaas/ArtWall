"""The orders for translations in the catalog's database."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.texts.language import has_switched, shown_language
from artwall.catalog.translating import orders, turns
from artwall.catalog.translating.by_curator import CuratorsTranslations
from artwall.catalog.translating.lacking import (
    CAN_BE_TRANSLATED,
    CanAsk,
    Lacking,
    count_lacking,
)
from artwall.catalog.translating.orders import Order
from artwall.catalog.translating.saving import (
    FoundArtist,
    FoundNames,
    SavedNames,
    save_found_artist,
    save_found_names,
)
from artwall.catalog.translating.turns import Turn
from artwall.core.database import connect_database


@dataclass(frozen=True)
class Translations:
    """What is lacking in the language of Artwall, and which orders are not done."""

    language: str
    orders: tuple[Order, ...]
    has_switched: bool
    lacking: Lacking | None
    """None while an order for this language is not done, because then it changes all
    the time, and counting goes through all works."""


class TranslationStore:
    """Keeps the orders beside the works, so that they survive restarts."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self.by_curator = CuratorsTranslations(data_dir)
        self._lock = threading.Lock()
        self._counted: tuple[object, Lacking] | None = None
        # Goes up once an order starts or ends, which changes what can be asked without
        # a new snapshot. What it finds counts once that is published.
        self._changes = 0

    @contextmanager
    def _reading(self) -> Iterator[sqlite3.Connection]:
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            yield connection

    @contextmanager
    def _writing(self) -> Iterator[sqlite3.Connection]:
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            yield connection

    def read(self, can_ask: CanAsk) -> Translations:
        """Return what is lacking and what is ordered. The works are only counted again
        after something changed."""
        with self._reading() as connection:
            language = shown_language(connection)
            waiting = tuple(orders.read_orders(connection, can_ask))
            is_ordered = any(one.language == language for one in waiting)
            return Translations(
                language,
                waiting,
                has_switched(connection),
                None if is_ordered else self._count(connection, language, can_ask),
            )

    def _count(
        self, connection: sqlite3.Connection, language: str, can_ask: CanAsk
    ) -> Lacking:
        # Who asks while somebody counts waits for that.
        with self._lock:
            of = (snapshot_version(connection), self._changes, language, can_ask)
            if self._counted is None or self._counted[0] != of:
                self._counted = (of, count_lacking(connection, language, can_ask))
            return self._counted[1]

    def order(self, language: str, can_ask: CanAsk) -> None:
        """Order what the works lack in a language, as far as sources can tell."""
        with self._writing() as connection:
            orders.order(connection, language, can_ask)
        self._changes += 1

    def stop(self) -> None:
        """Forget every order. What was found stays."""
        with self._writing() as connection:
            orders.stop(connection)
        self._changes += 1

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
                f" WHERE language = ? AND number IN ({marks}) AND {CAN_BE_TRANSLATED}",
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
