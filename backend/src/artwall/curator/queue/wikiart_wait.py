"""The works that need WikiArt, which answers only so many requests in an hour.

They stay in the queue, and are left out of it until WikiArt can be asked again. Then
they go first, as the earliest in the order. It is kept in memory only: after a
restart, a work is tried once more, and finds out again that it has to wait.
"""

from __future__ import annotations

from typing import Any

from artwall.curator.wikiart_hour import WikiArtHour


class WikiArtWait:
    """Which works need WikiArt, and until when they wait."""

    def __init__(self, hour: WikiArtHour | None) -> None:
        self._hour = hour
        self._works: set[str] = set()
        self._until: float | None = None
        """When WikiArt can be asked again, or None when it can be asked."""
        self._per_hour: int | None = None
        """How often WikiArt can be asked in an hour, as was known last."""

    def add(self, artwork_id: str) -> None:
        """A work found that it needs WikiArt."""
        self._works.add(artwork_id)

    def remove(self, artwork_ids: frozenset[str]) -> None:
        """These works are done, or a user asked for them now."""
        self._works -= artwork_ids

    def follow(self) -> None:
        """Follow how often WikiArt can be asked in an hour, and when it can be asked
        again. With WikiArt switched off, the works go on without it."""
        if self._hour is not None:
            self._per_hour = self._hour.per_hour()
            self._until = self._hour.spent_until()
        if self._per_hour is None:
            self._works.clear()

    @property
    def works(self) -> frozenset[str]:
        """The works that wait now."""
        return frozenset(self._works if self._until is not None else ())

    async def try_again(self) -> bool:
        """Find out whether WikiArt answers again, once for all works that waited, when
        only asking it tells. Return whether it was asked."""
        is_over = bool(self._works) and self._until is None
        return is_over and self._hour is not None and await self._hour.try_again()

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
