"""What the Curator's queue tells about itself: what was last read of it from the
catalog, with what it does now, for the pages that follow it."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date
from typing import Any

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.queue.progress import QueueProgress
from artwall.catalog.store import Catalog
from artwall.core.status_feed import Status, StatusFeed
from artwall.curator.queue.now import Now, TranslatingState, WaitsFor
from artwall.curator.queue.status import queue_status


class QueueTelling:
    """One for as long as Artwall runs."""

    def __init__(
        self,
        catalog: Catalog,
        now: Now,
        *,
        connected: Callable[[], bool],
        web_spent_until: Callable[[], date | None],
        on_state: Callable[[], None],
    ) -> None:
        self._catalog = catalog
        self.now = now
        """What it does, which is another one after starting over."""
        self._connected = connected
        self._read_web_spent_until = web_spent_until
        self._web_spent_until: date | None = None
        # Told when it starts to wait for something, or waits no more.
        self._on_state = on_state
        self._feed = StatusFeed()
        self._works_feed = StatusFeed()
        self.progress = QueueProgress(started=False, paused=False)
        self.has_model = False

    async def refresh(self) -> None:
        """Read from the catalog how far it is, and tell everybody who follows it."""

        def read() -> tuple[QueueProgress, bool]:
            now, queue = self.now, self._catalog.queue
            now.follow_language(self._catalog)
            now.wikiart_wait.follow()
            self._web_spent_until = self._read_web_spent_until()
            if waiting := now.wikiart_wait.works:
                # Such as those that a user checked meanwhile.
                gone = waiting - queue.still_waiting(waiting)
                now.wikiart_wait.remove(gone)
            return queue.progress(), self._connected()

        before = self.translating().waits_for
        self.progress, self.has_model = await run_in_threadpool(read)
        self.send()
        if self.translating().waits_for != before:
            self._on_state()

    def may_start(self) -> bool:
        """Tell whether works may start, as was known last."""
        paused = self.progress.paused or self.now.model_wait.waits()
        return self.has_model and not paused

    def status(self) -> dict[str, Any]:
        """Tell how far the queue is, and what the Curator does now."""
        return queue_status(
            self.progress,
            has_model=self.has_model,
            lost=self.now.model_wait.lost,
            busy=list(self.now.busy.values()),
            finished=list(self.now.finished),
            seconds_a_work=self.now.pace.seconds_a_work(),
            retry_in=self.now.model_wait.seconds_left(),
            wikiart=self.now.wikiart_wait.status(),
            web_spent_until=self._web_spent_until,
        )

    def translating(self) -> TranslatingState:
        """Tell whether what waits for a translation goes on now, and how fast."""
        waits_for: WaitsFor | None = None
        if not self.has_model:
            waits_for = "no-model"
        elif self.now.model_wait.lost:
            waits_for = "no-answer"
        elif self.progress.paused:
            waits_for = "paused"
        return TranslatingState(waits_for, self.now.seconds_to_translate())

    def works(self) -> dict[str, Any]:
        """Tell how the Curator does with each work that it curates, or did lately."""
        return self.now.works.status()

    def subscribe(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow the status from now on, until the callback is called."""
        return self._feed.subscribe(self.status())

    def subscribe_works(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow how it does with each work, until the callback is called."""
        return self._works_feed.subscribe(self.works())

    def send(self) -> None:
        """Tell everybody who follows it."""
        self._feed.send(self.status())
        self._works_feed.send(self.works())

    def close(self) -> None:
        """End what is told, as Artwall stops."""
        self._feed.send(None)
        self._works_feed.send(None)
