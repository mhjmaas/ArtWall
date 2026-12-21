"""How fast the Curator works, by its latest works, and so how long it takes."""

from __future__ import annotations

import time
from collections import deque

# The latest works that tell the pace.
LATEST = 20


class Pace:
    """The time that the latest works took together, also when several ran at the
    same time."""

    def __init__(self) -> None:
        self._works: deque[tuple[float, float]] = deque(maxlen=LATEST)

    def add(self, started: float) -> None:
        """Count a work that started then, by time.monotonic(), and is done now."""
        self._works.append((started, time.monotonic()))

    def forget(self) -> None:
        """Start over, such as after a pause, which says nothing about the pace."""
        self._works.clear()

    def seconds_a_work(self) -> float | None:
        """Return how many seconds a work takes, or None before the first one."""
        if not self._works:
            return None
        began = min(started for started, _ in self._works)
        ended = max(finished for _, finished in self._works)
        return max(ended - began, 0.0) / len(self._works)
