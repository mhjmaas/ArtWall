"""The works and the names that the Curator could not translate, kept beyond the order
that had them, in SQL that runs in the caller's transaction.

These are only noted here. Which of them still count is in untranslated.py."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable
from typing import get_args

from artwall.artworks.record import ArtworkRecord, WorkPart
from artwall.artworks.texts import is_missing
from artwall.artworks.work_texts import texts_of
from artwall.catalog.translating.named import EntryKey, key_from, stored_key


def note_failed_work(connection: sqlite3.Connection, work: int, language: str) -> None:
    """Keep that a work failed as often as it may, by its number."""
    connection.execute(
        "INSERT OR IGNORE INTO untranslated_works (work, language) VALUES (?, ?)",
        (work, language),
    )


def note_failed_names(
    connection: sqlite3.Connection, language: str, keys: Iterable[EntryKey]
) -> None:
    """Keep the same of names."""
    connection.executemany(
        "INSERT OR IGNORE INTO untranslated_names"
        " (language, source, list_name, entry_id, name_key) VALUES (?, ?, ?, ?, ?)",
        [(language, *stored_key(key)) for key in keys],
    )


def failed_works(connection: sqlite3.Connection, language: str) -> list[int]:
    """Return the numbers of the works that failed, whatever became of them since."""
    return [
        work
        for (work,) in connection.execute(
            "SELECT work FROM untranslated_works WHERE language = ? ORDER BY work",
            (language,),
        )
    ]


def failed_names(connection: sqlite3.Connection, language: str) -> set[EntryKey]:
    """Return the names that failed, likewise."""
    return {
        key_from(row)
        for row in connection.execute(
            "SELECT * FROM untranslated_names WHERE language = ?", (language,)
        )
    }


def forget_failed_works(
    connection: sqlite3.Connection, language: str, works: Collection[int] | None = None
) -> bool:
    """Forget that works failed, all of a language or only these, because they are asked
    for again or done. Return whether any did."""
    if works is None:
        found = connection.execute(
            "DELETE FROM untranslated_works WHERE language = ?", (language,)
        )
    else:
        found = connection.execute(
            "DELETE FROM untranslated_works WHERE language = ?"
            " AND work IN (SELECT value FROM json_each(?))",
            (language, json.dumps(list(works))),
        )
    return found.rowcount > 0


def forget_failed_names(
    connection: sqlite3.Connection,
    language: str,
    keys: Iterable[EntryKey] | None = None,
) -> None:
    """Forget the same of names."""
    if keys is None:
        connection.execute(
            "DELETE FROM untranslated_names WHERE language = ?", (language,)
        )
        return
    connection.executemany(
        "DELETE FROM untranslated_names WHERE language = ? AND source = ?"
        " AND list_name = ? AND entry_id = ? AND name_key = ?",
        [(language, *stored_key(key)) for key in keys],
    )


def forget_when_translated(
    connection: sqlite3.Connection, work: int, record: ArtworkRecord
) -> None:
    """Forget that a work failed in the languages in which its texts are there now,
    whoever gave them. When one is lacking later, that is something new."""
    parts: tuple[WorkPart, ...] = get_args(WorkPart)
    rows = connection.execute(
        "SELECT language FROM untranslated_works WHERE work = ?", (work,)
    ).fetchall()
    for (language,) in rows:
        if not any(is_missing(texts_of(record, part), language) for part in parts):
            forget_failed_works(connection, language, [work])
