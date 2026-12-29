"""The step to orders for translations, and to what sources were asked for them."""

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
