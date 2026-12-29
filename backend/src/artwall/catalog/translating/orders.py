"""The orders for translations and the works of each that wait, in SQL that runs in the
caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from artwall.catalog.translating.lacking import (
    CanAsk,
    ToAsk,
    all_to_ask,
    count_lacking,
    lacking_artists,
)


@dataclass(frozen=True)
class Order:
    """An order for the translations in a language, and how far it is."""

    language: str
    works: int
    done: int
    waits_for: tuple[int, ...] = ()
    """The steps of the works that are left, when all of their sources are off."""


@dataclass(frozen=True)
class Turn:
    """What is asked next, for works of one order."""

    language: str
    to_ask: tuple[ToAsk, ...]
    tries: int = 0
    """How often these works were asked for in vain."""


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
    # The first step of a work comes first, and the others are ignored.
    connection.executemany(
        "INSERT OR IGNORE INTO translation_queue (work, language, step)"
        " VALUES (?, ?, ?)",
        [
            (one.work, language, one.step)
            for one in all_to_ask(connection, language, can_ask)
        ],
    )
    connection.execute("DELETE FROM names_unanswered WHERE language = ?", (language,))


def stop(connection: sqlite3.Connection) -> None:
    """Forget every order with the works that wait. What was found stays."""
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
            " WHERE queue.language = translation_orders.language)"
            " FROM translation_orders ORDER BY added"
        ).fetchall()
    ]


def has_orders(connection: sqlite3.Connection) -> bool:
    """Tell whether any order is not done."""
    found = connection.execute("SELECT EXISTS (SELECT 1 FROM translation_orders)")
    return bool(found.fetchone()[0])


def _waits_for(
    connection: sqlite3.Connection, language: str, can_ask: CanAsk
) -> tuple[int, ...]:
    """Return the steps of the works that are left when none of them can be asked for,
    because its source was switched off."""
    if not can_ask.is_known or _waiting(connection, language, can_ask, 1):
        return ()
    steps = connection.execute(
        "SELECT DISTINCT step FROM translation_queue WHERE language = ?", (language,)
    )
    return tuple(step for (step,) in steps)


def _waiting(
    connection: sqlite3.Connection, language: str, can_ask: CanAsk, most: int
) -> dict[int, tuple[int, int]]:
    """Return the works that go first among those that can be asked for now, each with
    how often it was asked for in vain, and its step."""
    return {
        work: (tries, step)
        for work, tries, step in connection.execute(
            "SELECT work, tries, step FROM translation_queue WHERE language = ?"
            " AND step IN (SELECT value FROM json_each(?))"
            " ORDER BY tries, step, work LIMIT ?",
            (language, json.dumps(sorted(can_ask.steps)), most),
        )
    }


def next_turn(
    connection: sqlite3.Connection, can_ask: CanAsk, could_ask: CanAsk, most: int
) -> Turn | None:
    """Return what to ask next for at most so many works, all in the same step, or None
    when nothing can be asked now.

    What a work lacks is looked up now: one that lacks nothing any more, is no art any
    more, or is gone is done. One whose source was switched off, which could be asked
    otherwise, waits for that. An order of which no work is left is done."""
    languages = connection.execute(
        "SELECT language FROM translation_orders ORDER BY added"
    ).fetchall()
    for (language,) in languages:
        while waiting := _waiting(connection, language, can_ask, most):
            to_ask = _still_to_ask(connection, language, waiting, can_ask, could_ask)
            if to_ask:
                return Turn(language, to_ask, waiting[to_ask[0].work][0])
        connection.execute(
            "DELETE FROM translation_orders WHERE language = :language AND NOT EXISTS"
            " (SELECT 1 FROM translation_queue WHERE language = :language)",
            {"language": language},
        )
    return None


def _still_to_ask(
    connection: sqlite3.Connection,
    language: str,
    waiting: Mapping[int, tuple[int, int]],
    can_ask: CanAsk,
    could_ask: CanAsk,
) -> tuple[ToAsk, ...]:
    """Return what can be asked for those of the works that go first, and take out those
    for which nothing is left."""
    found: dict[int, ToAsk] = {}
    for one in all_to_ask(connection, language, could_ask, list(waiting)):
        first = found.setdefault(one.work, one)
        if first.step not in can_ask.steps and one.step in can_ask.steps:
            found[one.work] = one
    _take_out(connection, language, waiting.keys() - found.keys())
    later = [one for one in found.values() if one.step != waiting[one.work][1]]
    connection.executemany(
        "UPDATE translation_queue SET step = ? WHERE work = ? AND language = ?",
        [(one.step, one.work, language) for one in later],
    )
    # The others were asked for more often, or in another step.
    turns = {
        one: (waiting[one.work][0], one.step)
        for one in found.values()
        if one not in later
    }
    place = min(turns.values(), default=None)
    return tuple(one for one, turn in turns.items() if turn == place)


def artist_of(connection: sqlite3.Connection, turn: Turn) -> str | None:
    """Return the artist of the one work of a turn, by the name that shows in the
    language of the order, or None when they have one in it by now."""
    [asked] = turn.to_ask
    row = connection.execute(
        "SELECT artist_id FROM artworks WHERE number = ?", (asked.work,)
    ).fetchone()
    if row is None or row["artist_id"] is None:
        return None
    lacking = lacking_artists(connection, turn.language, [row["artist_id"]])
    return next((artist.name for artist in lacking.values()), None)


def note_failed(
    connection: sqlite3.Connection,
    language: str,
    works: Sequence[int],
    source: str | None,
    could_ask: CanAsk,
    *,
    all_of_step: bool = False,
) -> None:
    """Keep that some works were asked for in vain: a source did not answer, or when
    none is given, something else went wrong. With all of the step, that goes for every work
    that waits for the same after as many tries.

    After the first time, they are asked for again once the others had their turn. After
    the second, they leave the order."""
    rows = connection.execute(
        "SELECT work, tries FROM translation_queue WHERE language = :language"
        " AND (work IN (SELECT value FROM json_each(:works)) OR :all_of_step"
        " AND (tries, step) = (SELECT tries, step FROM translation_queue"
        " WHERE language = :language AND work IN (SELECT value FROM json_each(:works))"
        " LIMIT 1))",
        {
            "language": language,
            "works": json.dumps(list(works)),
            "all_of_step": all_of_step,
        },
    ).fetchall()
    given_up = [work for work, tries in rows if tries]
    if source is not None and given_up:
        # Something can have told what was lacking meanwhile.
        still = {
            one.work for one in all_to_ask(connection, language, could_ask, given_up)
        }
        connection.executemany(
            "INSERT OR REPLACE INTO names_unanswered (work, language, source)"
            " VALUES (?, ?, ?)",
            [(work, language, source) for work in still],
        )
    _take_out(connection, language, given_up)
    connection.executemany(
        "UPDATE translation_queue SET tries = tries + 1"
        " WHERE work = ? AND language = ?",
        [(work, language) for work, tries in rows if not tries],
    )


def _take_out(
    connection: sqlite3.Connection,
    language: str,
    works: Collection[int] | Sequence[int],
) -> None:
    connection.executemany(
        "DELETE FROM translation_queue WHERE work = ? AND language = ?",
        [(work, language) for work in works],
    )
