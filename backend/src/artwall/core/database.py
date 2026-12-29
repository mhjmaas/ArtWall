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


def change_mark(db_path: Path) -> tuple[int, bytes] | None:
    """Return what is another one after anybody wrote to a database, without opening it,
    or None when that is not known.

    It is the counter that SQLite keeps in the file (at 24, 4 bytes), which goes up with
    every transaction that writes. That is so without a write-ahead log, which a catalog
    never has. Read it before what it is to tell about: a transaction that ends meanwhile
    then only costs reading that again."""
    try:
        with db_path.open("rb") as file:
            header = file.read(28)
            inode = os.fstat(file.fileno()).st_ino
    except OSError:
        return None
    return None if len(header) < 28 else (inode, header[24:])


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
