"""The step to structure 18, in which every style, tag, and collection has a hidden ID, and
artworks, saved searches, and earlier names point to it. An artwork has a number, by which
its tags and collections are kept.

Until then its name stood in all of them. A name that no list has gets an entry too, which
no list shows, so that nothing is lost: a tag that a user took off, one of a missing work
that was removed from the list as unused, or one that a saved search asks for.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from itertools import count
from typing import Any

from artwall.artworks.name_filters import filtered_name
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, starter_name
from artwall.core.text import tidy_name

_Key = tuple[ListName, str]

_KEPT_COLUMNS = """
    id, sha256, relative_path, title, artist, year, favorite, width, height,
    orientation, format, file_size, modified_at, catalog_order, artist_key, period,
    search_text, search_paths, kind, curation_status, match_not_confirmed, folder_kind,
    curators_notes, artwalls_notes, curator_steps, curator_candidates, title_from_name,
    names_read, description"""
_ARTWORK_COLUMNS = """
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    title TEXT NOT NULL,
    artist TEXT,
    year INTEGER,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    artist_key TEXT NOT NULL,
    period TEXT NOT NULL,
    search_text TEXT NOT NULL,
    search_paths TEXT NOT NULL DEFAULT '',
    style_id INTEGER,
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    folder_kind TEXT NOT NULL,
    origins TEXT NOT NULL,
    curators_notes TEXT,
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    curator_steps TEXT NOT NULL DEFAULT '[]',
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    title_from_name INTEGER NOT NULL DEFAULT 0,
    names_read TEXT NOT NULL DEFAULT '{}',
    description TEXT"""
_NEW_TABLES = (
    f"CREATE TABLE artworks ({_ARTWORK_COLUMNS}, UNIQUE (relative_path))",
    f"CREATE TABLE missing_artworks ({_ARTWORK_COLUMNS})",
    """
    CREATE TABLE artwork_entries (
        work INTEGER NOT NULL,
        entry_id INTEGER NOT NULL,
        taken_off INTEGER NOT NULL,
        position INTEGER NOT NULL,
        origin TEXT,
        PRIMARY KEY (work, taken_off, position)
    ) WITHOUT ROWID
    """,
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
        listed INTEGER NOT NULL,
        UNIQUE (list_name, name_key)
    )
    """,
    """
    CREATE TABLE earlier_names (
        list_name TEXT NOT NULL,
        name_key TEXT NOT NULL,
        entry_id INTEGER,
        PRIMARY KEY (list_name, name_key)
    )
    """,
)
# Those of the artworks once their rows are there, which is faster.
_INDEXES = (
    "CREATE INDEX artworks_sha256 ON artworks (sha256)",
    "CREATE INDEX artworks_favorite ON artworks (favorite)",
    "CREATE INDEX artworks_catalog_order ON artworks (catalog_order, id)",
    """
    CREATE UNIQUE INDEX artwork_entries_entry
        ON artwork_entries (entry_id, taken_off, work)
    """,
)
_LISTS_OF_WORKS: Mapping[str, ListName] = {"tags": "tag", "collections": "collection"}


def give_entries_ids(connection: sqlite3.Connection) -> None:
    """Change the lists, and everything that has a name of them."""
    spellings = _spellings_on_works(connection)
    for table in ("artworks", "missing_artworks", "list_entries"):
        connection.execute(f"ALTER TABLE {table} RENAME TO old_{table}")
    # An index keeps its name when its table gets another one.
    for index in ("sha256", "favorite", "catalog_order"):
        connection.execute(f"DROP INDEX artworks_{index}")
    for statement in _NEW_TABLES:
        connection.execute(statement)

    entries = _Entries(connection, spellings)
    entries.take_over()
    numbers = count(1)
    for table in ("artworks", "missing_artworks"):
        _take_over_works(connection, table, entries, numbers)
    _take_over_searches(connection, entries)
    connection.executemany(
        "INSERT INTO earlier_names (list_name, name_key, entry_id) VALUES (?, ?, ?)",
        [
            (list_name, key, None if name is None else entries.of(list_name, name))
            for list_name, key, name in connection.execute("SELECT * FROM list_changes")
        ],
    )
    for table in ("old_artworks", "old_missing_artworks", "old_list_entries"):
        connection.execute(f"DROP TABLE {table}")
    connection.execute("DROP TABLE list_changes")
    for statement in _INDEXES:
        connection.execute(statement)
    # A page that is still open has to load the wall again.
    snapshot = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.execute(f"PRAGMA user_version = {snapshot + 1}")


class _Spellings:
    """How works spell one name, and how often."""

    def __init__(self) -> None:
        self.all: Counter[str] = Counter()
        self.users: Counter[str] = Counter()

    def best(self) -> str:
        """Return the spelling of a user, or else the most used one."""
        return (self.users or self.all).most_common(1)[0][0]


