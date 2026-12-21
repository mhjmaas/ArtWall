"""What the Curator suggests that the lists lack, until the user adds or dismisses
it."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.entries import LIST_NAMES, add_entry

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


def suggest(connection: sqlite3.Connection, lists: ProposedLists) -> int:
    """Suggest the entries that neither the lists nor the suggestions have."""
    return sum(
        connection.execute(
            "INSERT INTO list_suggestions (list_name, name_key, name, description,"
            " reason, starter, dismissed) SELECT ?, ?, ?, ?, ?, ?, 0"
            " WHERE NOT EXISTS (SELECT 1 FROM list_entries"
            " WHERE list_name = ? AND name_key = ?)"
            " ON CONFLICT DO NOTHING",
            (
                list_name,
                name_key(entry.name),
                entry.name,
                entry.description,
                entry.reason,
                entry.starter,
                list_name,
                name_key(entry.name),
            ),
        ).rowcount
        for list_name, entries in lists.items()
        for entry in entries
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
        connection, list_name, row["name"], description=row["description"], by_user=True
    )
    return True


def dismiss_suggestion(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> bool:
    """Dismiss a suggestion for good, or tell that there is no such suggestion."""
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
    for row in connection.execute(
        "SELECT * FROM list_suggestions WHERE NOT dismissed ORDER BY name_key"
    ):
        found[row["list_name"]].append(
            ProposedEntry(
                row["name"], row["description"], row["reason"], bool(row["starter"])
            )
        )
    return {name: tuple(entries) for name, entries in found.items()}
