"""The works that need WikiArt, which answers only so many requests in an hour.

They stay in the queue, and are left out of it until WikiArt can be asked again. Then
they go first, as the earliest in the order. It is kept in memory only: after a
restart, a work finds out again that it has to wait.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any


class WikiArtWait:
    """Which works need WikiArt, and until when they wait."""

    def __init__(self, now: Callable[[], float] = time.time) -> None:
        self._now = now
        self._works: set[str] = set()
        self._until = 0.0
        self._per_hour: int | None = None
        """How often WikiArt can be asked in an hour, as was known last."""

    def add(self, artwork_id: str, until: float) -> None:
        """A work found that WikiArt cannot be asked before then."""
        self._works.add(artwork_id)
        self._until = until

    def remove(self, artwork_ids: frozenset[str]) -> None:
        """These works are done, or a user asked for them now."""
        self._works -= artwork_ids

    def follow(self, per_hour: int | None) -> None:
        """Follow how often WikiArt can be asked in an hour. With another limit the
        works try again, and with WikiArt switched off they go on without it."""
        if per_hour != self._per_hour:
            self._until = 0.0
        if per_hour is None:
            self._works.clear()
        self._per_hour = per_hour

    @property
    def works(self) -> frozenset[str]:
        """The works that wait now."""
        return frozenset(self._works if self._now() < self._until else ())

    def status(self) -> dict[str, Any] | None:
        """Tell how many works wait, and when WikiArt can be asked again, in seconds
        since 1970, or None when none waits."""
        if not (works := self.works):
            return None
        return {
            "works": len(works),
            "again_at": self._until,
            "per_hour": self._per_hour,
        }
