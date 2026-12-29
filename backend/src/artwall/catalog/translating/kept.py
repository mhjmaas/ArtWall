"""The works and names that an order could not make again. They keep the translation
that they had, so they lack nothing, and nobody is told of them once the order is done.
In SQL that runs in the caller's transaction."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection

from artwall.catalog.translating.failed import (
    note_failed_names,
    note_failed_work,
)
from artwall.catalog.translating.lacking import Among, works_lacking
from artwall.catalog.translating.names.lacking import texts_lacking
from artwall.catalog.translating.names.named import EntryKey, ListedKey, key_from
from artwall.catalog.translating.steps import MOST_TRIES

KEEPS_ITS_OWN = f"""(again IS NOT NULL AND tries >= {MOST_TRIES}
    AND NOT EXISTS (SELECT 1 FROM untranslated_works AS failed
        WHERE failed.work = translation_queue.work
            AND failed.language = translation_queue.language))"""
"""Which works in translation_queue those are, once each that failed was noted."""


def note_given_up(connection: sqlite3.Connection, work: int, language: str) -> None:
    """Keep that a work failed as often as it may, unless it keeps its translation."""
    ordered_again = connection.execute(
        "SELECT 1 FROM translation_queue WHERE work = ? AND language = ?"
        " AND again IS NOT NULL",
        (work, language),
    ).fetchone()
    if ordered_again is None or works_lacking(connection, language, Among([work])):
        note_failed_work(connection, work, language)


def note_names_given_up(
    connection: sqlite3.Connection, language: str, keys: Collection[EntryKey]
) -> None:
    """Keep the same of names."""
    rows = connection.execute(
        "SELECT * FROM names_to_translate WHERE language = ? AND again IS NOT NULL",
        (language,),
    )
    ordered_again = {key_from(row) for row in rows}.intersection(keys)
    entries = [one.entry_id for one in ordered_again if isinstance(one, ListedKey)]
    lacking = {one.key for one in texts_lacking(connection, language, entries)}
    keeps = ordered_again - lacking
    note_failed_names(connection, language, (one for one in keys if one not in keeps))


def count_that_keep_theirs(connection: sqlite3.Connection, language: str) -> int:
    """Count the works of an order that could not be made again."""
    count: int = connection.execute(
        "SELECT count(*) FROM translation_queue"
        f" WHERE language = ? AND in_order AND {KEEPS_ITS_OWN}",
        (language,),
    ).fetchone()[0]
    return count
