"""What the Curator suggests that the lists lack, until the user adds or dismisses
it."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field

from artwall.artworks.name_order import name_order
from artwall.artworks.origins import CURATOR
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, find_starter
from artwall.catalog.codec import ARTWORK_TABLES
from artwall.catalog.lists.entries import LIST_NAMES, add_entry, find_entry
from artwall.catalog.lists.starters import add_starter_again
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.saving.curation import Suggested, with_suggested
from artwall.languages.offered import ENGLISH
from artwall.languages.telling import written_in

ProposedLists = dict[ListName, tuple["ProposedEntry", ...]]
MOST_TOLD = 100
"""How many of the latest names of a list the Curator is told of at most, of those that
wait and of those that were dismissed."""


@dataclass(frozen=True)
class ProposedEntry:
    """A style, tag, or collection that the Curator proposes."""

    name: str
    # What belongs here, in a sentence.
    description: str
    # Why it fits the art, such as "From the folder By Style / Impressionism".
    reason: str
    # It is one of the starter lists'.
    starter: bool
    # The works for which the Curator suggested it while curating.
    works: int = 0
    # That of the name and the description. A starter entry has its name in the one in
    # which the Curator was asked to write, whatever it wrote about it.
    language: str = ENGLISH
    reason_language: str = ENGLISH


@dataclass(frozen=True)
class SuggestedBefore:
    """The names that the Curator suggested before, by list."""

    waiting: dict[ListName, list[str]] = field(default_factory=dict)
    dismissed: dict[ListName, list[str]] = field(default_factory=dict)


def suggest(connection: sqlite3.Connection, lists: ProposedLists) -> int:
    """Suggest the entries that neither the lists nor the suggestions have, and return
    how many those are."""
    return sum(
        connection.execute(
            "INSERT INTO list_suggestions (list_name, name_key, name, description,"
            " reason, starter, dismissed, language, reason_language)"
            " VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)",
            (
                list_name,
                name_key(entry.name),
                entry.name,
                entry.description,
                entry.reason,
                entry.starter,
                entry.language,
                entry.reason_language,
            ),
        ).rowcount
        for list_name, entries in lists.items()
        for entry in entries
        if find_entry(connection, list_name, entry.name) is None
        and _key_of(connection, list_name, entry.name) is None
    )


def _key_of(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> str | None:
    """Return the key by which a suggestion waits or was dismissed, or None without one.
    A starter entry is the same one by its name in any language. Of any other, nobody
    knows what it is called elsewhere."""
    starter = find_starter(list_name, name)
    names = [name, *starter.names.values()] if starter else [name]
    keys = [name_key(one) for one in names]
    row = connection.execute(
        "SELECT name_key FROM list_suggestions WHERE list_name = ?"
        f" AND name_key IN ({', '.join('?' * len(keys))})"
        " ORDER BY dismissed DESC LIMIT 1",
        (list_name, *keys),
    ).fetchone()
    return None if row is None else row["name_key"]


def suggest_for_work(
    connection: sqlite3.Connection,
    suggested: Suggested,
    artwork_id: str,
    language: str,
) -> None:
    """Suggest an entry that the lists lack for a work, unless it was dismissed. The
    language is the one in which the Curator was asked to write."""
    list_name = suggested.list_name
    entry = ProposedEntry(
        suggested.name,
        suggested.description,
        "",
        find_starter(list_name, suggested.name) is not None,
        language=written_in(suggested.description, language),
    )
    suggest(connection, {list_name: (entry,)})
    key = _key_of(connection, list_name, suggested.name)
    connection.execute(
        "INSERT INTO list_suggestion_works (list_name, name_key, artwork_id)"
        " SELECT ?, ?, ? WHERE EXISTS (SELECT 1 FROM list_suggestions"
        " WHERE list_name = ? AND name_key = ? AND NOT dismissed)"
        " ON CONFLICT DO NOTHING",
        (list_name, key, artwork_id, list_name, key),
    )


def _give(
    connection: sqlite3.Connection, list_name: ListName, key: str, name: str
) -> None:
    """Give a new entry to the works for which the Curator suggested it."""
    for row in connection.execute(
        "DELETE FROM list_suggestion_works WHERE list_name = ? AND name_key = ?"
        " RETURNING artwork_id",
        (list_name, key),
    ).fetchall():
        for table in ARTWORK_TABLES:
            found = connection.execute(
                f"SELECT * FROM {table} WHERE id = ?", (row["artwork_id"],)
            ).fetchone()
            if found is not None:
                record = detailed_record(connection, found)
                update_record(
                    connection, with_suggested(record, list_name, name), table
                )


def copy_suggestions(
    connection: sqlite3.Connection, copied: Iterable[tuple[str, str]]
) -> None:
    """Suggest the same for the artworks that copies became, each after the one that
    it was a copy of."""
    connection.executemany(
        "INSERT OR IGNORE INTO list_suggestion_works (list_name, name_key, artwork_id)"
        " SELECT list_name, name_key, ? FROM list_suggestion_works"
        " WHERE artwork_id = ?",
        [(new, old) for old, new in copied],
    )


def follow_new_ids(connection: sqlite3.Connection) -> None:
    """Keep the suggestions for works that a scan found under another Artwork ID."""
    connection.execute(
        "UPDATE OR REPLACE list_suggestion_works SET artwork_id = (SELECT artwork_id"
        " FROM former_ids WHERE former_id = list_suggestion_works.artwork_id)"
        " WHERE artwork_id IN (SELECT former_id FROM former_ids)"
    )


def add_suggestion(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> bool:
    """Add a suggestion to its list, or tell that there is no such suggestion."""
    row = connection.execute(
        "DELETE FROM list_suggestions WHERE list_name = ? AND name_key = ?"
        " AND NOT dismissed RETURNING name, description, language",
        (list_name, name_key(name)),
    ).fetchone()
    if row is None:
        return False
    starter = find_starter(list_name, row["name"])
    if starter is None:
        add_entry(
            connection,
            list_name,
            row["name"],
            language=row["language"],
            origin=CURATOR,
            description=row["description"],
            by_user=True,
            beside_hidden=True,
        )
    elif find_entry(connection, list_name, row["name"]) is None:
        # It comes with its names in every language.
        add_starter_again(
            connection,
            list_name,
            starter,
            row["description"],
            row["language"],
            by_user=True,
        )
    entry = find_entry(connection, list_name, row["name"])
    if entry is not None:
        _give(connection, list_name, name_key(name), entry.name)
    return True


def dismiss_suggestion(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> bool:
    """Dismiss a suggestion for good, or tell that there is no such suggestion."""
    connection.execute(
        "DELETE FROM list_suggestion_works WHERE list_name = ? AND name_key = ?",
        (list_name, name_key(name)),
    )
    return bool(
        connection.execute(
            "UPDATE list_suggestions SET dismissed = 1"
            " WHERE list_name = ? AND name_key = ? AND NOT dismissed",
            (list_name, name_key(name)),
        ).rowcount
    )


def waiting_suggestions(connection: sqlite3.Connection) -> ProposedLists:
    """Return the suggestions that wait for the user, in the order of their names."""
    found: dict[ListName, list[ProposedEntry]] = {name: [] for name in LIST_NAMES}
    rows = connection.execute(
        "SELECT *, (SELECT count(*) FROM list_suggestion_works AS one"
        " JOIN artworks ON artworks.id = one.artwork_id"
        " WHERE one.list_name = suggested.list_name"
        " AND one.name_key = suggested.name_key) AS works"
        " FROM list_suggestions AS suggested WHERE NOT dismissed"
    )
    for row in sorted(rows, key=lambda one: name_order(one["name"])):
        found[row["list_name"]].append(
            ProposedEntry(
                row["name"],
                row["description"],
                row["reason"],
                bool(row["starter"]),
                row["works"],
                row["language"],
                row["reason_language"],
            )
        )
    return {name: tuple(entries) for name, entries in found.items()}


def suggested_before(connection: sqlite3.Connection, language: str) -> SuggestedBefore:
    """Return what the Curator, which writes in a language, has to know that it suggested
    before, the latest first.

    That is nothing while everything is in English: it then goes on as it did when
    Artwall spoke only that."""
    rows = connection.execute(
        "SELECT list_name, name, dismissed, language FROM list_suggestions"
        " ORDER BY rowid DESC"
    ).fetchall()
    found = SuggestedBefore()
    if {language, *(row["language"] for row in rows)} == {ENGLISH}:
        return found
    for row in rows:
        before = found.dismissed if row["dismissed"] else found.waiting
        names = before.setdefault(row["list_name"], [])
        if len(names) < MOST_TOLD:
            names.append(row["name"])
    return found
