"""The works that lack a name because a source did not answer, in SQL that runs in the
caller's transaction. Which of them still count is in untranslated.py."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection

from artwall.catalog.translating.lacking import Among, works_lacking
from artwall.catalog.translating.steps import DONE_STEP


def note_unanswered(
    connection: sqlite3.Connection, works: Collection[int], language: str, source: str
) -> None:
    """Keep of those of the works that lack a name in a language that a source did not
    answer about it. One that is only to be made again is still there."""
    lacking = [
        one.work
        for one in works_lacking(connection, language, Among(works))
        if one.title or one.artist
    ]
    connection.executemany(
        "INSERT OR REPLACE INTO names_unanswered (work, language, source)"
        " VALUES (?, ?, ?)",
        [(work, language, source) for work in lacking],
    )


def ask_unanswered_again(
    connection: sqlite3.Connection, language: str, works: Collection[int] | None = None
) -> None:
    """Tell no more that a source did not answer about works, of all in a language or
    some, because it is asked again."""
    connection.execute(
        "UPDATE names_unanswered SET asked_again = 1 WHERE language = :language"
        " AND (:works IS NULL OR work IN (SELECT value FROM json_each(:works)))",
        {
            "language": language,
            "works": None if works is None else json.dumps(list(works)),
        },
    )


def tell_unanswered_again(connection: sqlite3.Connection) -> None:
    """Tell it again of the works that do not wait any more, because nobody asked for
    them after all."""
    connection.execute(
        "UPDATE names_unanswered SET asked_again = 0 WHERE asked_again"
        " AND NOT EXISTS (SELECT 1 FROM translation_queue AS queue"
        " WHERE queue.work = names_unanswered.work"
        " AND queue.language = names_unanswered.language AND step != ?)",
        (DONE_STEP,),
    )


def note_answered(connection: sqlite3.Connection, work: int) -> None:
    """Forget it of a work, in every language."""
    connection.execute("DELETE FROM names_unanswered WHERE work = ?", (work,))
