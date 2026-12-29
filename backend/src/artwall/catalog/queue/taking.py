"""Taking the next works of the Curator's queue, to curate and to translate, in SQL that
runs in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection

from artwall.catalog.queue.entries import Queued, current_id
from artwall.catalog.saving.choices import EVERYTHING, from_words
from artwall.catalog.translating.ended import note_curating
from artwall.catalog.translating.names.queue import (
    TranslatingNames,
    languages_with_names,
    mark_names_busy,
    next_names,
    release_names,
)
from artwall.catalog.translating.queue import (
    CURATORS_STEP,
    PlaceInLine,
    Translating,
    languages_fetching,
    mark_busy,
    next_to_translate,
)

Taken = Queued | Translating | TranslatingNames
"""A work to curate or to translate, or the names of one task."""


def take(
    connection: sqlite3.Connection,
    most: int,
    leave_out: Collection[str] = (),
    running: Collection[str] = (),
) -> list[Taken]:
    """Mark the next works that are not busy as busy, and return them in order, without
    some that wait to be curated once something else can be asked.

    No work is curated or translated twice at the same time, or both. Running has those
    that the Curator is at, by the IDs with which they began. One of them can wait again
    already: after a user stopped, hid, or curated it, nothing in the queue tells that
    it is still busy. When a work waits for both, it is curated first, because that
    gives it texts in the chosen language.

    An order goes in its steps: once the sources were asked for all of its works, the
    names of artists and lists have their turn, and after those its works. What was
    added after it goes on meanwhile."""
    fetching = languages_fetching(connection)
    with_names = languages_with_names(connection)
    busy = {current_id(connection, one) for one in running}
    waiting: list[tuple[PlaceInLine, Taken]] = [
        *_to_curate(connection, most, busy.union(leave_out)),
        *next_to_translate(connection, most, fetching | with_names, busy),
    ]
    for _ in range(most):
        found = next_names(connection, fetching)
        if found is None:
            break
        # At once, so that the next task gets others.
        mark_names_busy(connection, found.names)
        waiting.append(found)
    waiting.sort(key=lambda one: one[0])
    taken = [one for _, one in waiting[:most]]
    for _, one in waiting[most:]:
        if isinstance(one, TranslatingNames):
            release_names(connection, one)
    connection.executemany(
        "UPDATE curator_queue SET busy = 1 WHERE artwork_id = ?",
        [(work.artwork_id,) for work in taken if isinstance(work, Queued)],
    )
    note_curating(connection)
    mark_busy(connection, [work for work in taken if isinstance(work, Translating)])
    return taken


def _to_curate(
    connection: sqlite3.Connection, most: int, leave_out: Collection[str]
) -> list[tuple[PlaceInLine, Queued]]:
    return [
        (
            (place, added, False, order),
            Queued(
                artwork_id,
                EVERYTHING if choices is None else from_words(json.loads(choices)),
                tries,
            ),
        )
        for place, added, order, artwork_id, choices, tries in connection.execute(
            """
            SELECT q.place, q.added, a.catalog_order, q.artwork_id, q.choices, q.tries
            FROM curator_queue AS q JOIN artworks AS a ON a.id = q.artwork_id
            WHERE q.busy = 0
                AND q.artwork_id NOT IN (SELECT value FROM json_each(?))
                AND a.number NOT IN (SELECT work FROM translation_queue
                    WHERE step = ? AND busy = 1)
            ORDER BY q.place, q.added, a.catalog_order
            LIMIT ?
            """,
            (json.dumps(list(leave_out)), CURATORS_STEP, most),
        )
    ]
