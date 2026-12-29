"""Whose turn it is among the works that wait for what the sources tell, and what comes
of it, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from artwall.catalog.translating.lacking import (
    CanAsk,
    ToAsk,
    all_to_ask,
    lacking_artists,
)
from artwall.catalog.translating.queue import CURATORS_STEP, leave


@dataclass(frozen=True)
class Turn:
    """What is asked next, for works of one order."""

    language: str
    to_ask: tuple[ToAsk, ...]
    tries: int = 0
    """How often these works were asked for in vain."""


def _waiting(
    connection: sqlite3.Connection,
    place: int,
    language: str,
    can_ask: CanAsk,
    most: int,
) -> dict[int, tuple[int, int]]:
    """Return the works that go first among those in a place that can be asked for now,
    each with how often it was asked for in vain, and its step. One that the Curator is
    to translate and to curate waits for that."""
    return {
        work: (tries, step)
        for work, tries, step in connection.execute(
            "SELECT work, tries, step FROM translation_queue"
            " WHERE place = ? AND language = ?"
            " AND step IN (SELECT value FROM json_each(?))"
            " AND NOT (by_curator AND EXISTS (SELECT 1 FROM artworks"
            " WHERE number = work AND curation_status = 'waiting'))"
            " ORDER BY tries, step, work LIMIT ?",
            (place, language, json.dumps(sorted(can_ask.steps)), most),
        )
    }


def next_turn(
    connection: sqlite3.Connection, can_ask: CanAsk, could_ask: CanAsk, most: int
) -> Turn | None:
    """Return what to ask next for at most so many works, all in the same step, or None
    when nothing can be asked now.

    What a work lacks is looked up now: one that lacks nothing any more, is no art any
    more, or is gone is done. One whose source was switched off, which could be asked
    otherwise, waits for that. Those that the Curator is to translate wait for the
    Curator then, and need no source that is off. An order of which no work is left is
    done."""
    _go_to_the_curator(connection, can_ask)
    in_line = connection.execute(
        "SELECT place, language FROM translation_queue WHERE step != ?"
        " GROUP BY place, language ORDER BY place, min(added)",
        (CURATORS_STEP,),
    ).fetchall()
    for place, language in in_line:
        while waiting := _waiting(connection, place, language, can_ask, most):
            to_ask = _still_to_ask(connection, language, waiting, can_ask, could_ask)
            if to_ask:
                return Turn(language, to_ask, waiting[to_ask[0].work][0])
    connection.execute(
        "DELETE FROM translation_orders WHERE NOT EXISTS (SELECT 1"
        " FROM translation_queue AS queue"
        " WHERE queue.language = translation_orders.language AND in_order)"
    )
    return None


def _go_to_the_curator(
    connection: sqlite3.Connection,
    can_ask: CanAsk,
    works: Collection[int] | None = None,
    language: str | None = None,
) -> None:
    """Let the works that the Curator is to translate wait for that: those for which no
    source can be asked any more, or the given ones in a language."""
    connection.execute(
        "UPDATE translation_queue SET step = :curators, tries = 0"
        " WHERE by_curator AND step != :curators AND CASE WHEN :works IS NULL"
        " THEN step NOT IN (SELECT value FROM json_each(:steps))"
        " ELSE language = :language AND work IN (SELECT value FROM json_each(:works))"
        " END",
        {
            "curators": CURATORS_STEP,
            "steps": json.dumps(sorted(can_ask.steps)),
            "works": None if works is None else json.dumps(list(works)),
            "language": language,
        },
    )


def _still_to_ask(
    connection: sqlite3.Connection,
    language: str,
    waiting: Mapping[int, tuple[int, int]],
    can_ask: CanAsk,
    could_ask: CanAsk,
) -> tuple[ToAsk, ...]:
    """Return what can be asked for those of the works that go first, and take out those
    for which nothing is left, or let them wait for the Curator."""
    found: dict[int, ToAsk] = {}
    for one in all_to_ask(connection, language, could_ask, list(waiting)):
        first = found.setdefault(one.work, one)
        if first.step not in can_ask.steps and one.step in can_ask.steps:
            found[one.work] = one
    without = waiting.keys() - found.keys()
    _go_to_the_curator(connection, can_ask, without, language)
    leave(connection, language, _not_for_curator(connection, language, without))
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
    none is given, something else went wrong. With all of the step, that goes for every
    work that waits for the same after as many tries.

    After the first time, they are asked for again once the others had their turn. After
    the second, they leave the order. Those that the Curator is to translate wait for
    that after the first time, and are asked for once more when they have their turn."""
    rows = connection.execute(
        "SELECT work, tries, by_curator FROM translation_queue"
        " WHERE language = :language AND step != :curators"
        " AND (work IN (SELECT value FROM json_each(:works)) OR :all_of_step"
        " AND (tries, step) = (SELECT tries, step FROM translation_queue"
        " WHERE language = :language AND work IN (SELECT value FROM json_each(:works))"
        " LIMIT 1))",
        {
            "language": language,
            "works": json.dumps(list(works)),
            "all_of_step": all_of_step,
            "curators": CURATORS_STEP,
        },
    ).fetchall()
    given_up = [work for work, tries, by_curator in rows if tries or by_curator]
    if source is not None and given_up:
        # Something can have told what was lacking meanwhile.
        still = {
            one.work for one in all_to_ask(connection, language, could_ask, given_up)
        }
        note_unanswered(connection, still, language, source)
    leave(connection, language, _not_for_curator(connection, language, given_up))
    _go_to_the_curator(connection, could_ask, given_up, language)
    connection.executemany(
        "UPDATE translation_queue SET tries = tries + 1"
        " WHERE work = ? AND language = ?",
        [(work, language) for work, _, _ in rows if work not in given_up],
    )


def note_unanswered(
    connection: sqlite3.Connection, works: Collection[int], language: str, source: str
) -> None:
    """Keep that works lack a name in a language because a source did not answer."""
    connection.executemany(
        "INSERT OR REPLACE INTO names_unanswered (work, language, source)"
        " VALUES (?, ?, ?)",
        [(work, language, source) for work in works],
    )


def _not_for_curator(
    connection: sqlite3.Connection, language: str, works: Collection[int]
) -> list[int]:
    """Return those of the works that only the sources are asked for."""
    return [
        work
        for (work,) in connection.execute(
            "SELECT work FROM translation_queue WHERE language = ? AND NOT by_curator"
            " AND work IN (SELECT value FROM json_each(?))",
            (language, json.dumps(list(works))),
        )
    ]
