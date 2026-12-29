"""Doing something at most once in a while, however often it is asked for."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


class LimitedRate:
    """Do the work at once when asked, and then at most once in every period: what
    is asked for meanwhile is done together at the end of the period. Work that is owed
    is asked for again when it fails."""

    def __init__(
        self,
        work: Callable[[], Awaitable[None]],
        seconds: float,
        *,
        is_owed: bool = False,
    ) -> None:
        self._work = work
        self._seconds = seconds
        self._is_owed = is_owed
        self._asked = False
        self._running: asyncio.Task[None] | None = None

    def ask(self) -> None:
        """Have the work done, now or at the end of the period."""
        self._asked = True
        if self._running is None:
            self._running = asyncio.create_task(self._run())

    async def _run(self) -> None:
        try:
            while self._asked:
                self._asked = False
                try:
                    await self._work()
                except Exception:  # The next time may work; the log tells why.
                    logger.exception("Work at a limited rate failed")
                    self._asked |= self._is_owed
                await asyncio.sleep(self._seconds)
        finally:
            self._running = None

    async def flush(self) -> None:
        """Do what was asked for and not done yet, now, as Artwall stops."""
        if self._running is not None:
            self._running.cancel()
            await asyncio.gather(self._running, return_exceptions=True)
        if self._asked:
            self._asked = False
            await self._work()
