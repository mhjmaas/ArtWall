"""Work that nobody waits for, on a thread of its own."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


class BackgroundTask:
    """Do the same work at the start and after every request, once at a time."""

    def __init__(self, name: str, work: Callable[[], object]) -> None:
        self._work = work
        self._wanted = threading.Event()
        self._stopping = False
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)

    def start(self) -> None:
        """Start the thread, and the work for the first time."""
        self.request()
        self._thread.start()

    def request(self) -> None:
        """Ask for the work again. Requests during the work count as one."""
        self._wanted.set()

    def close(self) -> None:
        """Stop after the work that is going on, without waiting long for it."""
        self._stopping = True
        self._wanted.set()
        self._thread.join(timeout=1)

    def _run(self) -> None:
        while self._wanted.wait() and not self._stopping:
            self._wanted.clear()
            try:
                self._work()
            except Exception:  # The next request is another chance.
                logger.exception("%s failed", self._thread.name)
