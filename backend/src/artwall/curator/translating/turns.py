"""Taking the turns of the orders for translations: asking a source for some works, what
becomes of those without an answer, and letting open walls follow what was found."""

from __future__ import annotations

import asyncio
import time
from collections import Counter
from collections.abc import Callable

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.store import Catalog
from artwall.catalog.translating.turns import Turn
from artwall.core.busy_database import can_pass
from artwall.curator.translating.fetching import (
    ChangedMeanwhileError,
    Fetched,
    Fetching,
)
from artwall.lookup.sources.source import Source

FOLLOW_SECONDS = 10.0
"""Open walls and the filter counts follow what is found at most this often: an order
for the works of museums can take hours."""
RETRY_SECONDS = (10.0, 60.0)
"""How long it waits each time that a source did not answer, before it asks again."""
MOST_IN_A_ROW = len(RETRY_SECONDS) + 1
"""After this many times, nothing that is left for the source would get an answer."""


class Turns:
    """Takes one turn after the other, and keeps what runs only now."""

    def __init__(
        self, catalog: Catalog, fetching: Fetching, on_changed: Callable[[], None]
    ) -> None:
        self._catalog = catalog
        self._store = catalog.translations
        self._fetching = fetching
        self._on_changed = on_changed
        self._silent: Counter[str] = Counter()
        self._is_unpublished = False
        self._published_at = 0.0

    def begin(self) -> None:
        """Expect an answer of every source again."""
        self._silent.clear()

    async def take(self, turn: Turn, source: Source) -> None:
        """Ask for some works, and keep what came of that."""
        try:
            fetched = await self._fetching.fetch(turn, source)
        except asyncio.CancelledError:
            # What a thread is saving is saved all the same.
            self._is_unpublished = True
            raise
        except ChangedMeanwhileError:
            return  # The next turn is without it.
        except Exception as error:
            if can_pass(error):
                raise
            # Or the same turn would come back for ever.
            fetched = Fetched()
            fetched.fail([one.work for one in turn.to_ask], error)
        self._is_unpublished |= fetched.changed
        if fetched.went_wrong:
            await self._failed(turn, fetched.went_wrong, None)
        if fetched.has_answer:
            del self._silent[source.id]
            if fetched.unanswered:
                await self._failed(turn, fetched.unanswered, source.name)
        else:
            await self._wait_for(source, turn, fetched.unanswered)
        if time.monotonic() - self._published_at >= FOLLOW_SECONDS:
            await self.publish()

    async def _failed(
        self,
        turn: Turn,
        works: list[int],
        source: str | None,
        *,
        all_of_step: bool = False,
    ) -> None:
        await run_in_threadpool(
            lambda: self._store.note_failed(
                turn.language,
                works,
                source,
                self._fetching.could_ask(),
                all_of_step=all_of_step,
            )
        )

    async def _wait_for(self, source: Source, turn: Turn, works: list[int]) -> None:
        """Let the works without an answer wait, and give the source some time."""
        self._silent[source.id] += 1
        times = self._silent[source.id]
        gives_up = times >= MOST_IN_A_ROW
        await self._failed(turn, works, source.name, all_of_step=gives_up)
        if gives_up:
            del self._silent[source.id]
            return
        await self.publish()
        await asyncio.sleep(RETRY_SECONDS[times - 1])

    async def publish(self) -> None:
        """Let open walls follow what was found. It is owed until that worked."""
        if not self._is_unpublished:
            return
        self._is_unpublished = False
        try:
            await run_in_threadpool(self._catalog.publish)
            await run_in_threadpool(self._on_changed)
        except BaseException:
            self._is_unpublished = True
            raise
        self._published_at = time.monotonic()
