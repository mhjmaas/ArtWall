"""How fast the Curator works, by its latest works, and so how long it takes."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Hashable

# The latest works that tell the pace.
LATEST = 20


class Pace:
    """The time that the latest works took together, also when several ran at the
    same time. Its clock stands still while no work is busy, such as in a pause or
    until a user marks more art, which says nothing about the pace."""

    def __init__(self) -> None:
        self._works: deque[tuple[float, float]] = deque(maxlen=LATEST)
        self._busy: dict[Hashable, float] = {}
        """When each busy work started, by the clock."""
        self._before = 0.0
        """What the clock told when it last stood still."""
        self._going_since = 0.0

    def start(self, work: Hashable) -> None:
        """A work is busy from now on, until it is stopped."""
        if not self._busy:
            self._going_since = time.monotonic()
        self._busy[work] = self._clock()

    def count(self, work: Hashable) -> None:
        """Count a busy work, which is done now."""
        self._works.append((self._busy[work], self._clock()))

    def stop(self, work: Hashable) -> None:
        """A work is no longer busy, whether it is done or has to be tried again."""
        now = self._clock()
        del self._busy[work]
        if not self._busy:
            self._before = now

    def forget(self) -> None:
        """Start over, such as after the model did not answer, because waiting for
        that says nothing about the pace."""
        self._works.clear()

    def seconds_a_work(self) -> float | None:
        """Return how many seconds a work takes, or None before the first one."""
        if not self._works:
            return None
        began = min(started for started, _ in self._works)
        ended = max(finished for _, finished in self._works)
        return max(ended - began, 0.0) / len(self._works)

    def _clock(self) -> float:
        """Return for how many seconds any work was busy until now."""
        if not self._busy:
            return self._before
        return self._before + time.monotonic() - self._going_since
