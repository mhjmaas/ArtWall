"""Keeping which works and names got anything from the order that they wait in, so that
its end tells what was translated, and not what left it in another way. In SQL that runs
in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable

from artwall.catalog.translating.kept import KEEPS_ITS_OWN
from artwall.catalog.translating.names.named import EntryKey, stored_key
from artwall.catalog.translating.steps import DONE_STEP


def works_gained(
    connection: sqlite3.Connection, works: Collection[int], language: str | None = None
) -> None:
    """Keep that works got a text, by their numbers: in a language, or in all in which
    they are ordered."""
    connection.execute(
        "UPDATE translation_queue SET has_gained = 1 WHERE in_order AND NOT has_gained"
        " AND work IN (SELECT value FROM json_each(:works))"
        " AND (:language IS NULL OR language = :language)",
        {"works": json.dumps(list(works)), "language": language},
    )


def entries_gained(
    connection: sqlite3.Connection, entry_ids: Collection[int], language: str
) -> None:
    """Keep that artists, styles, tags, or collections got a name, which their works got
    with them, those that are not out of the order by then."""
    if not entry_ids:
        return
    values = {"entries": json.dumps(list(entry_ids)), "language": language}
    connection.execute(
        "UPDATE names_to_translate SET has_gained = 1 WHERE language = :language"
        " AND source = 'entry' AND entry_id IN (SELECT value FROM json_each(:entries))",
        values,
    )
    connection.execute(
        "UPDATE translation_queue SET has_gained = 1"
        " WHERE language = :language AND in_order AND NOT has_gained"
        f" AND step != {DONE_STEP} AND work IN ("
        " SELECT number FROM artworks"
        " WHERE artist_id IN (SELECT value FROM json_each(:entries))"
        " UNION SELECT number FROM artworks"
        " WHERE style_id IN (SELECT value FROM json_each(:entries))"
        " UNION SELECT work FROM artwork_entries WHERE NOT taken_off"
        " AND entry_id IN (SELECT value FROM json_each(:entries)))",
        values,
    )


def names_gained(
    connection: sqlite3.Connection, keys: Iterable[EntryKey], language: str
) -> None:
    """Keep that names, or only the sentences or reasons with them, were translated."""
    connection.executemany(
        "UPDATE names_to_translate SET has_gained = 1 WHERE language = ?"
        " AND source = ? AND list_name = ? AND entry_id = ? AND name_key = ?",
        [(language, *stored_key(key)) for key in keys],
    )


def count_gained(
    connection: sqlite3.Connection, language: str, without: Collection[int]
) -> tuple[int, int]:
    """Count the works and the names of an order that got something, without some works,
    which failed after they got a part. Neither does one count that could not be made
    again as a whole, or a name of which a part failed."""
    [works] = connection.execute(
        "SELECT count(*) FROM translation_queue"
        " WHERE language = ? AND in_order AND has_gained"
        f" AND NOT {KEEPS_ITS_OWN}"
        " AND work NOT IN (SELECT value FROM json_each(?))",
        (language, json.dumps(list(without))),
    ).fetchone()
    [names] = connection.execute(
        "SELECT count(*) FROM names_to_translate"
        " WHERE language = ? AND is_done AND has_gained",
        (language,),
    ).fetchone()
    return works, names
