"""Values that a catalog snapshot determines, worked out only once for each."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from typing import Generic, TypeVar

from artwall.catalog.snapshot import snapshot_version

T = TypeVar("T")


class SnapshotCache(Generic[T]):
    """Keep what was derived from the artworks of the latest catalog snapshot."""

    def __init__(self, derive: Callable[[sqlite3.Connection], T]) -> None:
        self._derive = derive
        self._latest: tuple[int, T] | None = None
        # Who asks while the value is worked out waits for it, and does not start
        # over beside it.
        self._lock = threading.Lock()

    def read(self, connection: sqlite3.Connection) -> T:
        """Return the value for the snapshot that the connection is reading."""
        version = snapshot_version(connection)
        with self._lock:
            latest = self._latest
            if latest is None or latest[0] != version:
                latest = (version, self._derive(connection))
                self._latest = latest
            return latest[1]
