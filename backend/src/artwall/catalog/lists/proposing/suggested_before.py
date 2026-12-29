"""What the Curator hears of what it suggested for the lists before."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from artwall.artworks.starter_lists import ListName
from artwall.languages.offered import ENGLISH

MOST_TOLD = 100
"""How many of the latest names of a list the Curator is told of at most, of those that
wait and of those that were dismissed."""


@dataclass(frozen=True)
class SuggestedBefore:
    """The names that the Curator suggested before, by list."""

    waiting: dict[ListName, list[str]] = field(default_factory=dict)
    dismissed: dict[ListName, list[str]] = field(default_factory=dict)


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
