"""The step to structure 19, in which every entry of the lists has a name and a sentence
for each language, and the catalog knows the language that it shows them in: English.

Starter entries that still have their original name are in English, and get what Artwall
brings in Dutch. Nobody knows the language of the others. So everything looks the same.
"""

from __future__ import annotations

import sqlite3
import tomllib
from collections.abc import Iterator
from functools import cache
from importlib import resources

from artwall.artworks.search_text import name_key

_TABLES = (
    """
    CREATE TABLE shown_language (
        one INTEGER PRIMARY KEY CHECK (one = 1),
        language TEXT NOT NULL
    )
    """,
    "INSERT INTO shown_language (one, language) VALUES (1, 'en')",
    # Again, without the rule that no two have the same name.
    "ALTER TABLE list_entries RENAME TO old_list_entries",
    """
    CREATE TABLE list_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        list_name TEXT NOT NULL,
        name_key TEXT NOT NULL,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        curator_may_use INTEGER NOT NULL,
        from_files INTEGER NOT NULL,
        by_user INTEGER NOT NULL,
        starter TEXT,
        listed INTEGER NOT NULL
    )
    """,
    "INSERT INTO list_entries SELECT * FROM old_list_entries",
    # An ID is never used again, also not that of the last entry when it was removed.
    "DELETE FROM sqlite_sequence WHERE name = 'list_entries'",
    """
    INSERT INTO sqlite_sequence (name, seq)
        SELECT 'list_entries', seq FROM sqlite_sequence
        WHERE name = 'old_list_entries'
    """,
    "DROP TABLE old_list_entries",
    """
    CREATE TABLE entry_texts (
        entry_id INTEGER NOT NULL,
        part TEXT NOT NULL,
        language TEXT NOT NULL,
        text TEXT NOT NULL,
        name_key TEXT,
        origin TEXT NOT NULL,
        made_from TEXT,
        outdated INTEGER NOT NULL,
        PRIMARY KEY (entry_id, part, language)
    ) WITHOUT ROWID
    """,
    "CREATE INDEX entry_texts_name ON entry_texts (name_key)",
)

_ARTWALL, _USER, _FILE, _CURATOR = (
    f'{{"type": "{one}"}}' for one in ("artwall", "user", "file", "curator")
)

_Row = tuple[int, str, str, str, str | None, str, str | None, bool]


def give_entries_texts(connection: sqlite3.Connection) -> None:
    """Keep what the entries are called, and say, for each language."""
    for statement in _TABLES:
        connection.execute(statement)
    entries = connection.execute("SELECT * FROM list_entries").fetchall()
    connection.executemany(
        "INSERT INTO entry_texts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [row for entry in entries for row in _texts_of(entry)],
    )


def _texts_of(entry: sqlite3.Row) -> Iterator[_Row]:
    name, sentence = entry["name"], entry["description"]
    entry_id, key = entry["id"], entry["name_key"]
    if name != entry["starter"]:
        origin = _origin_of(entry)
        yield entry_id, "name", "und", name, key, origin, None, False
        if sentence:
            yield entry_id, "sentence", "und", sentence, None, origin, None, False
        return
    english, dutch_name, dutch = _starter_texts()[entry["list_name"]][name]
    dutch_key = name_key(dutch_name)
    yield entry_id, "name", "en", name, key, _ARTWALL, None, False
    yield entry_id, "name", "nl", dutch_name, dutch_key, _ARTWALL, "en", False
    if sentence == english:
        yield entry_id, "sentence", "en", sentence, None, _ARTWALL, None, False
        yield entry_id, "sentence", "nl", dutch, None, _ARTWALL, "en", False
    elif sentence:
        # Only a user or the Curator can have changed it.
        origin = _USER if entry["by_user"] else _CURATOR
        yield entry_id, "sentence", "en", sentence, None, origin, None, False


def _origin_of(entry: sqlite3.Row) -> str:
    """Return who most likely gave an entry its name, and what it says. When a user
    changed anything about it, that counts as theirs."""
    if entry["by_user"]:
        return _USER
    return _FILE if entry["from_files"] or not entry["listed"] else _CURATOR


@cache
def _starter_texts() -> dict[str, dict[str, list[str]]]:
    """Return the sentence, the Dutch name, and the Dutch sentence of each starter entry
    by its list and its English name, as they were then."""
    file = resources.files(__package__).joinpath("starter_texts.toml")
    return tomllib.loads(file.read_text(encoding="utf-8"))
