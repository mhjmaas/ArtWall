"""The prints of the user's works, in a file of their own in the data directory.

They are not in the catalog, because they would make each copy of it as much larger.
Artwall can make them again, so a file that is damaged or from another version is made
anew.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from collections.abc import Callable, Collection, Iterator, Mapping
from pathlib import Path
from typing import TypeVar

from artwall.core.database import connect_database
from artwall.lookup.by_artist.likeness import is_print

logger = logging.getLogger(__name__)

NO_PICTURE = b""
"""Kept in place of a print, for a picture that cannot be read."""
_VERSION = 1
"""Raise it when prints are made in another way, or kept in another way."""
_READ_AT_ONCE = 100
_PAGE_BYTES = 32768
"""Only one print fits in a page of the usual size, which would waste half of it."""

_Done = TypeVar("_Done")


class PrintStore:
    """Keeps prints by the hash of what they are of. Safe to use from several
    threads."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._path = data_dir / "prints.sqlite3"
        self.on_emptied: Callable[[], None] = lambda: None
        """Told when the file was not right, so that the prints are made again."""
        # One at a time, so that nobody has the file open while it is made anew.
        self._lock = threading.Lock()

    def known(self) -> set[str]:
        """Return the hashes of all pictures that were looked at."""
        return self._with_file(
            lambda connection: {
                sha256 for (sha256,) in connection.execute("SELECT sha256 FROM prints")
            }
        )

    def put(self, prints: Mapping[str, bytes]) -> None:
        """Keep the prints of pictures."""
        self._with_file(
            lambda connection: connection.executemany(
                "INSERT OR REPLACE INTO prints (sha256, print) VALUES (?, ?)",
                prints.items(),
            )
        )

    def keep_only(self, live: Collection[str]) -> None:
        """Remove the prints of all other pictures."""
        gone = [(sha256,) for sha256 in self.known() if sha256 not in live]
        if gone:
            self._with_file(
                lambda connection: connection.executemany(
                    "DELETE FROM prints WHERE sha256 = ?", gone
                )
            )

    def batches(self) -> Iterator[list[tuple[str, bytes]]]:
        """Return all prints with their hashes, some at a time, because those of a large
        library take 180 MB. The file is free in between."""
        last = 0
        while True:

            def read(connection: sqlite3.Connection, after: int = last) -> list:
                return connection.execute(
                    "SELECT rowid, sha256, print FROM prints WHERE rowid > ?"
                    " ORDER BY rowid LIMIT ?",
                    (after, _READ_AT_ONCE),
                ).fetchall()

            rows = self._with_file(read)
            if not rows:
                return
            last = rows[-1][0]
            yield [(sha256, made) for _, sha256, made in rows if is_print(made)]

    def _with_file(self, work: Callable[[sqlite3.Connection], _Done]) -> _Done:
        with self._lock:
            try:
                return self._try(work)
            except sqlite3.DatabaseError as error:
                if isinstance(error, sqlite3.OperationalError) and (
                    error.sqlite_errorcode != sqlite3.SQLITE_ERROR
                ):
                    raise  # The disk is full, for example. The file may be right.
                # It is damaged, or its table is not there or not as it should be.
                logger.info("The prints are made anew, because of: %s", error)
                self._remove()
                self.on_emptied()
                return self._try(work)

    def _try(self, work: Callable[[sqlite3.Connection], _Done]) -> _Done:
        while True:
            with connect_database(self._data_dir, self._path) as connection:
                version = connection.execute("PRAGMA user_version").fetchone()[0]
                if version in (0, _VERSION):
                    if version == 0:
                        connection.execute(f"PRAGMA page_size = {_PAGE_BYTES}")
                        connection.execute(
                            "CREATE TABLE prints (sha256 TEXT PRIMARY KEY, print BLOB)"
                        )
                        connection.execute(f"PRAGMA user_version = {_VERSION}")
                    return work(connection)
            self._remove()

    def _remove(self) -> None:
        for path in (
            self._path,
            self._path.with_name(f"{self._path.name}-journal"),
        ):
            path.unlink(missing_ok=True)
