"""The orders for translations as they run, one turn after the other.

What waits is kept in the catalog (catalog.translating); this keeps only what runs now,
so that stopping, restarting, and counting never depend on a source.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from functools import partial
from typing import Any

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.filters.active import ActiveFilters
from artwall.catalog.store import Catalog
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.store import AgainWhat
from artwall.core.limited_rate import LimitedRate
from artwall.core.repeated_failure import RepeatedFailure
from artwall.core.status_feed import Status, StatusFeed
from artwall.curator.exceptions import NoArtworkError, NoModelError
from artwall.curator.queue.now import TranslatingState
from artwall.curator.translating import turns
from artwall.curator.translating.fetching import (
    Fetching,
)
from artwall.curator.translating.schemas import told_about
from artwall.curator.translating.turns import Turns

logger = logging.getLogger(__name__)

TELL_SECONDS = 1.0
"""How far it is gets told at most this often."""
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
        curator: Callable[[], TranslatingState],
        on_changed: Callable[[], None],
        on_curators_turn: Callable[[], None],
    ) -> None:
        self._catalog = catalog
        self._store = catalog.translations
        self._fetching = fetching
        self._connected = connected
        self._curator = curator
        self._turns = Turns(catalog, fetching, on_changed)
        self._on_changed = on_changed
        self._on_curators_turn = on_curators_turn
        self._feed = StatusFeed()
        self._telling = LimitedRate(self._tell, TELL_SECONDS)
        self._wanted = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._running: asyncio.Task[None] | None = None
        # Held while nothing may run, so that only one task ever does.
        self._halting = asyncio.Lock()

    async def start(self) -> None:
        """Go on with the orders as they were stored."""
        self._loop = asyncio.get_running_loop()
        self._turns.begin()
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

    async def order(self, language: str, *, again: bool = False) -> dict[str, Any]:
        """Order all that lacks something in a language, after what a user chose before.
        It goes on in that language after a switch. With a model, the Curator translates
        what the sources do not have, and without one, only those are asked. Again has
        it make again what it translated before, too. Raises NoModelError for that."""

        def order() -> None:
            has_model = self._connected()
            if again and not has_model:
                raise NoModelError
            can_ask = self._fetching.can_ask()
            if not has_model:
                self._store.order(language, can_ask)
            elif self._store.order_from_curator(language, can_ask, again=again):
                self._on_changed()

        await run_in_threadpool(order)
        self._wanted.set()
        return await self._told()

    async def selection(self, filters: ActiveFilters) -> dict[str, Any]:
        """Count the works that a search and filters choose and that lack something in
        the language of Artwall."""
        language, works = await run_in_threadpool(self._store.count_selection, filters)
        return {"language": language, "works": works}

    async def order_selection(
        self, language: str, filters: ActiveFilters
    ) -> dict[str, int]:
        """Have the Curator translate the works that a search and filters choose now, as
        far as they lack something. Return how many those are. Raises NoModelError."""
        if not await run_in_threadpool(self._connected):
            raise NoModelError
        order = partial(self._store.order_selection, language, filters)
        return {"works": await self._order_some(order)}

    async def order_again(
        self, language: str, what: AgainWhat, source: str | None
    ) -> dict[str, int]:
        """Have the Curator translate once more what did not work before, of a source
        that did not answer or of all. Return how many works or names that are, which is
        none when somebody was sooner. Raises NoModelError."""
        if not await run_in_threadpool(self._connected):
            raise NoModelError
        order = partial(self._store.order_again, language, what, source)
        return {"again": await self._order_some(order)}

    async def _order_some(self, order: Callable[[CanAsk], tuple[int, bool]]) -> int:
        """Order what is counted at the same time, and return how much that is."""

        def ordering() -> int:
            count, has_new_snapshot = order(self._fetching.can_ask())
            if has_new_snapshot:
                self._on_changed()
            return count

        count = await run_in_threadpool(ordering)
        if count:
            self._wanted.set()
            await self._told()
        return count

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
                if await run_in_threadpool(self._store.stop):
                    await run_in_threadpool(self._on_changed)
            finally:
                await self.start()
        return await self._told()

    async def current(self) -> dict[str, Any]:
        """Tell what is lacking, and how far the orders are."""

        def read() -> dict[str, Any]:
            now = self._store.read(self._fetching.can_ask_or_unknown())
            return told_about(
                now,
                self._fetching.names_of,
                self._curator(),
                has_model=self._connected(),
            )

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
            await self._turns.publish()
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
                    turns.RETRY_SECONDS[min(failures, len(turns.RETRY_SECONDS) - 1)]
                )
                failures += 1

    async def _go_on(self) -> None:
        """Take the next turn, or wait until there is one."""
        self._wanted.clear()
        following = await run_in_threadpool(self._fetching.next_turn)
        self._on_curators_turn()
        if following is not None:
            await self._turns.take(*following)
            self._telling.ask()
            return
        await self._turns.publish()
        self._telling.ask()
        # Nobody tells when a source is switched on that the works left wait for.
        has_orders = await run_in_threadpool(self._store.has_orders)
        with suppress(TimeoutError):
            async with asyncio.timeout(LOOK_SECONDS if has_orders else None):
                await self._wanted.wait()
