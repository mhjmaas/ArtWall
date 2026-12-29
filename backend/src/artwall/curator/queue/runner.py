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
from artwall.catalog.queue.progress import QueueProgress
from artwall.catalog.queue.selection import Selection
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import NotArtError
from artwall.catalog.store import Catalog
from artwall.core.limited_rate import LimitedRate
from artwall.core.repeated_failure import RepeatedFailure
from artwall.core.status_feed import Status, StatusFeed
from artwall.curator.exceptions import (
    AlreadyCuratingError,
    NoArtworkError,
    NoModelError,
)
from artwall.curator.queue.blame import Answers, Blame
from artwall.curator.queue.curating import Curate, CuratingWorks
from artwall.curator.queue.model_wait import ModelWait
from artwall.curator.queue.now import Now, TranslatingState, WaitsFor
from artwall.curator.queue.starting import StartingWorks
from artwall.curator.queue.status import queue_status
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
            on_step=self._send,
            on_saved=self._changed_catalog,
            on_free=self._work_is_done,
        )
        self._translating = TranslatingWorks(
            catalog,
            translate,
            translate_names,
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
        # Told when it starts to wait for something, or waits no more.
        self._on_state = on_state
        self._wikiart = wikiart
        self._read_web_spent_until = web_spent_until
        self._web_spent_until: date | None = None
        self._retry_seconds = retry_seconds
        self._publishing = LimitedRate(self._publish, follow_seconds, is_owed=True)
        self._feed = StatusFeed()
        self._works_feed = StatusFeed()
        self._begin_as_new()
        self._progress = QueueProgress(started=False, paused=False)
        self._has_model = False
        self._wanted = asyncio.Event()
        # A user pressed something, which ends every wait.
        self._pressed = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._tasks: set[asyncio.Task[None]] = set()

    def _begin_as_new(self) -> None:
        """Know nothing of any work, as when Artwall starts."""
        wait = ModelWait(self._retry_seconds)

        async def waiting(things: Collection[Hashable]) -> set[Hashable]:
            return await run_in_threadpool(self._queue.those_waiting, things)

        blame = Blame(wait, self._answers, waiting, self._answer_seconds)
        self._now = Now(self._wikiart, wait, blame)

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
        await self._refresh()
        return self.status()

    def status(self) -> dict[str, Any]:
        """Tell how far the queue is, and what the Curator does now."""
        return queue_status(
            self._progress,
            has_model=self._has_model,
            lost=self._now.model_wait.lost,
            busy=list(self._now.busy.values()),
            finished=list(self._now.finished),
            seconds_a_work=self._now.pace.seconds_a_work(),
            retry_in=self._now.model_wait.seconds_left(),
            wikiart=self._now.wikiart_wait.status(),
            web_spent_until=self._web_spent_until,
        )

    def translating(self) -> TranslatingState:
        """Tell whether what waits for a translation goes on now, and how fast."""
        waits_for: WaitsFor | None = None
        if not self._has_model:
            waits_for = "no-model"
        elif self._now.model_wait.lost:
            waits_for = "no-answer"
        elif self._progress.paused:
            waits_for = "paused"
        return TranslatingState(waits_for, self._now.seconds_to_translate())

    def works(self) -> dict[str, Any]:
        """Tell how the Curator does with each work that it curates, or did lately."""
        return self._now.works.status()

    def subscribe(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow the status from now on, until the callback is called."""
        return self._feed.subscribe(self.status())

    def subscribe_works(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow how it does with each work, until the callback is called."""
        return self._works_feed.subscribe(self.works())

    @asynccontextmanager
    async def at_rest(self) -> AsyncIterator[None]:
        """Curate nothing while the catalog is emptied, and then go on with what waits
        in it. What was busy is not saved, and waits again if it is still there."""
        await self._stop()
        try:
            yield
        finally:
            self._begin_as_new()
            await self.start()
            await self._refreshed()

    async def close(self) -> None:
        """Stop curating as Artwall stops. Busy works wait again at the next start."""
        await self._stop()
        self._feed.send(None)
        self._works_feed.send(None)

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
        await self._refresh()
        self._wanted.set()
        return self.status()

    async def _refresh(self) -> None:
        def read() -> tuple[QueueProgress, bool]:
            self._now.follow_language(self._catalog)
            self._now.wikiart_wait.follow()
            self._web_spent_until = self._read_web_spent_until()
            if waiting := self._now.wikiart_wait.works:
                # Such as those that a user checked meanwhile.
                gone = waiting - self._queue.still_waiting(waiting)
                self._now.wikiart_wait.remove(gone)
            return self._queue.progress(), self._connected()

        before = self.translating().waits_for
        self._progress, self._has_model = await run_in_threadpool(read)
        self._send()
        if self.translating().waits_for != before:
            self._on_state()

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

    def _may_start(self) -> bool:
        """Tell whether works may start, as was known last."""
        paused = self._progress.paused or self._now.model_wait.waits()
        return self._has_model and not paused

    async def _fill(self) -> None:
        """Start as many works as may run, unless it is paused or waits."""
        await self._refresh()
        if not self._has_model and self._progress.to_translate:
            # Pages say that these wait. An order waits until there is a model again.
            store = self._catalog.translations.by_curator
            if await run_in_threadpool(store.leave_without_model):
                self._changed_catalog()
        if not self._may_start():
            return
        if self._now.model_wait.lost:
            is_back = await self._now.blame.is_back()
            await self._refresh()
            if not (is_back and self._may_start()):
                return
        # Before any work starts. A user can pause the queue meanwhile.
        if await self._now.wikiart_wait.try_again():
            await self._refresh()
            if not self._may_start():
                return
        curating, translating = len(self._now.busy), len(self._now.translating)
        free = max(1, await run_in_threadpool(self._at_once)) - curating - translating
        waiting = self._progress.waiting > curating
        to_translate = self._progress.to_translate + self._progress.names_to_translate
        if free <= 0 or not (waiting or to_translate):
            return
        taken = await run_in_threadpool(
            self._queue.take, free, self._now.wikiart_wait.works
        )
        await self._starting.start(self._now, taken)
        self._send()

    def _changed_catalog(self) -> None:
        """Let open walls follow what was saved."""
        self._publishing.ask()

    def _work_is_done(self) -> None:
        """Take the next work, now that there is room for one."""
        self._wanted.set()
        self._send()

    async def _publish(self) -> None:
        await run_in_threadpool(self._catalog.publish)
        await run_in_threadpool(self._on_changed)

    def _send(self) -> None:
        self._feed.send(self.status())
        self._works_feed.send(self.works())

    def _spawn(self, work: Awaitable[None]) -> None:
        task = asyncio.ensure_future(work)
        self._tasks.add(task)
        task.add_done_callback(self._ended)

    def _ended(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and (error := task.exception()):
            logger.error("A work of the Curator’s queue did not end", exc_info=error)
