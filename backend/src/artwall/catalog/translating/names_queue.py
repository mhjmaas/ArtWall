"""The names that wait for the Curator to translate them for an order, many at once and
before its works, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from typing import NamedTuple

from artwall.catalog.queue.places import CHOSEN
from artwall.catalog.translating.failed import forget_failed_names, note_failed_names
from artwall.catalog.translating.named import EntryKey, key_from, stored_key

MOST_TRIES = 3
_AT_ONCE = {"artist": 50, "entry": 20, "suggestion": 15, "proposal": 15}
"""How many the Curator gets in one task: artists have only their names, entries a
sentence too, and what is proposed also a reason."""
_FEWER_EACH_TRY = 5
"""So many times fewer it gets of those that failed before, so that one that never works
costs the others nothing."""
_WAITS = f"NOT is_done AND tries < {MOST_TRIES}"
_IS_ONE = (
    "language = ? AND source = ? AND list_name = ? AND entry_id = ? AND name_key = ?"
)
_AFTER_THE_WORKS = 2**62
"""The place of names about which the model did not answer, among all that was added
together."""


class TranslatingNames(NamedTuple):
    """Names that the Curator is to translate now, in one task."""

    language: str
    keys: tuple[EntryKey, ...]


class NextNames(NamedTuple):
    """Names that go first of all names."""

    place: tuple[int, int, bool, int]
    """Where they are in the line of the queue."""
    names: TranslatingNames


def add_names(
    connection: sqlite3.Connection,
    language: str,
    names: Iterable[EntryKey],
    added: int,
) -> None:
    """Have names wait, those that are done or given up too. One that waits already
    keeps its place and its tries."""
    names = tuple(names)
    forget_failed_names(connection, language, names)
    connection.executemany(
        "INSERT INTO names_to_translate"
        " (language, source, list_name, entry_id, name_key, added)"
        " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT DO UPDATE"
        " SET is_done = 0, tries = 0, put_off = 0, added = excluded.added"
        f" WHERE NOT ({_WAITS})",
        [(language, *stored_key(key), added) for key in names],
    )


def next_names(
    connection: sqlite3.Connection, fetching: Iterable[str]
) -> NextNames | None:
    """Return the names that go first, without those in a language in which the sources
    are still asked for the works of the order. Those with as many tries go together,
    and artists go first."""
    left_out = set(fetching)
    groups = connection.execute(
        "SELECT DISTINCT added, language, put_off, tries, source,"
        " list_name = 'artist' AS is_artist FROM names_to_translate"
        f" WHERE NOT busy AND {_WAITS}"
        " ORDER BY added, language, put_off, tries, is_artist DESC, source"
    )
    first = next((one for one in groups if one["language"] not in left_out), None)
    if first is None:
        return None
    most = _AT_ONCE["artist" if first["is_artist"] else first["source"]]
    rows = connection.execute(
        "SELECT source, list_name, entry_id, name_key FROM names_to_translate"
        f" WHERE NOT busy AND {_WAITS}"
        " AND added = :added AND language = :language AND tries = :tries"
        " AND put_off = :put_off"
        " AND source = :source AND (list_name = 'artist') = :is_artist"
        " ORDER BY list_name, entry_id, name_key LIMIT :most",
        {**dict(first), "most": max(1, most // _FEWER_EACH_TRY ** first["tries"])},
    ).fetchall()
    among_them = _AFTER_THE_WORKS if first["put_off"] else 0
    return NextNames(
        (CHOSEN, first["added"], True, among_them),
        TranslatingNames(first["language"], tuple(key_from(row) for row in rows)),
    )


def first_added(connection: sqlite3.Connection, fetching: Iterable[str]) -> int | None:
    """Return when the names that go first were added, busy ones too, without those in a
    language in which the sources are still asked."""
    left_out = set(fetching)
    rows = connection.execute(
        f"SELECT added, language FROM names_to_translate WHERE {_WAITS}"
        " GROUP BY added, language ORDER BY added"
    )
    return next((added for added, one in rows if one not in left_out), None)


def mark_names_busy(connection: sqlite3.Connection, names: TranslatingNames) -> None:
    """Keep that the Curator translates these now."""
    _update(connection, names.language, names.keys, "busy = 1")


def release_names(
    connection: sqlite3.Connection, names: TranslatingNames, *, put_off: bool = False
) -> None:
    """Let busy names wait again, as they were or after the others."""
    change = f"busy = 0, put_off = put_off + {int(put_off)}"
    _update(connection, names.language, names.keys, change)


def release_all_names(connection: sqlite3.Connection) -> None:
    """Let all busy names wait again."""
    connection.execute("UPDATE names_to_translate SET busy = 0 WHERE busy")


def settle_names(
    connection: sqlite3.Connection, names: TranslatingNames, left: Sequence[EntryKey]
) -> None:
    """Be done with the names that a task was about, and count a failed try of those
    that it left. All of them stay until the order ends, which counts them, and those
    that failed for the last time are kept beyond it."""
    done = [one for one in names.keys if one not in set(left)]
    _update(connection, names.language, done, "busy = 0, is_done = 1")
    _update(connection, names.language, left, "busy = 0, tries = tries + 1")
    now_failed = given_up(connection, names.language)
    note_failed_names(
        connection, names.language, (one for one in left if one in now_failed)
    )


def _update(
    connection: sqlite3.Connection, language: str, keys: Iterable[EntryKey], change: str
) -> None:
    connection.executemany(
        f"UPDATE names_to_translate SET {change} WHERE {_IS_ONE}",
        [(language, *stored_key(key)) for key in keys],
    )


def languages_with_names(connection: sqlite3.Connection) -> set[str]:
    """Return the languages in which names still wait, also those that are busy, and for
    which the works of an order wait. Those about which the model did not answer hold up
    no work."""
    return {
        language
        for (language,) in connection.execute(
            "SELECT DISTINCT language FROM names_to_translate"
            f" WHERE {_WAITS} AND put_off = 0"
        )
    }


def any_waits(connection: sqlite3.Connection, names: TranslatingNames) -> bool:
    """Tell whether any of these names waits still."""
    return any(
        connection.execute(
            f"SELECT 1 FROM names_to_translate WHERE {_WAITS} AND {_IS_ONE}",
            (names.language, *stored_key(key)),
        ).fetchone()
        for key in names.keys
    )


def count_names(connection: sqlite3.Connection, language: str | None = None) -> int:
    """Count the names that wait in a language, or in all of them."""
    count: int = connection.execute(
        f"SELECT count(*) FROM names_to_translate WHERE {_WAITS}"
        " AND (:language IS NULL OR language = :language)",
        {"language": language},
    ).fetchone()[0]
    return count


def count_in_order(connection: sqlite3.Connection, language: str) -> int:
    """Count the names of an order, also those that are done or given up."""
    count: int = connection.execute(
        "SELECT count(*) FROM names_to_translate WHERE language = ?", (language,)
    ).fetchone()[0]
    return count


def given_up(connection: sqlite3.Connection, language: str) -> set[EntryKey]:
    """Return the names that an order asked for as often as it may."""
    rows = connection.execute(
        "SELECT * FROM names_to_translate WHERE language = ? AND NOT is_done"
        " AND tries >= ?",
        (language, MOST_TRIES),
    )
    return {key_from(row) for row in rows}
