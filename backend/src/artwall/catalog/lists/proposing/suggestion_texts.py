"""What the Curator's suggestions for the lists are in other languages than the one in
which it wrote them."""

from __future__ import annotations

import sqlite3
from collections import defaultdict

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.proposing.proposed import ProposedTexts


def read_suggestion_texts(
    connection: sqlite3.Connection,
) -> defaultdict[tuple[str, str], dict[str, ProposedTexts]]:
    """Return what suggestions are in other languages, by their lists and keys."""
    found: defaultdict[tuple[str, str], dict[str, ProposedTexts]] = defaultdict(dict)
    for row in connection.execute("SELECT * FROM list_suggestion_texts"):
        found[row["list_name"], row["name_key"]][row["language"]] = ProposedTexts(
            row["name"], row["description"], row["reason"]
        )
    return found


def keep_suggestion_texts(
    connection: sqlite3.Connection,
    list_name: ListName,
    key: str,
    language: str,
    texts: ProposedTexts,
) -> None:
    """Keep what a suggestion that waits is in a language, beside what the Curator wrote
    first."""
    connection.execute(
        "INSERT OR REPLACE INTO list_suggestion_texts (list_name, name_key, language,"
        " name, shown_key, description, reason) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            list_name,
            key,
            language,
            texts.name,
            texts.name and name_key(texts.name),
            texts.description,
            texts.reason,
        ),
    )


def forget_suggestion_texts(
    connection: sqlite3.Connection, list_name: ListName, key: str
) -> None:
    """Forget what a suggestion is in other languages, because it waits no more."""
    connection.execute(
        "DELETE FROM list_suggestion_texts WHERE list_name = ? AND name_key = ?",
        (list_name, key),
    )
