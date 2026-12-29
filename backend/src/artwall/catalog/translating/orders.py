"""The orders for translations and the works that wait for what the sources tell, in SQL
that runs in the caller's transaction. What waits for the Curator is in queue.py."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from artwall.catalog.queue.places import CHOSEN, FIRST, next_added
from artwall.catalog.translating.lacking import (
    CanAsk,
    all_to_ask,
    count_lacking,
)
from artwall.catalog.translating.queue import CURATORS_STEP


@dataclass(frozen=True)
class Order:
    """An order for the translations of all works in a language, and how far it is."""

    language: str
    works: int
    done: int
    waits_for: tuple[int, ...] = ()
    """The steps of the works that are left, when all of their sources are off."""


def order(connection: sqlite3.Connection, language: str, can_ask: CanAsk) -> None:
    """Order what the works lack in a language, after the orders that are there. Of one
    in this language, the works that lack something since join it.

    Works that sources can tell nothing new about are done at once."""
    lacking = count_lacking(connection, language, can_ask)
    if not lacking.can_fetch:
        return
    added = connection.execute(
        "SELECT coalesce(max(added), 0) + 1 FROM translation_orders"
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO translation_orders (language, added, works) VALUES (?, ?, ?)"
        " ON CONFLICT (language) DO UPDATE SET works = max(works, excluded.works)",
        (language, added, lacking.works),
    )
    # The first step of a work comes first, and the others are left out. A work that
    # waits already keeps its place and its step.
    first: dict[int, int] = {}
    for one in all_to_ask(connection, language, can_ask):
        first.setdefault(one.work, one.step)
    since = next_added(connection, CHOSEN)
    connection.executemany(
        "INSERT INTO translation_queue (work, language, place, added, step, in_order)"
        " VALUES (?, ?, ?, ?, ?, 1)"
        " ON CONFLICT (work, language) DO UPDATE SET in_order = 1",
        [(work, language, CHOSEN, since, step) for work, step in first.items()],
    )
    connection.execute("DELETE FROM names_unanswered WHERE language = ?", (language,))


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
    connection.execute(
        "DELETE FROM names_unanswered WHERE work = ? AND language = ?",
        (work, language),
    )


def stop(connection: sqlite3.Connection) -> None:
    """Forget every order, and every work that waits. What was found stays."""
    connection.execute("DELETE FROM translation_queue")
    connection.execute("DELETE FROM translation_orders")


def read_orders(connection: sqlite3.Connection, can_ask: CanAsk) -> list[Order]:
    """Return the orders that are not done, in their order."""
    return [
        Order(
            language,
            works,
            max(0, works - waiting),
            _waits_for(connection, language, can_ask),
        )
        for language, works, waiting in connection.execute(
            "SELECT language, works, (SELECT count(*) FROM translation_queue AS queue"
            " WHERE queue.language = translation_orders.language AND in_order)"
            " FROM translation_orders ORDER BY added"
        ).fetchall()
    ]


def has_orders(connection: sqlite3.Connection) -> bool:
    """Tell whether any order is not done, or any work waits for a source."""
    found = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM translation_orders)"
        " OR EXISTS (SELECT 1 FROM translation_queue WHERE step != ?)",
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
            " AND in_order",
            (language,),
        )
    }
    if not steps.isdisjoint({*can_ask.steps, CURATORS_STEP}):
        return ()
    return tuple(steps)
