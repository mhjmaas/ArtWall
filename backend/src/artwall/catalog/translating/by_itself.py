"""Having a work wait for its translations without an order, in SQL that runs in the
caller's transaction. That is only after it got another match, which makes the texts
that it had in other languages outdated."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Mapping
from dataclasses import dataclass

from artwall.catalog.queue.places import FIRST, REST, next_added
from artwall.catalog.texts.language import has_switched
from artwall.catalog.translating.lacking import Among, works_lacking
from artwall.catalog.translating.steps import CURATORS_STEP, DONE_STEP


@dataclass(frozen=True)
class ByItself:
    """The works that wait without an order, or are translated now, but for those for
    which a user asked on their pages."""

    works: int
    """How many they are, each once."""
    by_language: Mapping[str, int]
    """How many are translated into each language."""


def read_by_itself(connection: sqlite3.Connection) -> ByItself:
    """Return those that there are now."""
    which = (
        "FROM translation_queue WHERE NOT in_order AND by_curator"
        f" AND place != {FIRST} AND step <= {CURATORS_STEP}"
    )
    by_language = connection.execute(
        f"SELECT language, count(*) {which} GROUP BY language ORDER BY language"
    ).fetchall()
    [works] = connection.execute(f"SELECT count(DISTINCT work) {which}").fetchone()
    return ByItself(works, {language: count for language, count in by_language})


def wait_by_itself(
    connection: sqlite3.Connection, work: int, languages: Collection[str]
) -> None:
    """Have the Curator translate a work, by its number, into those of the languages in
    which it lacks something, after all that a user asked for.

    Who only ever used one language never wanted the other ones. A work that waits
    already keeps its place, and one that was done in an order that still runs waits in
    it again. An order that only asks the sources has nothing to do with this."""
    if not has_switched(connection):
        return
    for language in sorted(languages):
        if not works_lacking(connection, language, Among([work])):
            continue
        connection.execute(
            "INSERT INTO translation_queue"
            " (work, language, place, added, step, by_curator)"
            " VALUES (?, ?, ?, ?, ?, 1)"
            " ON CONFLICT (work, language) DO UPDATE"
            " SET step = excluded.step, tries = 0, put_off = 0"
            f" WHERE step = {DONE_STEP} AND by_curator",
            (work, language, REST, next_added(connection, REST), CURATORS_STEP),
        )
