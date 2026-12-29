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
from artwall.catalog.lists.proposing.proposed import ProposedEntry, ProposedLists
from artwall.catalog.lists.proposing.suggestion_texts import (
    forget_suggestion_texts,
    read_suggestion_texts,
)
from artwall.catalog.lists.proposing.translated import give_translations
from artwall.catalog.lists.starters import add_starter_again
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.saving.curation import Suggested, with_suggested
from artwall.languages.offered import ENGLISH
from artwall.languages.telling import written_in

MOST_TOLD = 100
"""How many of the latest names of a list the Curator is told of at most, of those that
wait and of those that were dismissed."""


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
    connection: sqlite3.Connection,
    list_name: ListName,
    name: str,
    *,
    only_waiting: bool = False,
) -> str | None:
    """Return the key by which a suggestion waits or was dismissed, or only one that
    waits, or None without one. The one that the Curator called so first goes before
    those that are called so in another language: a starter entry by all of its names,
    and any other by what the Curator called it since."""
    starter = find_starter(list_name, name)
    names = [name, *starter.names.values()] if starter else [name]
    keys = [name_key(one) for one in names]
    marks = ", ".join("?" * len(keys))
    row = connection.execute(
        "SELECT name_key FROM list_suggestions AS one WHERE list_name = ?"
        f" AND (name_key IN ({marks}) OR EXISTS (SELECT 1"
        " FROM list_suggestion_texts AS other WHERE other.list_name = one.list_name"
        f" AND other.name_key = one.name_key AND shown_key IN ({marks})))"
        f"{' AND NOT dismissed' if only_waiting else ''}"
        " ORDER BY name_key = ? DESC, dismissed DESC LIMIT 1",
        (list_name, *keys, *keys, name_key(name)),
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
    """Add a suggestion to its list, by its first name or by the one that it shows, or
    tell that there is no such suggestion. It comes with its texts in every language,
    also when another entry is called the same in one of them: then there are two."""
    key = _key_of(connection, list_name, name, only_waiting=True)
    row = connection.execute(
        "SELECT * FROM list_suggestions WHERE list_name = ? AND name_key = ?"
        " AND NOT dismissed",
        (list_name, key),
    ).fetchone()
    if row is None or key is None:
        return False
    translations = read_suggestion_texts(connection)[list_name, key]
    connection.execute(
        "DELETE FROM list_suggestions WHERE list_name = ? AND name_key = ?",
        (list_name, key),
    )
    forget_suggestion_texts(connection, list_name, key)
    is_new = find_entry(connection, list_name, row["name"]) is None
    starter = find_starter(list_name, row["name"])
    if starter is None:
        is_new = add_entry(
            connection,
            list_name,
            row["name"],
            language=row["language"],
            origin=CURATOR,
            description=row["description"],
            by_user=True,
            beside_hidden=True,
        )
    elif is_new:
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
        # First to its works, because a translated name can be that of another entry.
        _give(connection, list_name, key, entry.name)
        if is_new:
            give_translations(connection, entry.id, row["language"], translations)
    return True


def dismiss_suggestion(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> bool:
    """Dismiss a suggestion for good, or tell that there is no such suggestion. It is
    known by its names in every language from then on."""
    key = _key_of(connection, list_name, name, only_waiting=True)
    connection.execute(
        "DELETE FROM list_suggestion_works WHERE list_name = ? AND name_key = ?",
        (list_name, key),
    )
    return bool(
        connection.execute(
            "UPDATE list_suggestions SET dismissed = 1"
            " WHERE list_name = ? AND name_key = ? AND NOT dismissed",
            (list_name, key),
        ).rowcount
    )


def waiting_suggestions(connection: sqlite3.Connection) -> ProposedLists:
    """Return the suggestions that wait for the user, as the Curator made them, with
    what they are in other languages."""
    translations = read_suggestion_texts(connection)
    found: dict[ListName, list[ProposedEntry]] = {name: [] for name in LIST_NAMES}
    rows = connection.execute(
        "SELECT *, (SELECT count(*) FROM list_suggestion_works AS one"
        " JOIN artworks ON artworks.id = one.artwork_id"
        " WHERE one.list_name = suggested.list_name"
        " AND one.name_key = suggested.name_key) AS works"
        " FROM list_suggestions AS suggested WHERE NOT dismissed ORDER BY name_key"
    )
    for row in rows:
        found[row["list_name"]].append(
            ProposedEntry(
                row["name"],
                row["description"],
                row["reason"],
                bool(row["starter"]),
                row["works"],
                row["language"],
                row["reason_language"],
                translations[row["list_name"], row["name_key"]],
            )
        )
    return {name: tuple(entries) for name, entries in found.items()}


ShownSuggestions = dict[ListName, list[tuple[ProposedEntry, str]]]
"""By list, each with the name that the Curator gave it first."""


def shown_suggestions(
    connection: sqlite3.Connection, language: str
) -> ShownSuggestions:
    """Return the suggestions that wait as they show in a language, in the order of
    their names, each with the name that the Curator gave it first, by which it is
    known."""
    return {
        list_name: sorted(
            ((one.shown_in(list_name, language), one.name) for one in entries),
            key=lambda one: name_order(one[0].name),
        )
        for list_name, entries in waiting_suggestions(connection).items()
    }


def suggested_before(connection: sqlite3.Connection, language: str) -> SuggestedBefore:
    """Return what the Curator, which writes in a language, has to know that it suggested
    before, the latest first.

    That is nothing while everything is in English: it then goes on as it did when
    Artwall spoke only that."""
    rows = connection.execute(
        "SELECT one.list_name, coalesce(other.name, one.name) AS name, dismissed,"
        " one.language FROM list_suggestions AS one"
        " LEFT JOIN list_suggestion_texts AS other ON (other.list_name, other.name_key,"
        " other.language) = (one.list_name, one.name_key, :language)"
        " ORDER BY one.rowid DESC",
        {"language": language},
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
