"""The steps to orders for translations, and to what sources were asked for them, to a
queue in which the Curator translates too, to orders that it carries out, and to what
came of those."""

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


_NAMES = """
CREATE TABLE languages_only_fetched (language TEXT PRIMARY KEY) WITHOUT ROWID;
INSERT INTO languages_only_fetched SELECT language FROM translation_orders;
CREATE TABLE names_to_translate (
    language TEXT NOT NULL, source TEXT NOT NULL, list_name TEXT NOT NULL,
    entry_id INTEGER NOT NULL, name_key TEXT NOT NULL, added INTEGER NOT NULL,
    tries INTEGER NOT NULL DEFAULT 0, is_done INTEGER NOT NULL DEFAULT 0,
    busy INTEGER NOT NULL DEFAULT 0, put_off INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (language, source, list_name, entry_id, name_key)
) WITHOUT ROWID;
ALTER TABLE translation_queue ADD COLUMN put_off INTEGER NOT NULL DEFAULT 0;
DROP INDEX translation_queue_curator;
CREATE INDEX translation_queue_curator
    ON translation_queue (step, busy, place, added, put_off);
CREATE TABLE list_suggestion_texts (
    list_name TEXT NOT NULL, name_key TEXT NOT NULL, language TEXT NOT NULL,
    name TEXT, shown_key TEXT, description TEXT, reason TEXT,
    PRIMARY KEY (list_name, name_key, language)
) WITHOUT ROWID"""


def add_names_to_translate(connection: sqlite3.Connection) -> None:
    """The orders that wait only ask the sources, as before. A proposal that waits has
    no translations yet, which reading it allows for."""
    for column in ("by_curator", "names"):
        connection.execute(
            f"ALTER TABLE translation_orders ADD COLUMN {column}"
            " INTEGER NOT NULL DEFAULT 0"
        )
    for statement in _NAMES.split(";"):
        connection.execute(statement)


_WHAT_CAME = """
CREATE TABLE ended_orders (
    language TEXT PRIMARY KEY, works INTEGER NOT NULL, names INTEGER NOT NULL,
    seconds REAL, is_latest INTEGER NOT NULL
) WITHOUT ROWID;
CREATE TABLE untranslated_works (
    work INTEGER NOT NULL, language TEXT NOT NULL, PRIMARY KEY (work, language)
) WITHOUT ROWID;
CREATE TABLE untranslated_names (
    language TEXT NOT NULL, source TEXT NOT NULL, list_name TEXT NOT NULL,
    entry_id INTEGER NOT NULL, name_key TEXT NOT NULL,
    PRIMARY KEY (language, source, list_name, entry_id, name_key)
) WITHOUT ROWID;
INSERT INTO untranslated_names SELECT language, source, list_name, entry_id, name_key
    FROM names_to_translate WHERE NOT is_done AND tries >= 3;
INSERT INTO untranslated_works SELECT work, language FROM translation_queue
    WHERE by_curator AND step = 20 AND tries >= 3;
ALTER TABLE curator_queue ADD COLUMN after_order INTEGER NOT NULL DEFAULT 1;
ALTER TABLE names_unanswered ADD COLUMN asked_again INTEGER NOT NULL DEFAULT 0;
ALTER TABLE names_to_translate ADD COLUMN has_gained INTEGER NOT NULL DEFAULT 0;
ALTER TABLE translation_queue ADD COLUMN has_gained INTEGER NOT NULL DEFAULT 0;
UPDATE names_to_translate SET has_gained = is_done;
UPDATE translation_queue SET has_gained = 1
    WHERE by_curator AND step = 20 AND tries < 3"""


def keep_what_came_of_orders(connection: sqlite3.Connection) -> None:
    """Of an order that still runs, the works and names that failed are known, and the
    others that are done count as translated. Nobody knows when it was asked for, or what
    failed in an earlier one."""
    connection.execute("ALTER TABLE translation_orders ADD COLUMN started REAL")
    for statement in _WHAT_CAME.split(";"):
        connection.execute(statement)


def add_what_to_make_again(connection: sqlite3.Connection) -> None:
    """The orders that wait only add what is missing, as before."""
    for table in ("translation_queue", "names_to_translate"):
        connection.execute(f"ALTER TABLE {table} ADD COLUMN again TEXT")
