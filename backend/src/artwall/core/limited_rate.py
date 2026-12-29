"""Doing something at most once in a while, however often it is asked for."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from artwall.core.busy_database import can_pass
from artwall.core.repeated_failure import RepeatedFailure

logger = logging.getLogger(__name__)

MOST_SECONDS = 60.0
"""After failures it waits longer each time, up to this long."""


class LimitedRate:
    """Do the work at once when asked, and then at most once in every period: what
    is asked for meanwhile is done together at the end of the period. Work that is owed
    is asked for again when it fails because of what can pass, such as a busy
    catalog."""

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
        self._failure = RepeatedFailure(logger, "Work at a limited rate failed")
        self._asked = False
        self._running: asyncio.Task[None] | None = None

    def ask(self) -> None:
        """Have the work done, now or at the end of the period."""
        self._asked = True
        if self._running is None:
            self._running = asyncio.create_task(self._run())

    async def _run(self) -> None:
        seconds = self._seconds
        try:
            while self._asked:
                self._asked = False
                try:
                    await self._work()
                    seconds = self._seconds
                # The next time may work; the log tells why.
                except Exception as error:  # noqa: BLE001
                    self._failure.tell(error)
                    self._asked |= self._is_owed and can_pass(error)
                    seconds = max(self._seconds, min(2 * seconds, MOST_SECONDS))
                await asyncio.sleep(seconds)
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
