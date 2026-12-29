"""The orders for translations, and how far they are, in SQL that runs in the caller's
transaction. The works that wait for the Curator are in queue.py, and the names that go
before them in names/queue.py."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

from artwall.catalog.queue.places import CHOSEN, FIRST, next_added
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.translating.adding import add_lacking_to_queue
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.ended import forget_ended, keep_ended
from artwall.catalog.translating.failed import failed_works
from artwall.catalog.translating.lacking import (
    Among,
    all_to_ask,
    count_lacking,
)
from artwall.catalog.translating.making_again import add_to_make_again
from artwall.catalog.translating.names import queue as names_queue
from artwall.catalog.translating.names.named import LackingName
from artwall.catalog.translating.names.queue import add_names, count_names
from artwall.catalog.translating.queue import (
    CURATORS_STEP,
    DONE_STEP,
    count_in_order,
    languages_fetching,
)
from artwall.catalog.translating.unanswered import (
    ask_unanswered_again,
    tell_unanswered_again,
)


@dataclass(frozen=True)
class Order:
    """An order for translations in a language, and how far it is."""

    language: str
    works: int
    done: int
    by_curator: bool = False
    """The Curator translates what the sources do not have."""
    names: int = 0
    """The artists, styles, tags, collections, and suggestions of it, which go before
    the works."""
    names_done: int = 0
    step: Literal["sources", "names", "works"] = "sources"
    waits_for: tuple[int, ...] = ()
    """The steps of the works that are left, when all of their sources are off."""


def order(connection: sqlite3.Connection, language: str, can_ask: CanAsk) -> None:
    """Order what the works lack in a language, as far as the sources can tell it, after
    the orders that are there. Of one in this language, the works that lack something
    since join it.

    Works that sources can tell nothing new about are done at once."""
    lacking = count_lacking(connection, language, can_ask)
    if not lacking.can_fetch:
        return
    added = next_added(connection, CHOSEN)
    before = _in_order(connection, language)
    add_lacking_to_queue(
        connection,
        language,
        can_ask,
        None,
        place=CHOSEN,
        added=added,
        step_without_source=DONE_STEP,
        by_curator=False,
    )
    _count_in(connection, language, added, before, by_curator=False)
    ask_unanswered_again(connection, language)
    connection.execute(
        "INSERT OR IGNORE INTO languages_only_fetched VALUES (?)", (language,)
    )


def order_from_curator(
    connection: sqlite3.Connection,
    language: str,
    can_ask: CanAsk,
    names: Collection[LackingName],
    among: Among | None = None,
    *,
    again: bool = False,
) -> bool:
    """Have the Curator translate what is lacking in a language, for all works or among
    some, with the names that go before them. Again tells to make again all that it
    translated before as well. What is lacking joins an order that is there, and the
    works and names that wait already keep their place.

    What an earlier order could not do is not told while it waits. When that goes for
    any work, there is a new snapshot, as the wall can show those. Return whether there
    is."""
    failed = failed_works(connection, language)
    added = next_added(connection, CHOSEN)
    before = _in_order(connection, language)
    add_lacking_to_queue(
        connection,
        language,
        can_ask,
        among,
        place=CHOSEN,
        added=added,
        step_without_source=CURATORS_STEP,
        by_curator=True,
    )
    add_names(connection, language, (one.key for one in names), added)
    if again:
        add_to_make_again(connection, language, can_ask, added)
    if _left(connection, language) == (0, 0):
        return False
    _count_in(connection, language, added, before, by_curator=True)
    ask_unanswered_again(connection, language, None if among is None else among.works)
    if among is None:
        forget_ended(connection, language)
        connection.execute(
            "DELETE FROM languages_only_fetched WHERE language = ?", (language,)
        )
    has_new = failed_works(connection, language) != failed
    if has_new:
        advance_snapshot(connection)
    return has_new


def _in_order(connection: sqlite3.Connection, language: str) -> tuple[int, int]:
    """Count the works and the names of an order, also those that are done."""
    return count_in_order(connection, language), names_queue.count_in_order(
        connection, language
    )


def _left(connection: sqlite3.Connection, language: str) -> tuple[int, int]:
    """Count the works and the names of an order that wait."""
    works = count_in_order(connection, language, waiting=True)
    return works, count_names(connection, language)


def _count_in(
    connection: sqlite3.Connection,
    language: str,
    added: int,
    before: tuple[int, int],
    *,
    by_curator: bool,
) -> None:
    """Make an order, or have one count what joined it. What it had already, done or
    not, counts once."""
    works, names = _in_order(connection, language)
    connection.execute(
        "INSERT INTO translation_orders (language, added, works, by_curator, names,"
        " started) VALUES (:language, :added, :works, :by_curator, :names, :started)"
        " ON CONFLICT (language) DO UPDATE SET works = works + :works,"
        " by_curator = max(by_curator, :by_curator), names = names + :names",
        {
            "language": language,
            "added": added,
            "works": works - before[0],
            "names": names - before[1],
            "by_curator": by_curator,
            "started": time.time(),
        },
    )


def order_work(
    connection: sqlite3.Connection, work: int, language: str, can_ask: CanAsk
) -> None:
    """Have the Curator translate one work, by its number, first in line and with three
    new tries. First the sources are asked for its names. When the Curator translates it
    already, nothing changes."""
    asked = all_to_ask(connection, language, can_ask, [work])
    connection.execute(
        "INSERT INTO translation_queue"
        " (work, language, place, added, step, by_curator) VALUES (?, ?, ?, ?, ?, 1)"
        " ON CONFLICT (work, language) DO UPDATE SET place = excluded.place,"
        " added = excluded.added, step = excluded.step, tries = 0, by_curator = 1"
        " WHERE NOT busy",
        (
            work,
            language,
            FIRST,
            next_added(connection, FIRST),
            asked[0].step if asked else CURATORS_STEP,
        ),
    )
    ask_unanswered_again(connection, language, [work])


def stop(connection: sqlite3.Connection) -> bool:
    """Forget every order, and every work that waits. What was found stays, and what
    failed before and waited for another try is told again. When that goes for any work,
    there is a new snapshot. Return whether there is."""
    failed = _failed_works(connection)
    connection.execute("DELETE FROM translation_queue")
    connection.execute("DELETE FROM names_to_translate")
    connection.execute("DELETE FROM translation_orders")
    # What the Curator did last is none of an earlier order any more.
    connection.execute("UPDATE ended_orders SET is_latest = 0")
    tell_unanswered_again(connection)
    has_new = _failed_works(connection) != failed
    if has_new:
        advance_snapshot(connection)
    return has_new


def _failed_works(connection: sqlite3.Connection) -> dict[str, list[int]]:
    languages = connection.execute("SELECT DISTINCT language FROM untranslated_works")
    return {one: failed_works(connection, one) for (one,) in languages.fetchall()}


def end_orders(connection: sqlite3.Connection) -> None:
    """Forget the orders of which nothing is left, with all that was done of them, but
    for how much the Curator translated."""
    ended = [
        (language,)
        for (language,) in connection.execute(
            "SELECT language FROM translation_orders"
        ).fetchall()
        if _left(connection, language) == (0, 0)
    ]
    for (language,) in ended:
        keep_ended(connection, language)
    for table in ("translation_orders", "names_to_translate"):
        connection.executemany(f"DELETE FROM {table} WHERE language = ?", ended)
    # What is still there of them is done. Others can wait beside an order.
    connection.executemany(
        "DELETE FROM translation_queue WHERE language = ? AND in_order", ended
    )
    # Those that a source was not asked for after all, such as one that is off.
    connection.executemany(
        "DELETE FROM names_unanswered WHERE language = ? AND asked_again", ended
    )


def read_orders(connection: sqlite3.Connection, can_ask: CanAsk) -> list[Order]:
    """Return the orders that are not done, in their order."""
    fetching = languages_fetching(connection)
    found = []
    for row in connection.execute(
        "SELECT * FROM translation_orders ORDER BY added"
    ).fetchall():
        language = row["language"]
        works, names = _left(connection, language)
        in_names: Literal["names", "works"] = "names" if names else "works"
        asks = language in fetching or not row["by_curator"]
        found.append(
            Order(
                language,
                row["works"],
                max(0, row["works"] - works),
                bool(row["by_curator"]),
                row["names"],
                max(0, row["names"] - names),
                "sources" if asks else in_names,
                _waits_for(connection, language, can_ask),
            )
        )
    return found


def is_only_fetched(connection: sqlite3.Connection, language: str) -> bool:
    """Tell whether an order asked the sources for all works in a language, and none had
    the Curator translate the rest since."""
    row = connection.execute(
        "SELECT 1 FROM languages_only_fetched WHERE language = ?", (language,)
    ).fetchone()
    return row is not None


def has_orders(connection: sqlite3.Connection) -> bool:
    """Tell whether any order is not done, or any work waits for a source."""
    found = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM translation_orders)"
        " OR EXISTS (SELECT 1 FROM translation_queue WHERE step < ?)",
        (CURATORS_STEP,),
    )
    return bool(found.fetchone()[0])


def _waits_for(
    connection: sqlite3.Connection, language: str, can_ask: CanAsk
) -> tuple[int, ...]:
    """Return the steps of the works that are left when none of them can be asked for,
    because its source was switched off."""
    if not can_ask.is_known:
        return ()
    steps = {
        step
        for (step,) in connection.execute(
            "SELECT DISTINCT step FROM translation_queue WHERE language = ?"
            " AND in_order AND step <= ?",
            (language, CURATORS_STEP),
        )
    }
    if not steps.isdisjoint({*can_ask.steps, CURATORS_STEP}):
        return ()
    return tuple(steps)
