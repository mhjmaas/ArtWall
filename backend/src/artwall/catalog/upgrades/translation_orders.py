"""The steps to orders for translations, and to what sources were asked for them, and to
a queue in which the Curator translates too."""

from __future__ import annotations

import sqlite3

_TABLES = """
CREATE TABLE translation_orders (
    language TEXT PRIMARY KEY, added INTEGER NOT NULL, works INTEGER NOT NULL
);
CREATE TABLE translation_queue (
    work INTEGER NOT NULL, language TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0,
    step INTEGER NOT NULL, PRIMARY KEY (work, language)
) WITHOUT ROWID;
CREATE INDEX translation_queue_order
    ON translation_queue (language, tries, step, work);
CREATE TABLE names_asked (
    work INTEGER NOT NULL, link TEXT NOT NULL, language TEXT NOT NULL,
    PRIMARY KEY (work, link, language)
) WITHOUT ROWID;
CREATE TABLE artists_asked (
    entry_id INTEGER NOT NULL, name_key TEXT NOT NULL, language TEXT NOT NULL,
    PRIMARY KEY (entry_id, name_key, language)
) WITHOUT ROWID;
CREATE TABLE names_unanswered (
    work INTEGER NOT NULL, language TEXT NOT NULL, source TEXT NOT NULL,
    PRIMARY KEY (work, language)
) WITHOUT ROWID"""


def add_translation_orders(connection: sqlite3.Connection) -> None:
    """Nothing was ordered or asked for before. No release spoke another language than
    English, so a catalog in one was switched to it."""
    connection.execute(
        "ALTER TABLE shown_language ADD COLUMN switched INTEGER NOT NULL DEFAULT 0"
    )
    connection.execute("UPDATE shown_language SET switched = 1 WHERE language != 'en'")
    for table in _TABLES.split(";"):
        connection.execute(table)


_QUEUE = """
CREATE TABLE translation_queue_now (
    work INTEGER NOT NULL, language TEXT NOT NULL, place INTEGER NOT NULL,
    added INTEGER NOT NULL, tries INTEGER NOT NULL DEFAULT 0, step INTEGER NOT NULL,
    by_curator INTEGER NOT NULL DEFAULT 0, in_order INTEGER NOT NULL DEFAULT 0,
    busy INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (work, language)
) WITHOUT ROWID;
INSERT INTO translation_queue_now (work, language, place, added, tries, step, in_order)
    SELECT work, queue.language, 1, coalesce(orders.added, 0), tries, step, 1
    FROM translation_queue AS queue
    LEFT JOIN translation_orders AS orders ON orders.language = queue.language;
DROP TABLE translation_queue;
ALTER TABLE translation_queue_now RENAME TO translation_queue;
CREATE INDEX translation_queue_order
    ON translation_queue (place, language, tries, step, work);
CREATE INDEX translation_queue_curator
    ON translation_queue (step, busy, place, added)"""


def let_the_curator_translate(connection: sqlite3.Connection) -> None:
    """What waited belonged to an order for all works, which only asks the sources. No
    text was held back from the Curator before."""
    for statement in _QUEUE.split(";"):
        connection.execute(statement)
    connection.execute(
        "ALTER TABLE artwork_texts ADD COLUMN held_back INTEGER NOT NULL DEFAULT 0"
    )
