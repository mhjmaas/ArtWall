"""Reading and switching the language of the catalog, in its database."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from artwall.catalog.lists.texts import show_texts
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot, snapshot_version
from artwall.catalog.texts.language import (
    note_switch,
    set_shown_language,
    shown_language,
)
from artwall.catalog.translating.lacking import CAN_BE_TRANSLATED
from artwall.core.database import connect_database
from artwall.languages.offered import ENGLISH


@dataclass(frozen=True)
class ShownLanguage:
    """The language that a snapshot of the catalog shows its names in."""

    snapshot: int
    language: str


NOTHING_SHOWN = ShownLanguage(-1, ENGLISH)
"""Before anybody read the catalog."""


class CatalogLanguage:
    """The language in the same SQLite database as the names that follow it."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    def shown(self) -> ShownLanguage:
        """Return the language, with the snapshot that it is of."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            return ShownLanguage(
                snapshot_version(connection), shown_language(connection)
            )

    def show_in(self, language: str, keep: Callable[[], None] = lambda: None) -> bool:
        """Show all names and texts in a language, as a new snapshot, and tell whether
        that is another one than before. No work is written: works point to entries, and
        what shows of their texts is worked out while reading.

        The choice is kept in the same turn. When that fails, nothing changes."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            keep()
            if shown_language(connection) == language:
                return False
            set_shown_language(connection, language)
            if connection.execute(
                f"SELECT 1 FROM artworks WHERE {CAN_BE_TRANSLATED} LIMIT 1"
            ).fetchone():
                note_switch(connection)
            show_texts(connection)
            advance_snapshot(connection)
            return True
