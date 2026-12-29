"""The names that wait for the Curator to translate them for an order, many at once and
before its works, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable, Sequence
from typing import NamedTuple

from artwall.catalog.queue.places import CHOSEN
from artwall.catalog.translating.again import NOTHING, PartsOfEntries
from artwall.catalog.translating.failed import forget_failed_names, note_failed_names
from artwall.catalog.translating.names.lacking import texts_lacking
from artwall.catalog.translating.names.named import (
    EntryKey,
    ListedKey,
    key_from,
    stored_key,
)
from artwall.catalog.translating.steps import MOST_TRIES, NAME_WAITS

_AT_ONCE = {"artist": 50, "entry": 20, "suggestion": 15, "proposal": 15}
"""How many the Curator gets in one task: artists have only their names, entries a
sentence too, and what is proposed also a reason."""
_FEWER_EACH_TRY = 5
"""So many times fewer it gets of those that failed before, so that one that never works
costs the others nothing."""
_READY = f"{NAME_WAITS} AND language NOT IN (SELECT value FROM json_each(:fetching))"
"""The names whose turn it can be, once the sources were asked for the works of their
order."""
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
    *,
    again: PartsOfEntries = NOTHING,
) -> None:
    """Have names wait, those that are done or given up too, with what is to be made
    again of them. One that waits already keeps its place and its tries."""

    def parts(key: EntryKey) -> str | None:
        found = again.get(key.entry_id) if isinstance(key, ListedKey) else None
        return None if found is None else json.dumps(sorted(found))

    connection.executemany(
        "INSERT INTO names_to_translate"
        " (language, source, list_name, entry_id, name_key, added, again)"
        " VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO UPDATE"
        f" SET is_done = 0, tries = iif({NAME_WAITS}, tries, 0),"
        f" put_off = iif({NAME_WAITS}, put_off, 0),"
        f" added = iif({NAME_WAITS}, added, excluded.added),"
        " again = coalesce(excluded.again, again)",
        [(language, *stored_key(key), added, parts(key)) for key in names],
    )


def next_names(
    connection: sqlite3.Connection, fetching: Iterable[str]
) -> NextNames | None:
    """Return the names that go first, without those in a language in which the sources
    are still asked for the works of the order. Those with as many tries go together,
    and artists go first."""
    first = connection.execute(
        "SELECT added, language, put_off, tries, source,"
        " list_name = 'artist' AS is_artist FROM names_to_translate"
        f" WHERE NOT busy AND {_READY}"
        " ORDER BY added, language, put_off, tries, is_artist DESC, source LIMIT 1",
        {"fetching": json.dumps(list(fetching))},
    ).fetchone()
    if first is None:
        return None
    most = _AT_ONCE["artist" if first["is_artist"] else first["source"]]
    rows = connection.execute(
        "SELECT source, list_name, entry_id, name_key FROM names_to_translate"
        f" WHERE NOT busy AND {NAME_WAITS}"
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
    added: int | None = connection.execute(
        f"SELECT min(added) FROM names_to_translate WHERE {_READY}",
        {"fetching": json.dumps(list(fetching))},
    ).fetchone()[0]
    return added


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
    forget_failed_names(connection, names.language, done)
    _update(connection, names.language, left, "busy = 0, tries = tries + 1")
    now_failed = given_up(connection, names.language).intersection(left)
    if now_failed:
        keeps = _that_keep_theirs(connection, names.language, now_failed)
        note_failed_names(connection, names.language, now_failed - keeps)


def _that_keep_theirs(
    connection: sqlite3.Connection, language: str, keys: Collection[EntryKey]
) -> set[EntryKey]:
    """Return those of the names that lack nothing: they were only to be made again."""
    rows = connection.execute(
        "SELECT * FROM names_to_translate WHERE language = ? AND again IS NOT NULL",
        (language,),
    )
    made = {key_from(row) for row in rows}.intersection(keys)
    entries = [one.entry_id for one in made if isinstance(one, ListedKey)]
    lacking = {one.key for one in texts_lacking(connection, language, entries)}
    return made - lacking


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
            f" WHERE {NAME_WAITS} AND put_off = 0"
        )
    }


def any_waits(connection: sqlite3.Connection, names: TranslatingNames) -> bool:
    """Tell whether any of these names waits still."""
    return any(
        connection.execute(
            f"SELECT 1 FROM names_to_translate WHERE {NAME_WAITS} AND {_IS_ONE}",
            (names.language, *stored_key(key)),
        ).fetchone()
        for key in names.keys
    )


def count_names(connection: sqlite3.Connection, language: str | None = None) -> int:
    """Count the names that wait in a language, or in all of them."""
    count: int = connection.execute(
        f"SELECT count(*) FROM names_to_translate WHERE {NAME_WAITS}"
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
