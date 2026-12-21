"""Background supervision for a filesystem observer and the files it watches."""

from __future__ import annotations

import threading
from collections.abc import Callable


class WatchSupervisor:
    """Do something again and again, with a pause after each time."""

    def __init__(
        self,
        reconcile: Callable[[], object],
        interval_seconds: float = 1.0,
        name: str = "artwall-watcher-supervisor",
    ) -> None:
        self._reconcile = reconcile
        self._interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name=name,
            daemon=True,
        )
        self._started = False

    def start(self) -> None:
        """Start supervising, after a first pause."""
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
