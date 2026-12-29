"""Bringing a catalog of an older Artwall to the present structure.

`docs/adr/0005-updates-keep-the-users-data.md` tells what an update has to do.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping
from contextlib import closing
from pathlib import Path

from artwall.catalog.upgrades.artist_entries import make_artists_entries
from artwall.catalog.upgrades.copies import combine_copies
from artwall.catalog.upgrades.entry_ids import give_entries_ids
from artwall.catalog.upgrades.entry_texts import give_entries_texts
from artwall.catalog.upgrades.label_codes import make_labels_codes
from artwall.catalog.upgrades.note_codes import split_notes
from artwall.catalog.upgrades.search_languages import search_every_title
from artwall.catalog.upgrades.step_codes import make_steps_codes
from artwall.catalog.upgrades.translation_orders import (
    add_names_to_translate,
    add_translation_orders,
    add_what_to_make_again,
    keep_what_came_of_orders,
    let_the_curator_translate,
)
from artwall.catalog.upgrades.work_texts import give_works_texts
from artwall.core.database import save_copy
from artwall.core.exceptions import StartError

Step = Callable[[sqlite3.Connection], None]
"""Changes the tables of one structure to those of the next, with what is in them. It
uses execute, because executescript would commit half an upgrade, which is refused."""

OLDEST_STRUCTURE = 9
"""The structure of the first release. Until that release it goes up together with
STRUCTURE_VERSION, and from then on it stays."""


def _add_file_names(connection: sqlite3.Connection) -> None:
    """Nothing is decided yet, so the next scan decides it."""
    connection.execute(
        "CREATE TABLE file_names ("
        " one INTEGER PRIMARY KEY CHECK (one = 1), reading INTEGER NOT NULL)"
    )


def _add_missing_artworks(connection: sqlite3.Connection) -> None:
    """Nothing is known of what went missing before."""
    connection.execute(
        """
        CREATE TABLE missing_artworks (
                id TEXT PRIMARY KEY,
                sha256 TEXT NOT NULL,
                relative_path TEXT NOT NULL,
                title TEXT NOT NULL,
                artist TEXT,
                year INTEGER,
                tags TEXT NOT NULL,
                collections TEXT NOT NULL,
                favorite INTEGER NOT NULL,
                width INTEGER,
                height INTEGER,
                orientation INTEGER,
                format TEXT,
                file_size INTEGER NOT NULL,
                modified_at REAL NOT NULL,
                catalog_order INTEGER NOT NULL DEFAULT 0,
                artist_key TEXT NOT NULL,
                period TEXT NOT NULL,
                tag_keys TEXT NOT NULL,
                search_text TEXT NOT NULL,
                style_key TEXT NOT NULL,
                kind TEXT NOT NULL,
                curation_status TEXT NOT NULL,
                style TEXT,
                folder_kind TEXT NOT NULL,
                removed_tags TEXT NOT NULL,
                removed_collections TEXT NOT NULL,
                origins TEXT NOT NULL,
                curators_notes TEXT,
                curator_steps TEXT NOT NULL DEFAULT '[]',
                curator_candidates TEXT NOT NULL DEFAULT '[]',
                description TEXT
        )
        """
    )
    connection.execute(
        "CREATE INDEX missing_artworks_sha256 ON missing_artworks (sha256)"
    )


def _add_match_not_confirmed(connection: sqlite3.Connection) -> None:
    """Nobody knows how the matches from before were found, so none gets the mark."""
    for table in ("artworks", "missing_artworks"):
        connection.execute(
            f"ALTER TABLE {table}"
            " ADD COLUMN match_not_confirmed INTEGER NOT NULL DEFAULT 0"
        )


def _add_deletion_commits(connection: sqlite3.Connection) -> None:
    """Keep durable markers for recovering interrupted deletions."""
    connection.execute(
        "CREATE TABLE deletion_commits ("
        " id TEXT PRIMARY KEY, artwork_id TEXT NOT NULL, sha256 TEXT NOT NULL)"
    )


def _add_kept_apart(connection: sqlite3.Connection) -> None:
    """Nobody was asked before whether two entries of one name are one."""
    connection.execute(
        "CREATE TABLE kept_apart ("
        " older INTEGER NOT NULL, younger INTEGER NOT NULL,"
        " PRIMARY KEY (older, younger)) WITHOUT ROWID"
    )


def _add_language_of_suggestions(connection: sqlite3.Connection) -> None:
    """The Curator only wrote in English before."""
    for column in ("language", "reason_language"):
        connection.execute(
            f"ALTER TABLE list_suggestions ADD COLUMN {column}"
            " TEXT NOT NULL DEFAULT 'en'"
        )


STEPS: Mapping[int, Step] = {
    9: _add_file_names,
    10: _add_missing_artworks,
    11: combine_copies,
    12: _add_match_not_confirmed,
    13: _add_deletion_commits,
    14: make_labels_codes,
    15: make_steps_codes,
    16: split_notes,
    17: give_entries_ids,
    18: give_entries_texts,
    19: make_artists_entries,
    20: give_works_texts,
    21: search_every_title,
    22: _add_kept_apart,
    23: _add_language_of_suggestions,
    24: add_translation_orders,
    25: let_the_curator_translate,
    26: add_names_to_translate,
    27: keep_what_came_of_orders,
    28: add_what_to_make_again,
}
"""The step away from each structure since the oldest."""

COPY_NAME = "catalog-before-upgrade.sqlite3"


class CatalogStructureError(StartError):
    """The catalog has a structure that this Artwall cannot use. It is left as it
    is."""


class CatalogUpgradeError(StartError):
    """An upgrade did not happen. The catalog is as it was."""


def refuse_newer(data_dir: Path) -> CatalogStructureError:
    """Return what to say about a catalog from a newer Artwall."""
    message = (
        f"The catalog in {data_dir} was made by a newer version of Artwall, and this"
        " one cannot use it. Nothing in it was changed. Update Artwall, or restore a"
        " copy of that folder from before the update."
    )
    copy = data_dir / COPY_NAME
    if copy.exists():
        message += f" The update saved a copy of the catalog as {copy}."
    return CatalogStructureError(message)


def refuse_unsupported(data_dir: Path) -> CatalogStructureError:
    """Return what to say about a catalog from before the first release."""
    return CatalogStructureError(
        f"The catalog in {data_dir} was made by a version of Artwall from before its"
        " first release, and this one cannot use it. Nothing in it was changed. Move"
        " that folder away and start Artwall again to scan your art into a new"
        " catalog. Favorites, saved searches, and edits stay behind in the old one."
    )


def upgrade_catalog(data_dir: Path, db_path: Path, structure: int) -> None:
    """Take every step to the given structure, or none. Saves a copy first."""
    copy = data_dir / COPY_NAME
    with closing(sqlite3.connect(db_path, timeout=30, isolation_level=None)) as opened:
        try:
            save_copy(opened, copy)
        except (OSError, sqlite3.Error) as error:
            raise CatalogUpgradeError(
                "This version of Artwall has to upgrade the catalog, and could not"
                f" save a copy of it first as {copy}: {error}. The catalog was not"
                " changed."
            ) from error
        opened.row_factory = sqlite3.Row
        try:
            # Nobody else may write between the reading of the structure and the end.
            opened.execute("BEGIN EXCLUSIVE")
            opened.set_authorizer(_no_commit)
            for older in range(_structure_of(opened), structure):
                STEPS[older](opened)
                opened.execute(f"PRAGMA application_id = {older + 1}")
            opened.set_authorizer(None)
            opened.execute("COMMIT")
        except Exception as error:  # A step can fail in any way.
            opened.set_authorizer(None)
            if opened.in_transaction:
                opened.execute("ROLLBACK")
            raise CatalogUpgradeError(
                "The catalog could not be upgraded for this version of Artwall:"
                f" {error}. The catalog in {data_dir} is as it was, and a copy of it"
                f" is {copy}. Go back to the version that you had, and report this."
            ) from error


def _no_commit(action: int, *_: str | None) -> int:
    ends = action == sqlite3.SQLITE_TRANSACTION
    return sqlite3.SQLITE_DENY if ends else sqlite3.SQLITE_OK


def _structure_of(connection: sqlite3.Connection) -> int:
    structure: int = connection.execute("PRAGMA application_id").fetchone()[0]
    return structure
