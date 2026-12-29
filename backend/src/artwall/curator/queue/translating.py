"""Translating one work of the Curator's queue, and keeping what came of it. Nothing of
this changes the status of the work."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from functools import partial

from artwall.catalog.store import Catalog
from artwall.catalog.translating.queue import Translating
from artwall.core.busy_database import is_busy, once_free
from artwall.curator.queue.now import Now
from artwall.curator.translating.work import Outcome, Result

logger = logging.getLogger(__name__)

Translate = Callable[[Translating], Awaitable[Outcome]]


class TranslatingWorks:
    """Translates the works that the queue took."""

    def __init__(
        self,
        catalog: Catalog,
        translate: Translate,
        *,
        on_saved: Callable[[], None],
        on_free: Callable[[], None],
    ) -> None:
        self._store = catalog.translations.by_curator
        self._translate = translate
        self._on_saved = on_saved
        self._on_free = on_free

    async def translate(self, now: Now, work: Translating) -> None:
        """Translate a work that is busy, and keep what came of it."""
        started = time.monotonic()
        try:
            try:
                outcome = await self._translate(work)
            except Exception as error:  # A model and sources fail in many ways.
                logger.exception("Translating an artwork failed")
                # Its names can be saved by then. A busy catalog says nothing about it.
                result: Result = "changed" if is_busy(error) else "failed"
                outcome = Outcome(result, has_saved=True)
            if outcome.result == "lost":
                now.model_wait.no_answer()
            elif outcome.result != "no-model":
                now.model_wait.answered(started)
            try:
                has_left = await once_free(partial(self._settle, work, outcome.result))
            except Exception:  # Or it would stay busy until the next start.
                logger.exception("What came of a translation could not be kept")
                has_left = await once_free(partial(self._settle, work, "failed"))
            # Or a page goes on to say that it waits.
            if outcome.has_saved or has_left:
                self._on_saved()
        finally:
            now.translating.discard(work)
            self._on_free()

    def _settle(self, work: Translating, result: Result) -> bool:
        """Keep how it ended, and return whether the work left the queue."""
        if result in ("done", "gone"):
            self._store.done(work)
            return True
        if result == "failed":
            return self._store.failed(work)
        self._store.release(work)
        return False
