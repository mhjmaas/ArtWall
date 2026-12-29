"""Translating a work of the Curator's queue, or the names that go before the works of
an order, and keeping what came of it. Nothing of this changes the status of a work."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from functools import partial

from artwall.catalog.store import Catalog
from artwall.catalog.translating.names_queue import TranslatingNames
from artwall.catalog.translating.queue import Translating
from artwall.core.busy_database import is_busy, once_free
from artwall.curator.queue.now import Now
from artwall.curator.translating.many_names import NamesOutcome
from artwall.curator.translating.work import Outcome, Result

logger = logging.getLogger(__name__)

_NO_ANSWER = ("lost", "refused")

Translate = Callable[[Translating], Awaitable[Outcome]]
TranslateNames = Callable[[TranslatingNames], Awaitable[NamesOutcome]]


class TranslatingWorks:
    """Translates the works and the names that the queue took."""

    def __init__(
        self,
        catalog: Catalog,
        translate: Translate,
        translate_names: TranslateNames,
        *,
        on_saved: Callable[[], None],
        on_free: Callable[[], None],
    ) -> None:
        self._store = catalog.translations.by_curator
        self._names = catalog.translations.names
        self._translate = translate
        self._translate_names = translate_names
        self._on_saved = on_saved
        self._on_free = on_free

    async def translate(self, now: Now, work: Translating) -> None:
        """Translate a work that is busy, and keep what came of it."""
        started = time.monotonic()
        now.translating_pace.start(work)
        try:
            try:
                outcome = await self._translate(work)
            except Exception as error:  # A model and sources fail in many ways.
                logger.exception("Translating an artwork failed")
                # Its names can be saved by then. A busy catalog says nothing about it.
                result: Result = "changed" if is_busy(error) else "failed"
                outcome = Outcome(result, has_saved=True)
            if outcome.result in _NO_ANSWER:
                now.model_wait.no_answer()
                now.translating_pace.forget()
                refused = outcome.result == "refused"
                if now.breaking.no_answer(work, refused=refused):
                    outcome = outcome._replace(result="failed")
            elif outcome.result != "no-model":
                now.model_wait.answered(started)
                now.breaking.answered(work)
            try:
                has_left = await once_free(partial(self._settle, work, outcome.result))
            except Exception:  # Or it would stay busy until the next start.
                logger.exception("What came of a translation could not be kept")
                has_left = await once_free(partial(self._settle, work, "failed"))
            # Or a page goes on to say that it waits.
            if outcome.has_saved or has_left:
                self._on_saved()
            if outcome.result in ("done", "failed"):
                now.translating_pace.count(work)
        finally:
            now.translating.discard(work)
            now.translating_pace.stop(work)
            self._on_free()

    def _settle(self, work: Translating, result: Result) -> bool:
        """Keep how it ended, and return whether the work left the queue."""
        if result in ("done", "gone"):
            self._store.done(work)
            return True
        if result == "failed":
            return self._store.failed(work)
        self._store.release(work, put_off=result in _NO_ANSWER)
        return False

    async def translate_names(self, now: Now, names: TranslatingNames) -> None:
        """Translate names that are busy, and keep what came of it."""
        started = time.monotonic()
        try:
            try:
                outcome = await self._translate_names(names)
            except Exception as error:  # A model fails in many ways.
                logger.exception("Translating names failed")
                # A busy catalog says nothing about them.
                # As without a model: they wait as they were.
                result = "no-model" if is_busy(error) else "done"
                outcome = NamesOutcome(result, left=names.keys)
            else:
                if outcome.result in _NO_ANSWER:
                    now.model_wait.no_answer()
                    refused = outcome.result == "refused"
                    if now.breaking.no_answer(names, refused=refused):
                        outcome = outcome._replace(result="done")
                elif outcome.result == "done":
                    now.model_wait.answered(started)
                    now.breaking.answered(names)
            left = outcome.left if outcome.result == "done" else None
            put_off = outcome.result in _NO_ANSWER
            keep = partial(
                self._names.keep, names, outcome.given, left, put_off=put_off
            )
            try:
                await once_free(keep)
            except Exception:  # Or they would stay busy until the next start.
                logger.exception("What came of translating names could not be kept")
                await once_free(partial(self._names.keep, names, (), names.keys))
            # Also when nothing changed, because a page tells how far the order is.
            self._on_saved()
        finally:
            now.translating.discard(names)
            self._on_free()
