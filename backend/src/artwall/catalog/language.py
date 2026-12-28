"""The language that the catalog shows its names in.

The choice itself is in a file of its own, which language_choice keeps. The catalog has it
too, so that whoever reads a snapshot gets the names, their order, and the language from
the same transaction.
"""

from __future__ import annotations

import sqlite3


def shown_language(connection: sqlite3.Connection) -> str:
    """Return the code of the language that names show in."""
    row = connection.execute("SELECT language FROM shown_language").fetchone()
    language: str = row["language"]
    return language


def set_shown_language(connection: sqlite3.Connection, language: str) -> None:
    """Change only what the catalog says about it. The names are up to the caller."""
    connection.execute("UPDATE shown_language SET language = ?", (language,))