def _spellings_on_works(connection: sqlite3.Connection) -> Mapping[_Key, _Spellings]:
    found: defaultdict[_Key, _Spellings] = defaultdict(_Spellings)
    for table in ("artworks", "missing_artworks"):
        for style, tags, collections, stored in connection.execute(
            f"SELECT style, tags, collections, origins FROM {table}"
            " ORDER BY catalog_order"
        ):
            origins = json.loads(stored)
            names: list[tuple[ListName, str, Any]] = [
                ("tag", name, origins.get("tags", {}).get(name))
                for name in json.loads(tags)
            ]
            names += [
                ("collection", name, origins.get("collections", {}).get(name))
                for name in json.loads(collections)
            ]
            if style:
                names.append(("style", style, origins.get("fields", {}).get("style")))
            for list_name, name, origin in names:
                one = found[list_name, name_key(name)]
                one.all[tidy_name(name)] += 1
                if origin and origin["type"] == "user":
                    one.users[tidy_name(name)] += 1
    return found


class _Entries:
    """The entries while they get their IDs."""

    def __init__(
        self, connection: sqlite3.Connection, spellings: Mapping[_Key, _Spellings]
    ) -> None:
        self._connection = connection
        self._spellings = spellings
        self._ids: dict[_Key, int] = {}

    def take_over(self) -> None:
        """Add the entries of the lists, the oldest first.

        One that a user made or changed, or that came with Artwall, keeps its spelling.
        The others only came from works, which can spell them in several ways."""
        for old in self._connection.execute(
            "SELECT list_name, name_key, name, by_user, description, curator_may_use,"
            " from_files, by_user FROM old_list_entries ORDER BY rowid"
        ).fetchall():
            list_name, stored_key, name, by_user, *others = old
            key = (list_name, stored_key)
            starter = starter_name(list_name, name)
            if not by_user and starter is None and key in self._spellings:
                name = self._spellings[key].best()
            self._add(key, name, *others, starter, True)

    def of(self, list_name: ListName, name: str) -> int:
        """Return the ID of the entry with a name. One that no list has gets one that no
        list shows."""
        key = (list_name, name_key(name))
        if key not in self._ids:
            best = self._spellings[key].best() if key in self._spellings else name
            starter = starter_name(list_name, name)
            self._add(key, tidy_name(best), "", False, False, False, starter, False)
        return self._ids[key]

    def _add(self, key: _Key, name: str, *others: object) -> None:
        entry_id = self._connection.execute(
            "INSERT INTO list_entries (list_name, name_key, name, description,"
            " curator_may_use, from_files, by_user, starter, listed)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*key, name, *others),
        ).lastrowid
        assert entry_id is not None
        self._ids[key] = entry_id


def _take_over_works(
    connection: sqlite3.Connection,
    table: str,
    entries: _Entries,
    numbers: Iterator[int],
) -> None:
    works = connection.execute(f"SELECT * FROM old_{table} ORDER BY rowid")
    for number, old in zip(numbers, works, strict=False):
        origins = json.loads(old["origins"])
        connection.executemany(
            "INSERT INTO artwork_entries VALUES (?, ?, ?, ?, ?)",
            [(number, *row) for row in _entries_of_work(old, origins, entries)],
        )
        style = entries.of("style", old["style"]) if old["style"] else None
        fields = {"fields": origins["fields"]} if origins.get("fields") else {}
        connection.execute(
            f"INSERT INTO {table} (number, {_KEPT_COLUMNS}, style_id, origins)"
            f" SELECT ?, {_KEPT_COLUMNS}, ?, ? FROM old_{table} WHERE id = ?",
            (number, style, json.dumps(fields), old["id"]),
        )


def _entries_of_work(
    old: sqlite3.Row, origins: Mapping[str, Any], entries: _Entries
) -> Iterator[tuple[int, bool, int, str | None]]:
    """Return what a work has of the lists, and what a user took off. Of names that only
    differ in letter case, it keeps the first with its origin."""
    positions = count()
    for group, list_name in _LISTS_OF_WORKS.items():
        for taken_off, column in ((False, group), (True, f"removed_{group}")):
            first: dict[int, str] = {}
            for name in json.loads(old[column]):
                first.setdefault(entries.of(list_name, name), name)
            for entry_id, name in first.items():
                origin = None if taken_off else origins.get(group, {}).get(name)
                text = json.dumps(origin) if origin else None
                yield entry_id, taken_off, next(positions), text


def _take_over_searches(connection: sqlite3.Connection, entries: _Entries) -> None:
    for name, styles, tags, collections in connection.execute(
        "SELECT name, styles, tags, collections FROM saved_searches"
    ).fetchall():
        names = [filtered_name(value) for value in json.loads(styles)]
        connection.execute(
            "UPDATE saved_searches SET styles = ?, tags = ?, collections = ?"
            " WHERE name = ?",
            (
                _once(
                    None if style is None else entries.of("style", style)
                    for style in names
                    if style is None or name_key(style)
                ),
                _once(
                    entries.of("tag", tag) for tag in json.loads(tags) if name_key(tag)
                ),
                _once(
                    entries.of("collection", value.removeprefix("sidecar:"))
                    for value in json.loads(collections)
                    if value
                ),
                name,
            ),
        )


def _once(ids: Iterable[int | None]) -> str:
    return json.dumps(list(dict.fromkeys(ids)))
