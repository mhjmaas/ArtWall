"""The works that wait for a translation, each in one language, in SQL that runs in the
caller's transaction.

First the sources are asked for one, in the steps of turns.py. What they do not have
waits for the Curator, in the same line as the works that it is to curate."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Sequence
from dataclasses import dataclass

CURATORS_STEP = 10
"""The step of a work that waits for the Curator, after all that ask the sources."""
MOST_TRIES = 3


@dataclass(frozen=True)
class Translating:
    """A work that the Curator is to translate now."""

    work: int
    """Its number, which it keeps when its file changes."""
    language: str
    artwork_id: str


PlaceInLine = tuple[int, int, bool, int]
"""The place in the queue, when a work was added there, whether it is to be translated,
and its place on the wall: the lowest goes first."""


def next_to_translate(
    connection: sqlite3.Connection, most: int
) -> list[tuple[PlaceInLine, Translating]]:
    """Return the works that the Curator is to translate next, with their places. One
    that waits to be curated has to wait for that."""
    return [
        ((place, added, True, order), Translating(work, language, artwork_id))
        for place, added, order, work, language, artwork_id in connection.execute(
            """
            SELECT place, added, catalog_order, work, language, id
            FROM translation_queue JOIN artworks ON number = work
            WHERE step = ? AND busy = 0
                AND NOT EXISTS (SELECT 1 FROM curator_queue WHERE artwork_id = id)
            ORDER BY place, added, catalog_order, language LIMIT ?
            """,
            (CURATORS_STEP, most),
        )
    ]


def mark_busy(connection: sqlite3.Connection, taken: Sequence[Translating]) -> None:
    """Keep that the Curator translates these works now."""
    connection.executemany(
        "UPDATE translation_queue SET busy = 1 WHERE work = ? AND language = ?",
        [(one.work, one.language) for one in taken],
    )


def release(connection: sqlite3.Connection, one: Translating) -> None:
    """Let a busy work wait again, as it was."""
    connection.execute(
        "UPDATE translation_queue SET busy = 0 WHERE work = ? AND language = ?",
        (one.work, one.language),
    )


def release_all(connection: sqlite3.Connection) -> None:
    """Let every busy work wait again."""
    connection.execute("UPDATE translation_queue SET busy = 0 WHERE busy = 1")


def note_failed_try(connection: sqlite3.Connection, one: Translating) -> bool:
    """Count a failed try of a busy work. After the last one it leaves the queue, and
    nothing else about it changes. Return whether it left."""
    release(connection, one)
    connection.execute(
        "UPDATE translation_queue SET tries = tries + 1"
        " WHERE work = ? AND language = ?",
        (one.work, one.language),
    )
    cursor = connection.execute(
        "DELETE FROM translation_queue WHERE work = ? AND language = ? AND tries >= ?",
        (one.work, one.language, MOST_TRIES),
    )
    return cursor.rowcount > 0


def leave(
    connection: sqlite3.Connection, language: str, works: Collection[int]
) -> None:
    """Take works out that wait for nothing more in a language."""
    connection.executemany(
        "DELETE FROM translation_queue WHERE work = ? AND language = ?",
        [(work, language) for work in works],
    )


def leave_without_model(connection: sqlite3.Connection) -> None:
    """Take out all that waits for the Curator, because there is no model any more."""
    connection.execute("DELETE FROM translation_queue WHERE step = ?", (CURATORS_STEP,))


def leave_when_no_art(
    connection: sqlite3.Connection, artwork_id: str | None = None
) -> None:
    """Take out the works that are gone or no art any more, of all or only this one, and
    those that became art again, which nobody curated since."""
    only = (
        ""
        if artwork_id is None
        else " AND work = (SELECT number FROM artworks WHERE id = :id)"
    )
    connection.execute(
        "DELETE FROM translation_queue WHERE NOT EXISTS (SELECT 1 FROM artworks"
        " WHERE number = work AND kind = 'art' AND curation_status != 'not-curated')"
        f"{only}",
        {"id": artwork_id},
    )


def count_waiting(connection: sqlite3.Connection) -> int:
    """Count the works that wait for the Curator to translate them, busy ones too."""
    count: int = connection.execute(
        "SELECT count(*) FROM translation_queue WHERE step = ?", (CURATORS_STEP,)
    ).fetchone()[0]
    return count


def waits(connection: sqlite3.Connection, work: int, language: str) -> bool:
    """Tell whether the Curator is to translate a work into a language, also while the
    sources are still asked for it."""
    row = connection.execute(
        "SELECT 1 FROM translation_queue WHERE work = ? AND language = ?"
        " AND by_curator",
        (work, language),
    ).fetchone()
    return row is not None
