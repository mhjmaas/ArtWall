"""Bringing a catalog of an older Artwall to the present structure.

`docs/adr/0005-updates-keep-the-users-data.md` tells what an update has to do.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Callable, Mapping
from contextlib import closing
from pathlib import Path

from artwall.core.exceptions import StartError

Step = Callable[[sqlite3.Connection], None]
"""Changes the tables of one structure to those of the next, with what is in them. It
uses execute, because executescript would commit half an upgrade, which is refused."""

OLDEST_STRUCTURE = 9
"""The structure of the first release. Until that release it goes up together with
STRUCTURE_VERSION, and from then on it stays."""

STEPS: Mapping[int, Step] = {}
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
            _save_copy(opened, copy)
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


def _save_copy(connection: sqlite3.Connection, copy: Path) -> None:
    """Replace the copy of an earlier upgrade, once the new one is complete."""
    new = copy.with_suffix(".new")
    new.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(new)) as target:
            connection.backup(target)
        os.replace(new, copy)
    finally:
        new.unlink(missing_ok=True)
