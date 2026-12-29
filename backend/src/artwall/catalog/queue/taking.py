"""Taking the next works of the Curator's queue, to curate and to translate, in SQL that
runs in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection

from artwall.catalog.queue.entries import Queued
from artwall.catalog.saving.choices import EVERYTHING, from_words
from artwall.catalog.translating.queue import (
    CURATORS_STEP,
    PlaceInLine,
    Translating,
    mark_busy,
    next_to_translate,
)


def take(
    connection: sqlite3.Connection, most: int, leave_out: Collection[str] = ()
) -> list[Queued | Translating]:
    """Mark the next works that are not busy as busy, and return them in order, without
    some that wait to be curated once something else can be asked.

    A work is never curated and translated at the same time. When it waits for both, it
    is curated first, because that gives it texts in the chosen language."""
    waiting = [
        *_to_curate(connection, most, leave_out),
        *next_to_translate(connection, most),
    ]
    waiting.sort(key=lambda one: one[0])
    taken = [work for _, work in waiting[:most]]
    connection.executemany(
        "UPDATE curator_queue SET busy = 1 WHERE artwork_id = ?",
        [(work.artwork_id,) for work in taken if isinstance(work, Queued)],
    )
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
