"""SQLite connection handling shared by catalog-backed stores."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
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
