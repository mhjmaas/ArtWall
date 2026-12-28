"""What the Curator suggests that the lists lack, until the user adds or dismisses
it."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass

from artwall.artworks.name_order import name_order
from artwall.artworks.origins import CURATOR
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.codec import ARTWORK_TABLES
from artwall.catalog.lists.entries import LIST_NAMES, add_entry, find_entry
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.saving.curation import Suggested, with_suggested
from artwall.catalog.texts.language import shown_language

ProposedLists = dict[ListName, tuple["ProposedEntry", ...]]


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


def suggest(connection: sqlite3.Connection, lists: ProposedLists) -> int:
    """Suggest the entries that neither the lists nor the suggestions have."""
    return sum(
        connection.execute(
            "INSERT INTO list_suggestions (list_name, name_key, name, description,"
            " reason, starter, dismissed) VALUES (?, ?, ?, ?, ?, ?, 0)"
            " ON CONFLICT DO NOTHING",
            (
                list_name,
                name_key(entry.name),
                entry.name,
                entry.description,
                entry.reason,
                entry.starter,
            ),
        ).rowcount
        for list_name, entries in lists.items()
        for entry in entries
        if find_entry(connection, list_name, entry.name) is None
    )


def suggest_for_work(
    connection: sqlite3.Connection, suggested: Suggested, artwork_id: str
) -> None:
    """Suggest an entry that the lists lack for a work, unless it was dismissed."""
    list_name, key = suggested.list_name, name_key(suggested.name)
    entry = ProposedEntry(suggested.name, suggested.description, "", False)
    suggest(connection, {list_name: (entry,)})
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
        " AND NOT dismissed RETURNING name, description",
        (list_name, name_key(name)),
    ).fetchone()
    if row is None:
        return False
    add_entry(
        connection,
        list_name,
        row["name"],
        # The user read it, and wants it in the list that shows in this language.
        language=shown_language(connection),
        origin=CURATOR,
        description=row["description"],
        by_user=True,
        beside_hidden=True,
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
            )
        )
    return {name: tuple(entries) for name, entries in found.items()}
