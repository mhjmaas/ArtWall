"""Making the catalog as new while Artwall runs, with a copy of what was in it."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from artwall.catalog.codec import ARTWORK_TABLES
from artwall.catalog.schema import create_tables, initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.core.database import connect_database, save_copy

COPY_NAME = "catalog-before-start-over.sqlite3"

# Whether the catalog has anything that a scan of the same art would not give.
_HOLDS_WORK = """
SELECT EXISTS (SELECT 1 FROM saved_searches)
    OR EXISTS (SELECT 1 FROM folder_marks)
    OR EXISTS (SELECT 1 FROM earlier_names)
    OR EXISTS (SELECT 1 FROM kept_apart)
    OR EXISTS (SELECT 1 FROM artwork_entries WHERE taken_off OR origin LIKE '%"user"%')
    OR EXISTS (SELECT 1 FROM artwork_texts WHERE origin LIKE '%"user"%')
    OR EXISTS (SELECT 1 FROM list_proposal)
    OR EXISTS (SELECT 1 FROM list_suggestions)
    OR EXISTS (SELECT 1 FROM list_entries WHERE by_user)
""" + "".join(
    f"""
    OR EXISTS (
        SELECT 1 FROM {table}
        WHERE favorite
            OR curation_status NOT IN ('not-curated', 'waiting')
            OR origins LIKE '%"user"%'
    )
"""
    for table in ARTWORK_TABLES
)


class CatalogNotEmptiedError(Exception):
    """The catalog could not be emptied, and is as it was."""


def empty_database(data_dir: Path, db_path: Path) -> None:
    """Make the catalog as new, after saving a copy of it.

    The copy takes the place of an earlier one, unless nobody did anything since the
    catalog was emptied: then the earlier one is what a user may want back. Everybody
    who has the catalog open goes on with the empty one, and sees by its snapshot
    number, which goes on, that it changed. Raises CatalogNotEmptiedError.
    """
    initialize_database(data_dir, db_path)
    copy = data_dir / COPY_NAME
    try:
        with closing(sqlite3.connect(db_path, timeout=30)) as opened:
            (holds_work,) = opened.execute(_HOLDS_WORK).fetchone()
            if holds_work or not copy.exists():
                save_copy(opened, copy)
        with connect_database(data_dir, db_path) as connection:
            tables = connection.execute(
                "SELECT name FROM sqlite_master"
                " WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                " AND name NOT IN ('deletion_commits', 'shown_language')"
            ).fetchall()
            create_tables(
                connection,
                # No work is left from before a switch of the language.
                first="UPDATE shown_language SET switched = 0; "
                + " ".join(f'DROP TABLE "{table["name"]}";' for table in tables),
            )
            advance_snapshot(connection)
    except (OSError, sqlite3.Error) as error:
        raise CatalogNotEmptiedError from error
