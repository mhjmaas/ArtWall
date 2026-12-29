"""The Curator's queue as it runs: it curates and translates the works that wait, in
their order and as many at once as the user chose, until it is paused, and tells how far
it is.

What waits is kept in the catalog (catalog.queue); this keeps only what runs now, so
that pausing, restarting, and counting never depend on the model.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Hashable
from contextlib import asynccontextmanager, suppress
from datetime import date
from typing import Any

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.filters.active import ActiveFilters
from artwall.catalog.queue.selection import Selection
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import NotArtError
from artwall.catalog.store import Catalog
from artwall.core.limited_rate import LimitedRate
from artwall.core.repeated_failure import RepeatedFailure
from artwall.curator.exceptions import (
    AlreadyCuratingError,
    NoArtworkError,
    NoModelError,
)
from artwall.curator.queue.blame import Answers, Blame
from artwall.curator.queue.curating import Curate, CuratingWorks, TranslateRest
from artwall.curator.queue.model_wait import ModelWait
from artwall.curator.queue.now import Now
from artwall.curator.queue.starting import StartingWorks
from artwall.curator.queue.telling import QueueTelling
from artwall.curator.queue.translating import (
    TranslateNames,
    TranslateWork,
    TranslatingWorks,
)
from artwall.curator.wikiart_hour import WikiArtHour

logger = logging.getLogger(__name__)

# How long it waits for a model that did not answer, before it tries again.
RETRY_SECONDS = 60.0
# Open walls and the filter counts follow what the queue saves at most this often.
FOLLOW_SECONDS = 5.0
# How often it looks for what nobody tells it, such as a model that was connected.
LOOK_SECONDS = 5.0
# How long it stands still after a failure of its own, and twice as long each next time.
PAUSE_SECONDS = 1.0
MOST_PAUSE_SECONDS = 60.0


class CuratorQueue:
    """One for as long as Artwall runs."""

    def __init__(
        self,
        catalog: Catalog,
        curate: Curate,
        *,
        translate_rest: TranslateRest,
        translate: TranslateWork,
        translate_names: TranslateNames,
        connected: Callable[[], bool],
        answers: Answers,
        answer_seconds: float,
        at_once: Callable[[], int],
        on_changed: Callable[[], None],
        on_state: Callable[[], None] = lambda: None,
        wikiart: WikiArtHour | None = None,
        web_spent_until: Callable[[], date | None] = lambda: None,
        retry_seconds: float = RETRY_SECONDS,
        follow_seconds: float = FOLLOW_SECONDS,
    ) -> None:
        self._catalog = catalog
        self._queue = catalog.queue
        self._curating = CuratingWorks(
            catalog,
            curate,
            translate_rest,
            on_step=lambda: self.telling.send(),
            on_saved=self._changed_catalog,
            on_free=self._work_is_done,
        )
        self._translating = TranslatingWorks(
            catalog,
            translate,
            translate_names,
            on_step=lambda: self.telling.send(),
            on_saved=self._changed_catalog,
            on_progress=on_state,
            on_free=self._work_is_done,
        )
        self._starting = StartingWorks(
            catalog, self._curating, self._translating, self._spawn
        )
        self._connected = connected
        self._answers = answers
        # How long any request to the model may take.
        self._answer_seconds = answer_seconds
        self._at_once = at_once
        self._on_changed = on_changed
        self._wikiart = wikiart
        self._retry_seconds = retry_seconds
        self._publishing = LimitedRate(self._publish, follow_seconds, is_owed=True)
        self._now = self._new_now()
        self.telling = QueueTelling(
            catalog,
            self._now,
            connected=connected,
            web_spent_until=web_spent_until,
            on_state=on_state,
        )
        """What it tells to who follows it."""
        self._wanted = asyncio.Event()
        # A user pressed something, which ends every wait.
        self._pressed = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._tasks: set[asyncio.Task[None]] = set()

    def _new_now(self) -> Now:
        """Return what knows nothing of any work, as when Artwall starts."""
        wait = ModelWait(self._retry_seconds)

        async def waiting(things: Collection[Hashable]) -> set[Hashable]:
            return await run_in_threadpool(self._queue.those_waiting, things)

        blame = Blame(wait, self._answers, waiting, self._answer_seconds)
        return Now(self._wikiart, wait, blame)

    async def start(self) -> None:
        """Go on with the queue as it was stored. Nothing is busy after a restart."""
        self._loop = asyncio.get_running_loop()
        await run_in_threadpool(self._queue.release_all)
        self._spawn(self._run())

    def notice(self) -> None:
        """Look at the queue again soon, from any thread, such as after a scan."""
        if self._loop is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._wanted.set)

    async def start_run(self) -> dict[str, Any]:
        """Start the first run: curate all art that is not curated."""
        await self._need_model()
        await run_in_threadpool(self._queue.start_run)
        return await self._changed()

    async def start_without_art(self) -> None:
        """Have the Curator start with the first work of art that comes, when it has a
        model and there is no art yet."""
        if await run_in_threadpool(self._connected):
            await run_in_threadpool(self._queue.start_without_art)
            await self._refreshed()

    async def add_more(self) -> dict[str, Any]:
        """Queue the art that is not curated and waits for nothing."""
        await run_in_threadpool(self._queue.add_more)
        return await self._changed()

    async def again(self, artwork_id: str) -> dict[str, Any]:
        """Curate a work of art again, first in line, and follow it."""
        record = await run_in_threadpool(self._catalog.find, artwork_id)
        if record is None:
            raise NoArtworkError(artwork_id)
        if record.kind != "art":
            raise NotArtError(artwork_id)
        await self._need_model()
        if record.id in await self._busy_ids():
            raise AlreadyCuratingError(record.id)
        self._now.wikiart_wait.remove(frozenset({record.id}))
        await run_in_threadpool(self._queue.add, [record.id], "first")
        work = self._now.works.new(record.id, waiting=True)
        await self._changed()
        return work.status()

    def selection(self, filters: ActiveFilters) -> Selection:
        """Count the works that a search and filters choose, and their art."""
        return self._queue.selection(filters)

    async def add_selection(
        self, filters: ActiveFilters, choices: Choices, *, checked: bool
    ) -> dict[str, Any]:
        """Queue the art that a search and filters choose now, with what to look at.
        Return how many works were added, and the status."""
        await self._need_model()
        added = await run_in_threadpool(
            lambda: self._queue.add_selection(filters, choices, checked=checked)
        )
        return {"added": added, **await self._changed()}

    async def try_few(self, most: int) -> list[str]:
        """Curate a few works of art from different folders, and nothing after
        them until the first run starts. Return their IDs, in their order."""
        await self._need_model()
        tried = await run_in_threadpool(self._queue.add_from_each_folder, most)
        await self._changed()
        return tried

    async def _busy_ids(self) -> set[str]:
        """The IDs that the busy works have now, after a scan renamed any."""

        def current() -> set[str]:
            found = (self._catalog.find(busy) for busy in tuple(self._now.busy))
            return {record.id for record in found if record is not None}

        return await run_in_threadpool(current)

    async def pause(self) -> dict[str, Any]:
        """Finish the works that are busy, and stop."""
        await run_in_threadpool(self._queue.set_paused, True)
        return await self._refreshed()

    async def go_on(self) -> dict[str, Any]:
        """Go on from where it paused."""
        await run_in_threadpool(self._queue.set_paused, False)
        return await self._refreshed()

    async def try_again(self) -> dict[str, Any]:
        """Try the model again now, rather than in a minute."""
        self._now.model_wait.try_now()
        return await self._refreshed()

    async def current(self) -> dict[str, Any]:
        """Count again, and tell how far the queue is."""
        await self.telling.refresh()
        return self.status()

    def status(self) -> dict[str, Any]:
        """Tell how far the queue is, and what the Curator does now."""
        return self.telling.status()

    @asynccontextmanager
    async def at_rest(self) -> AsyncIterator[None]:
        """Curate nothing while the catalog is emptied, and then go on with what waits
        in it. What was busy is not saved, and waits again if it is still there."""
        await self._stop()
        try:
            yield
        finally:
            self._now = self.telling.now = self._new_now()
            await self.start()
            await self._refreshed()

    async def close(self) -> None:
        """Stop curating as Artwall stops. Busy works wait again at the next start."""
        await self._stop()
        self.telling.close()

    async def _stop(self) -> None:
        for task in tuple(self._tasks):
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        try:
            await self._publishing.flush()
        except Exception:  # The next scan, or the next start, publishes it.
            logger.exception("What the Curator saved could not be published")

    async def _need_model(self) -> None:
        if not await run_in_threadpool(self._connected):
            raise NoModelError

    async def _changed(self) -> dict[str, Any]:
        """Let open walls follow a change of statuses, and the queue go on."""
        self._publishing.ask()
        return await self._refreshed()

    async def _refreshed(self) -> dict[str, Any]:
        self._pressed.set()
        await self.telling.refresh()
        self._wanted.set()
        return self.status()

    async def _run(self) -> None:
        failure = RepeatedFailure(logger, "The Curator’s queue could not go on")
        pause = PAUSE_SECONDS
        while True:
            wakes, look = self._wanted, LOOK_SECONDS
            self._pressed.clear()
            try:
                await self._fill()
                pause = PAUSE_SECONDS
                # Nothing is left while it is paused: then it looks as it always does.
                if retry_in := self._now.model_wait.seconds_left():
                    look = min(look, retry_in)
            # The catalog may be busy or gone; it tries again. Whatever else happens in
            # Artwall meanwhile does not make that sooner.
            except Exception as error:  # noqa: BLE001
                failure.tell(error)
                wakes, look = self._pressed, pause
                pause = min(2 * pause, MOST_PAUSE_SECONDS)
            with suppress(TimeoutError):
                await asyncio.wait_for(wakes.wait(), look)
            self._wanted.clear()

    async def _fill(self) -> None:
        """Start as many works as may run, unless it is paused or waits."""
        await self.telling.refresh()
        if not self.telling.has_model and self.telling.progress.to_translate:
            # Pages say that these wait. An order waits until there is a model again.
            store = self._catalog.translations.by_curator
            if await run_in_threadpool(store.leave_without_model):
                self._changed_catalog()
        if not self.telling.may_start():
            return
        if self._now.model_wait.lost:
            is_back = await self._now.blame.is_back()
            await self.telling.refresh()
            if not (is_back and self.telling.may_start()):
                return
        # Before any work starts. A user can pause the queue meanwhile.
        if await self._now.wikiart_wait.try_again():
            await self.telling.refresh()
            if not self.telling.may_start():
                return
        curating, translating = len(self._now.busy), len(self._now.translating)
        free = max(1, await run_in_threadpool(self._at_once)) - curating - translating
        progress = self.telling.progress
        still_waits = sum(not one.is_curated for one in self._now.busy.values())
        waiting = progress.waiting > still_waits
        to_translate = progress.to_translate + progress.names_to_translate
        if free <= 0 or not (waiting or to_translate):
            return
        taken = await run_in_threadpool(
            self._queue.take, free, self._now.wikiart_wait.works
        )
        await self._starting.start(self._now, taken)
        self.telling.send()

    def _changed_catalog(self) -> None:
        """Let open walls follow what was saved."""
        self._publishing.ask()

    def _work_is_done(self) -> None:
        """Take the next work, now that there is room for one."""
        self._wanted.set()
        self.telling.send()

    async def _publish(self) -> None:
        await run_in_threadpool(self._catalog.publish)
        await run_in_threadpool(self._on_changed)

    def _spawn(self, work: Awaitable[None]) -> None:
        task = asyncio.ensure_future(work)
        self._tasks.add(task)
        task.add_done_callback(self._ended)

    def _ended(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and (error := task.exception()):
            logger.error("A work of the Curator’s queue did not end", exc_info=error)
