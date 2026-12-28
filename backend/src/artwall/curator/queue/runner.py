"""The Curator's queue as it runs: it curates the works that wait, in their order and
as many at once as the user chose, until it is paused, and tells how far it is.

What waits is kept in the catalog (catalog.queue); this keeps only what runs now, so
that pausing, restarting, and counting never depend on the model.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import date
from typing import Any

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.filters.active import ActiveFilters
from artwall.catalog.queue.entries import Queued
from artwall.catalog.queue.progress import QueueProgress
from artwall.catalog.queue.selection import Selection
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import NotArtError
from artwall.catalog.store import Catalog
from artwall.core.codes import told
from artwall.core.limited_rate import LimitedRate
from artwall.core.status_feed import Status, StatusFeed
from artwall.curator.curating.work import NOT_THERE, WorkResult
from artwall.curator.exceptions import (
    AlreadyCuratingError,
    NoArtworkError,
    NoModelError,
)
from artwall.curator.queue.model_wait import ModelWait
from artwall.curator.queue.pace import Pace
from artwall.curator.queue.status import GAVE_UP, Finished, queue_status
from artwall.curator.queue.wikiart_wait import WikiArtWait
from artwall.curator.queue.works import Busy, Ended, Works
from artwall.curator.steps import Step
from artwall.curator.wikiart_hour import WikiArtHour
from artwall.curator.workbench import Doing, OnDoing, OnStep

logger = logging.getLogger(__name__)

Curate = Callable[[Queued, OnStep, OnDoing], Awaitable[WorkResult]]

# How long it waits for a model that did not answer, before it tries again.
RETRY_SECONDS = 60.0
# Open walls and the filter counts follow what the queue saves at most this often.
FOLLOW_SECONDS = 5.0
# How often it looks for what nobody tells it, such as a model that was connected.
LOOK_SECONDS = 5.0
FINISHED_SHOWN = 4


class CuratorQueue:
    """One for as long as Artwall runs."""

    def __init__(
        self,
        catalog: Catalog,
        curate: Curate,
        *,
        connected: Callable[[], bool],
        at_once: Callable[[], int],
        on_changed: Callable[[], None],
        wikiart: WikiArtHour | None = None,
        web_spent_until: Callable[[], date | None] = lambda: None,
        retry_seconds: float = RETRY_SECONDS,
        follow_seconds: float = FOLLOW_SECONDS,
    ) -> None:
        self._catalog = catalog
        self._queue = catalog.queue
        self._curate = curate
        self._connected = connected
        self._at_once = at_once
        self._on_changed = on_changed
        self._wikiart = wikiart
        self._read_web_spent_until = web_spent_until
        self._web_spent_until: date | None = None
        self._retry_seconds = retry_seconds
        self._publishing = LimitedRate(self._publish, follow_seconds)
        self._feed = StatusFeed()
        self._works_feed = StatusFeed()
        self._begin_as_new()
        self._progress = QueueProgress(started=False, paused=False)
        self._has_model = False
        self._wanted = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._tasks: set[asyncio.Task[None]] = set()

    def _begin_as_new(self) -> None:
        """Know nothing of any work, as when Artwall starts."""
        self._wikiart_wait = WikiArtWait(self._wikiart)
        self._model_wait = ModelWait(self._retry_seconds)
        self._works = Works()
        self._busy: dict[str, Busy] = {}
        self._finished: deque[Finished] = deque(maxlen=FINISHED_SHOWN)
        # The language that the titles of those above are in.
        self._language: str | None = None
        self._pace = Pace()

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
        self._wikiart_wait.remove(frozenset({record.id}))
        await run_in_threadpool(self._queue.add, [record.id], "first")
        work = self._works.new(record.id, waiting=True)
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
            found = (self._catalog.find(busy) for busy in tuple(self._busy))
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
        self._model_wait.try_now()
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
            lost=self._model_wait.lost,
            busy=list(self._busy.values()),
            finished=list(self._finished),
            seconds_a_work=self._pace.seconds_a_work(),
            retry_in=self._model_wait.seconds_left(),
            wikiart=self._wikiart_wait.status(),
            web_spent_until=self._web_spent_until,
        )

    def works(self) -> dict[str, Any]:
        """Tell how the Curator does with each work that it curates, or did lately."""
        return self._works.status()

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
        await self._publishing.flush()

    async def _need_model(self) -> None:
        if not await run_in_threadpool(self._connected):
            raise NoModelError

    async def _changed(self) -> dict[str, Any]:
        """Let open walls follow a change of statuses, and the queue go on."""
        self._publishing.ask()
        return await self._refreshed()

    async def _refreshed(self) -> dict[str, Any]:
        await self._refresh()
        self._wanted.set()
        return self.status()

    async def _refresh(self) -> None:
        def read() -> tuple[QueueProgress, bool]:
            self._follow_language()
            self._wikiart_wait.follow()
            self._web_spent_until = self._read_web_spent_until()
            if waiting := self._wikiart_wait.works:
                # Such as those that a user checked meanwhile.
                gone = waiting - self._queue.still_waiting(waiting)
                self._wikiart_wait.remove(gone)
            return self._queue.progress(), self._connected()

        self._progress, self._has_model = await run_in_threadpool(read)
        self._send()

    def _follow_language(self) -> None:
        """Tell of the works by the titles and names that show, once Artwall is in
        another language."""
        before, self._language = self._language, self._catalog.lists.language()
        if before in (None, self._language):
            return
        for busy in tuple(self._busy.values()):
            if record := self._catalog.find(busy.artwork_id):
                busy.title, busy.artist = record.title, record.artist
                busy.title_language = record.title_language
        for place, one in enumerate(tuple(self._finished)):
            now = one.with_texts_of(self._catalog.find(one.record.id))
            if place < len(self._finished) and self._finished[place] is one:
                self._finished[place] = now

    async def _run(self) -> None:
        while True:
            try:
                await self._fill()
            except Exception:  # The catalog may be busy or gone; it tries again.
                logger.exception("The Curator’s queue could not go on")
            look = LOOK_SECONDS
            retry_in = self._model_wait.seconds_left()
            if retry_in is not None:
                look = min(look, retry_in)
            try:
                await asyncio.wait_for(self._wanted.wait(), look)
            except TimeoutError:
                pass
            self._wanted.clear()

    def _may_start(self) -> bool:
        """Tell whether works may start, as was known last."""
        paused = self._progress.paused or self._model_wait.waits()
        return self._has_model and not paused

    async def _fill(self) -> None:
        """Start as many works as may run, unless it is paused or waits."""
        await self._refresh()
        if not self._may_start():
            return
        # Before any work starts. A user can pause the queue meanwhile.
        if await self._wikiart_wait.try_again():
            await self._refresh()
            if not self._may_start():
                return
        free = max(1, await run_in_threadpool(self._at_once)) - len(self._busy)
        if free <= 0 or self._progress.waiting <= len(self._busy):
            return
        taken = await run_in_threadpool(
            self._queue.take, free, self._wikiart_wait.works
        )
        records = await run_in_threadpool(
            lambda: [self._catalog.find(work.artwork_id) for work in taken]
        )
        # All at once, so that none starts after another found the model gone.
        for work, record in zip(taken, records, strict=True):
            if record is None:
                self._spawn(run_in_threadpool(self._queue.leave, work.artwork_id))
                continue
            busy = self._busy[work.artwork_id] = Busy(
                work.artwork_id, record.title, record.title_language, record.artist
            )
            self._pace.start(work.artwork_id)
            self._spawn(self._curate_one(work, busy))
        self._send()

    async def _curate_one(self, work: Queued, busy: Busy) -> None:
        label = self._works.new(work.artwork_id, waiting=False)

        def stepped(step: Step) -> None:
            busy.steps.append(step)
            label.steps.append(step.told)
            self._send()

        def does(doing: Doing | None) -> None:
            busy.doing = doing
            self._send()

        try:
            try:
                result = await self._curate(work, stepped, does)
            except Exception:  # A model and sources fail in many ways.
                logger.exception("Curating an artwork failed")
                result = WorkResult("failed", told("went-wrong"), "error")
            label.ended, label.waiting = await self._settle(work, busy, result)
        finally:
            label.running = False
            self._busy.pop(work.artwork_id, None)
            self._pace.stop(work.artwork_id)
            self._wanted.set()
            self._send()

    async def _settle(
        self, work: Queued, busy: Busy, result: WorkResult
    ) -> tuple[Ended, bool]:
        """Keep what came of a work. Return how it ended for its label, and whether
        it waits in the queue again."""
        artwork_id = work.artwork_id
        if result.result == "lost":
            self._model_wait.no_answer()
            self._pace.forget()
        else:
            self._model_wait.answered(busy.started)
        failed: Ended = {"result": "failed", "message": result.message}
        if result.result == "waits":
            self._wikiart_wait.add(artwork_id)
        else:
            self._wikiart_wait.remove(frozenset({artwork_id}))
        if result.result in ("lost", "no-model", "waits"):
            await run_in_threadpool(self._queue.release, artwork_id)
            return failed, True
        record = await run_in_threadpool(self._catalog.find, artwork_id)
        if record is None or result.result == "gone":
            await run_in_threadpool(self._queue.leave, artwork_id)
            message = NOT_THERE if record is None else result.message
            return {"result": "failed", "message": message}, False
        reason = None
        if result.result == "failed":
            reason = GAVE_UP[result.failure or "error"]
            if not await run_in_threadpool(self._queue.failed, artwork_id, reason):
                message = told("tries-again", why=result.message)
                return {"result": "failed", "message": message}, True
            result = WorkResult("unable-to-match", told("no-match-found"))
            record = await run_in_threadpool(self._catalog.find, artwork_id)
        self._pace.count(artwork_id)
        if record is not None:
            self._finished.appendleft(Finished(record, reason))
        self._publishing.ask()
        return {"result": result.result, "message": result.message}, False

    async def _publish(self) -> None:
        await run_in_threadpool(self._catalog.publish)
        await run_in_threadpool(self._on_changed)

    def _send(self) -> None:
        self._feed.send(self.status())
        self._works_feed.send(self.works())

    def _spawn(self, work: Awaitable[None]) -> None:
        task = asyncio.ensure_future(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
