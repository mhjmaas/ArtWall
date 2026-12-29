"""The latest order of the Curator that was done for each language: how much it
translated and how long that took, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass

from artwall.catalog.translating.failed import failed_names
from artwall.catalog.translating.names_queue import given_up
from artwall.catalog.translating.queue import count_done_among
from artwall.catalog.translating.untranslated import untranslated_works


@dataclass(frozen=True)
class EndedOrder:
    """An order that was done."""

    language: str
    works: int
    """How many it translated, without those that failed."""
    names: int
    seconds: float | None
    """How long it took from when it was asked for, or None when nobody knows."""


def keep_ended(connection: sqlite3.Connection, language: str) -> None:
    """Keep that the order for a language is done now, in place of an earlier one, before
    it is forgotten. It is what the Curator did last, unless more works wait to be
    curated. One that only asked the sources was none of the Curator."""
    order = connection.execute(
        "SELECT * FROM translation_orders WHERE language = ?", (language,)
    ).fetchone()
    if not order["by_curator"]:
        return
    works = untranslated_works(connection, language)
    names = given_up(connection, language) & failed_names(connection, language)
    started = order["started"]
    connection.execute("UPDATE ended_orders SET is_latest = 0")
    connection.execute(
        "INSERT OR REPLACE INTO ended_orders"
        " (language, works, names, seconds, is_latest)"
        " VALUES (?, ?, ?, ?, NOT EXISTS (SELECT 1 FROM curator_queue))",
        (
            language,
            order["works"] - count_done_among(connection, language, works),
            order["names"] - len(names),
            # The clock can have been set back.
            None if started is None else max(0.0, time.time() - started),
        ),
    )


def forget_ended(connection: sqlite3.Connection, language: str) -> None:
    """Forget it, because there is a new order for the language."""
    connection.execute("DELETE FROM ended_orders WHERE language = ?", (language,))


def curates_since(connection: sqlite3.Connection) -> None:
    """Keep that the Curator has works to curate since the last order was done."""
    connection.execute("UPDATE ended_orders SET is_latest = 0 WHERE is_latest")


def latest_ended(connection: sqlite3.Connection) -> EndedOrder | None:
    """Return the order that the Curator did last, or None when it curated since."""
    row = connection.execute(
        "SELECT language, works, names, seconds FROM ended_orders WHERE is_latest"
    ).fetchone()
    return None if row is None else EndedOrder(*row)
