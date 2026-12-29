"""What the Curator's page tells of translating beside curating: which of the two it
tells of first, how far the order is, and what did not work. In SQL that runs in the
caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Literal

from artwall.catalog.queue.places import CHOSEN, FIRST
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.ended import EndedOrder, latest_ended
from artwall.catalog.translating.kept import count_that_keep_theirs
from artwall.catalog.translating.names.queue import (
    first_added,
    languages_with_names,
)
from artwall.catalog.translating.orders import Order, read_orders
from artwall.catalog.translating.queue import (
    count_among,
    first_to_translate,
    languages_fetching,
    languages_waiting,
)
from artwall.catalog.translating.untranslated import (
    Untranslated,
)

Task = Literal["curating", "translating"]
"""What the Curator does with a work."""


@dataclass(frozen=True)
class OrderNow:
    """The order that the Curator is at, or only works for which a user asked."""

    language: str
    order: Order | None
    """None for such works, and for those that got another match."""
    to_do: int
    """The works that wait, or that it translates now."""
    failed: int = 0
    """The works of the order that could not be translated, also when they keep an
    earlier translation. Those of an earlier order that are not in it are told of once
    it is done."""
    without_title: int = 0
    """Those of the order for which a source did not answer about their title."""


@dataclass(frozen=True)
class Following:
    """What is to be told of translating."""

    leads: Task = "curating"
    """Which of the two is told of first: what the Curator does now or goes on with, or
    what it did last when nothing waits."""
    now: OrderNow | None = None
    """None while nothing waits for a translation."""
    after_that: tuple[str, ...] = ()
    """The languages of the orders that go on after it."""
    ended: EndedOrder | None = None
    """The order that was done, when that is what the Curator did last."""
    untranslated: tuple[Untranslated, ...] = ()
    """What did not work in each language."""


NOTHING = Following()


def read_following(
    connection: sqlite3.Connection,
    untranslated: tuple[Untranslated, ...],
    leave_out: Collection[str] = (),
) -> Following:
    """Return what is to be told, with what did not work, while some works that are to be
    curated wait for something else."""
    # What waits for a source that is off is told in Settings, and an order that only
    # asks the sources is none of the Curator.
    can_ask = CanAsk(is_known=False)
    orders = [one for one in read_orders(connection, can_ask) if one.by_curator]
    now = _now(connection, orders, untranslated)
    if now is not None:
        leads = _leads(connection, has_order=bool(orders), leave_out=leave_out)
        after_that = tuple(one.language for one in orders[1:])
        return Following(leads, now, after_that, None, untranslated)
    curates = _first_to_curate(connection, ()) is not None
    ended = None if curates else latest_ended(connection)
    task: Task = "curating" if ended is None else "translating"
    return Following(task, None, (), ended, untranslated)


def _now(
    connection: sqlite3.Connection,
    orders: Sequence[Order],
    untranslated: Collection[Untranslated],
) -> OrderNow | None:
    if not orders:
        waiting = languages_waiting(connection)
        if not waiting:
            return None
        [(language, count), *_] = waiting
        return OrderNow(language, None, count)
    first = orders[0]
    kept = count_that_keep_theirs(connection, first.language)
    of_order = {"failed": kept, "without_title": 0}
    for one in untranslated:
        if one.language == first.language:
            titles = [work for silent in one.unanswered for work in silent.titles]
            of_order = {
                "failed": kept + count_among(connection, one.language, one.works),
                "without_title": count_among(connection, one.language, titles),
            }
    return OrderNow(first.language, first, first.works - first.done, **of_order)


def _leads(
    connection: sqlite3.Connection, *, has_order: bool, leave_out: Collection[str]
) -> Task:
    """Tell which goes first in the line of the queue, by the rules of taking.py, busy
    works too, so that this stays the same from one work to the next.

    One work for which a user asked on its page is done soon, so it is only told of first
    when there is nothing else."""
    curating = _first_to_curate(connection, leave_out)
    if curating is None:
        return "translating"
    if not has_order:
        return "curating"
    if curating[0] == FIRST:
        return "translating"
    fetching = languages_fetching(connection)
    with_names = languages_with_names(connection)
    names = first_added(connection, fetching)
    translating = [
        None if names is None else (CHOSEN, names),
        first_to_translate(connection, fetching | with_names),
    ]
    # Nothing of it can go on before something else is done.
    in_line = [one for one in translating if one is not None]
    return "translating" if in_line and min(in_line) <= curating else "curating"


def _first_to_curate(
    connection: sqlite3.Connection, leave_out: Collection[str]
) -> tuple[int, int] | None:
    """Return the place of the first work to curate, and when it was added there. Those
    for which a user asked on their pages come last here."""
    row = connection.execute(
        "SELECT place, added FROM curator_queue"
        " WHERE artwork_id NOT IN (SELECT value FROM json_each(?))"
        " ORDER BY place = ?, place, added LIMIT 1",
        (json.dumps(list(leave_out)), FIRST),
    ).fetchone()
    return None if row is None else (row["place"], row["added"])
