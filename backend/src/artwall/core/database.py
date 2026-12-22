"""SQLite connection handling shared by catalog-backed stores."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path


@contextmanager
def connect_database(data_dir: Path, db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open a catalog database connection and commit or roll it back."""
    data_dir.mkdir(parents=True, exist_ok=True)
    # Publishing a scan of a large library takes several seconds, and an edit that is
    # saved meanwhile has to wait for it.
    connection = sqlite3.connect(db_path, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def save_copy(connection: sqlite3.Connection, copy: Path) -> None:
    """Copy the database, in place of an earlier copy once the new one is complete."""
    new = copy.with_suffix(".new")
    new.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(new)) as target:
            connection.backup(target)
        os.replace(new, copy)
    finally:
        new.unlink(missing_ok=True)
