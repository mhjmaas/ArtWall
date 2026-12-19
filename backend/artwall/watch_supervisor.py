"""Background supervision for a filesystem observer."""

from __future__ import annotations

import threading
from collections.abc import Callable


class WatchSupervisor:
    """Periodically reconcile an observer without scanning the catalog."""

    def __init__(
        self,
        reconcile: Callable[[], object],
        interval_seconds: float = 1.0,
    ) -> None:
        self._reconcile = reconcile
        self._interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="artwall-watcher-supervisor",
            daemon=True,
        )
        self._started = False

    def start(self) -> None:
        """Start supervising the observer."""
        if self._started:
            return
        self._started = True
        self._thread.start()

    def close(self) -> None:
        """Stop supervision and release the supervisor thread."""
        self._stop.set()
        if self._started:
            self._thread.join(timeout=1)

    def _run(self) -> None:
        while not self._stop.wait(self._interval_seconds):
            self._reconcile()
