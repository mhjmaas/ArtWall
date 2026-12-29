"""The names that wait for the Curator to translate them for an order, many at once and
before its works, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from typing import NamedTuple, cast, get_args

from artwall.artworks.starter_lists import EntryType, ListName
from artwall.catalog.queue.places import CHOSEN
from artwall.catalog.translating.names import EntryKey, ProposedKey

MOST_TRIES = 3
_AT_ONCE = {"artist": 50, "entry": 20, "suggestion": 15, "proposal": 15}
"""How many the Curator gets in one task: artists have only their names, entries a
sentence too, and what is proposed also a reason."""
_FEWER_EACH_TRY = 5
"""So many times fewer it gets of those that failed before, so that one that never works
costs the others nothing."""


class TranslatingNames(NamedTuple):
    """Names that the Curator is to translate now, in one task."""

    language: str
    keys: tuple[EntryKey, ...]


def add_names(
    connection: sqlite3.Connection,
    language: str,
    names: Iterable[tuple[EntryType, EntryKey]],
    added: int,
) -> None:
    """Have names wait, each with new tries. One that waits already keeps its place."""
    connection.executemany(
        "INSERT INTO names_to_translate (language, source, list_name, name, added)"
        " VALUES (?, ?, ?, ?, ?) ON CONFLICT DO UPDATE SET tries = 0",
        [(language, *_stored(kind, key), added) for kind, key in names],
    )


def _stored(kind: EntryType, key: EntryKey) -> tuple[str, str, str]:
    if isinstance(key, int):
        return "entry", kind, str(key)
    return key


def _key_from(row: sqlite3.Row) -> EntryKey:
    if row["source"] == "entry":
        return int(row["name"])
    source = cast(str, row["source"])
    assert source in ("suggestion", "proposal")
    list_name = cast(ListName, row["list_name"])
    assert list_name in get_args(ListName)
    return ProposedKey(source, list_name, row["name"])


def next_names(
    connection: sqlite3.Connection, fetching: Iterable[str]
) -> tuple[tuple[int, int], TranslatingNames] | None:
    """Return the names that go first, with their place in the queue and when they were
    added there, without those in a language in which the sources are still asked for
    the works of the order. Those with as many tries go together, and artists go
    first."""
    left_out = set(fetching)
    first = next(
        (
            row
            for row in connection.execute(
                "SELECT DISTINCT added, language, put_off, tries, source,"
                " list_name = 'artist' AS is_artist FROM names_to_translate WHERE NOT busy AND tries < ?"
                " ORDER BY added, language, put_off, tries, is_artist DESC, source",
                (MOST_TRIES,),
            )
            if row["language"] not in left_out
        ),
        None,
    )
    if first is None:
        return None
    most = _AT_ONCE["artist" if first["is_artist"] else first["source"]]
    rows = connection.execute(
        "SELECT source, list_name, name FROM names_to_translate WHERE NOT busy"
        " AND added = :added AND language = :language AND tries = :tries"
        " AND put_off = :put_off"
        " AND source = :source AND (list_name = 'artist') = :is_artist"
        " ORDER BY list_name, name LIMIT :most",
        {**dict(first), "most": max(1, most // _FEWER_EACH_TRY ** first["tries"])},
    ).fetchall()
    names = TranslatingNames(first["language"], tuple(_key_from(row) for row in rows))
    return (CHOSEN, first["added"]), names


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
    """Take out the names that a task was about, and count a failed try of those that it
    left."""
    failed = set(left)
    _update(connection, names.language, failed, "busy = 0, tries = tries + 1")
    connection.executemany(
        f"DELETE FROM names_to_translate WHERE {_IS_ONE}",
        _values(names.language, [one for one in names.keys if one not in failed]),
    )


_IS_ONE = (
    "language = ? AND source = ? AND (list_name = ? OR source = 'entry') AND name = ?"
)


def _values(language: str, keys: Iterable[EntryKey]) -> list[tuple[str, ...]]:
    # Nobody needs to know the list of an entry, which its ID tells already.
    return [(language, *_stored("artist", key)) for key in keys]


def _update(
    connection: sqlite3.Connection, language: str, keys: Iterable[EntryKey], change: str
) -> None:
    connection.executemany(
        f"UPDATE names_to_translate SET {change} WHERE {_IS_ONE}",
        _values(language, keys),
    )


def languages_with_names(connection: sqlite3.Connection) -> set[str]:
    """Return the languages in which names still wait, also those that are busy, and for
    which the works of an order wait. Those about which the model did not answer hold up
    no work: when it answers about that, the names themselves are to blame."""
    return {
        language
        for (language,) in connection.execute(
            "SELECT DISTINCT language FROM names_to_translate WHERE tries < ?"
            " AND put_off = 0",
            (MOST_TRIES,),
        )
    }


def count_names(connection: sqlite3.Connection, language: str | None = None) -> int:
    """Count the names that wait in a language, or in all of them."""
    count: int = connection.execute(
        "SELECT count(*) FROM names_to_translate WHERE tries < :most"
        " AND (:language IS NULL OR language = :language)",
        {"most": MOST_TRIES, "language": language},
    ).fetchone()[0]
    return count


def given_up(connection: sqlite3.Connection, language: str) -> set[int]:
    """Return the entries, by ID, that an order asked for as often as it may."""
    return {
        int(name)
        for (name,) in connection.execute(
            "SELECT name FROM names_to_translate WHERE language = ?"
            " AND source = 'entry' AND tries >= ?",
            (language, MOST_TRIES),
        )
    }
