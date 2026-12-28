"""Taking turns to ask a source: within its limits, and the user before the Curator.

A request waits for its turn instead of being refused. Only a user who asks while the
source has said that it is busy hears so at once, because a user should not wait for
minutes without knowing why.
"""

from __future__ import annotations

import asyncio
import heapq
import itertools
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from enum import IntEnum

from artwall.lookup.sources.source import Limits

FIRST_BUSY_SECONDS = 5.0
"""How long to wait after the first busy answer that does not say how long."""
MAX_BUSY_SECONDS = 600.0
MAX_RETRY_AFTER_SECONDS = 3_600.0
"""A source that asks for longer is asked again after this, and may say so again."""


class Priority(IntEnum):
    """Who asks. A lower one goes first."""

    BY_HAND = 0
    """A user who waits for the answer."""
    CURATOR = 1


class BusyError(Exception):
    """The source asked Artwall to wait, and a user is asking."""

    def __init__(self, seconds: float) -> None:
        super().__init__(f"busy for {seconds:.0f} seconds")
        self.seconds = seconds


class Pacer:
    """Gives the turns for one source, or for sites that share one limit."""

    def __init__(self, limits: Limits) -> None:
        self._limits = limits
        self._changed = asyncio.Condition()
        self._waiting: list[tuple[int, int]] = []
        self._tickets = itertools.count()
        self._running = 0
        self._next_start = 0.0
        self._busy_until = 0.0
        self._busy_answers = 0

    @property
    def limits(self) -> Limits:
        """What the source takes."""
        return self._limits

    def change(self, limits: Limits) -> None:
        """Follow settings that changed. A request that waits sees them next."""
        self._limits = limits

    @asynccontextmanager
    async def turn(
        self, priority: Priority, *, waits: bool | None = None
    ) -> AsyncIterator[None]:
        """Wait for a turn, and keep it while asking.

        While the source is busy, it raises BusyError for a user, and the Curator
        waits, unless told otherwise.
        """
        await self._wait_for_turn(
            priority, priority is Priority.CURATOR if waits is None else waits
        )
        try:
            yield
        finally:
            async with self._changed:
                self._running -= 1
                self._changed.notify_all()

    def busy(self, retry_after: float | None) -> float:
        """Note that the source answered that it is busy. Return how long it is.

        Without a Retry-After, the wait doubles with each busy answer in a row.
        """
        if retry_after is None:
            seconds = min(
                FIRST_BUSY_SECONDS * 2 ** min(self._busy_answers, 10),
                MAX_BUSY_SECONDS,
            )
        else:
            seconds = min(max(retry_after, 0.0), MAX_RETRY_AFTER_SECONDS)
        self._busy_answers += 1
        # The latest answer tells best how long it is.
        self._busy_until = _now() + seconds
        return seconds

    def answered(self) -> None:
        """Note that the source answered, so that a next wait starts short again."""
        self._busy_answers = 0

    async def _wait_for_turn(self, priority: Priority, waits: bool) -> None:
        ticket = (int(priority), next(self._tickets))
        async with self._changed:
            heapq.heappush(self._waiting, ticket)
            try:
                while (wait := self._wait_before(ticket, waits)) is None or wait > 0:
                    try:
                        async with asyncio.timeout(wait):
                            await self._changed.wait()
                    except TimeoutError:
                        pass  # It is time to look again.
            except BaseException:
                self._waiting.remove(ticket)
                heapq.heapify(self._waiting)
                self._changed.notify_all()
                raise
            heapq.heappop(self._waiting)
            self._running += 1
            self._next_start = _now() + 60 / self._limits.per_minute
            self._changed.notify_all()

    def _wait_before(self, ticket: tuple[int, int], waits: bool) -> float | None:
        """Return how long to wait for the turn, or None to wait for a change."""
        now = _now()
        if self._busy_until > now and not waits:
            raise BusyError(self._busy_until - now)
        if self._waiting[0] != ticket or self._running >= self._limits.at_once:
            return None
        return max(self._busy_until, self._next_start) - now


def _now() -> float:
    return asyncio.get_running_loop().time()


class Pacers:
    """One pacer for every source, for as long as Artwall runs."""

    def __init__(self) -> None:
        self._pacers: dict[str, Pacer] = {}

    def get(self, pool: str, limits: Limits) -> Pacer:
        """Return the pacer of a source or of sites that share one limit."""
        pacer = self._pacers.get(pool)
        if pacer is None:
            pacer = self._pacers[pool] = Pacer(limits)
        else:
            pacer.change(limits)
        return pacer

    def existing(self, pool: str) -> Pacer | None:
        """Return the pacer, if there is one already."""
        return self._pacers.get(pool)
