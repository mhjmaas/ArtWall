"""The orders for translations as they run, one turn after the other.

What waits is kept in the catalog (catalog.translating); this keeps only what runs now,
so that stopping, restarting, and counting never depend on a source.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from typing import Any

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.store import Catalog
from artwall.catalog.translating.turns import Turn
from artwall.core.busy_database import can_pass
from artwall.core.limited_rate import LimitedRate
from artwall.core.repeated_failure import RepeatedFailure
from artwall.core.status_feed import Status, StatusFeed
from artwall.curator.exceptions import NoArtworkError, NoModelError
from artwall.curator.translating.fetching import (
    ChangedMeanwhileError,
    Fetched,
    Fetching,
)
from artwall.curator.translating.schemas import told_about
from artwall.lookup.sources.source import Source

logger = logging.getLogger(__name__)

FOLLOW_SECONDS = 10.0
"""Open walls and the filter counts follow what is found at most this often: an order
for the works of museums can take hours."""
TELL_SECONDS = 1.0
"""How far it is gets told at most this often."""
RETRY_SECONDS = (10.0, 60.0)
"""How long it waits each time that a source did not answer, before it asks again."""
MOST_IN_A_ROW = len(RETRY_SECONDS) + 1
"""After this many times, nothing that is left for the source would get an answer."""
LOOK_SECONDS = 5.0
"""How often it looks whether a source is on again."""


class TranslationOrders:
    """One for as long as Artwall runs."""

    def __init__(
        self,
        catalog: Catalog,
        fetching: Fetching,
        *,
        connected: Callable[[], bool],
        on_changed: Callable[[], None],
        on_curators_turn: Callable[[], None],
    ) -> None:
        self._catalog = catalog
        self._store = catalog.translations
        self._fetching = fetching
        self._connected = connected
        self._on_changed = on_changed
        self._on_curators_turn = on_curators_turn
        self._feed = StatusFeed()
        self._telling = LimitedRate(self._tell, TELL_SECONDS)
        self._wanted = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._running: asyncio.Task[None] | None = None
        # Held while nothing may run, so that only one task ever does.
        self._halting = asyncio.Lock()
        self._silent: Counter[str] = Counter()
        self._is_unpublished = False
        self._published_at = 0.0

    async def start(self) -> None:
        """Go on with the orders as they were stored."""
        self._loop = asyncio.get_running_loop()
        self._silent.clear()
        self._wanted.set()
        self._running = asyncio.create_task(self._run())

    def notice(self) -> None:
        """Count again what is lacking for who looks at it, from any thread, such as
        after an edit or a switch of the language."""
        if (
            self._feed.is_followed
            and self._loop is not None
            and not self._loop.is_closed()
        ):
            self._loop.call_soon_threadsafe(self._telling.ask)

    async def order(self, language: str) -> dict[str, Any]:
        """Order what the works lack in a language, after the orders that are there. It
        goes on in that language after a switch."""
        await run_in_threadpool(
            lambda: self._store.order(language, self._fetching.can_ask())
        )
        self._wanted.set()
        return await self._told()

    async def order_work(self, artwork_id: str, language: str) -> bool:
        """Have the Curator translate one work, first in its line, and return whether it
        waits for that now. Its names come from the sources first. Raises NoModelError,
        NoArtworkError, and NotTranslatedError."""
        if not await run_in_threadpool(self._connected):
            raise NoModelError
        waits = await run_in_threadpool(
            lambda: self._store.by_curator.ask_for(
                artwork_id, language, self._fetching.can_ask()
            )
        )
        if waits is None:
            raise NoArtworkError(artwork_id)
        if waits:
            await run_in_threadpool(self._on_changed)
            self._wanted.set()
        return waits

    async def stop(self) -> dict[str, Any]:
        """Stop every order, also in the middle of a request. When the catalog cannot
        forget them now, they go on."""
        async with self._halting:
            await self._halt()
            try:
                await run_in_threadpool(self._store.stop)
            finally:
                await self.start()
        return await self._told()

    async def current(self) -> dict[str, Any]:
        """Tell what is lacking, and how far the orders are."""

        def read() -> dict[str, Any]:
            now = self._store.read(self._fetching.can_ask_or_unknown())
            return told_about(now, self._fetching.names_of)

        return await run_in_threadpool(read)

    async def subscribe(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow that from now on, until the callback is called."""
        return self._feed.subscribe(await self.current())

    @asynccontextmanager
    async def at_rest(self) -> AsyncIterator[None]:
        """Ask and save nothing while the catalog is emptied."""
        async with self._halting:
            await self._halt()
            try:
                yield
            finally:
                await self.start()
                self._telling.ask()

    async def close(self) -> None:
        """Stop as Artwall stops. The orders go on at the next start."""
        async with self._halting:
            await self._halt()
        try:
            await self._publish()
            await self._telling.flush()
        except Exception:  # The first scan of the next start publishes it.
            logger.exception("What was fetched could not be published")
        self._feed.send(None)

    async def _halt(self) -> None:
        """End what runs. What was found and not published yet is still owed."""
        if self._running is not None:
            self._running.cancel()
            await asyncio.gather(self._running, return_exceptions=True)
            self._running = None

    async def _told(self) -> dict[str, Any]:
        """Return the status, and tell it everybody else."""
        now = await self.current()
        self._feed.send(now)
        return now

    async def _tell(self) -> None:
        if self._feed.is_followed:
            self._feed.send(await self.current())

    async def _run(self) -> None:
        failures = 0
        failure = RepeatedFailure(logger, "An order for translations could not go on")
        while True:
            try:
                await self._go_on()
                failures = 0
            # The catalog may be busy, or the settings damaged. It tries again.
            except Exception as error:  # noqa: BLE001
                failure.tell(error)
                await asyncio.sleep(
                    RETRY_SECONDS[min(failures, len(RETRY_SECONDS) - 1)]
                )
                failures += 1

    async def _go_on(self) -> None:
        """Take the next turn, or wait until there is one."""
        self._wanted.clear()
        following = await run_in_threadpool(self._fetching.next_turn)
        self._on_curators_turn()
        if following is not None:
            await self._take_turn(*following)
            self._telling.ask()
            return
        await self._publish()
        self._telling.ask()
        # Nobody tells when a source is switched on that the works left wait for.
        has_orders = await run_in_threadpool(self._store.has_orders)
        with suppress(TimeoutError):
            async with asyncio.timeout(LOOK_SECONDS if has_orders else None):
                await self._wanted.wait()

    async def _take_turn(self, turn: Turn, source: Source) -> None:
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
            await self._publish()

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
        await self._publish()
        await asyncio.sleep(RETRY_SECONDS[times - 1])

    async def _publish(self) -> None:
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
