"""Translating a work of the Curator's queue, or the names that go before the works of
an order, and keeping what came of it. Nothing of this changes the status of a work."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from functools import partial
from typing import Generic, Protocol, TypeVar

from artwall.catalog.store import Catalog
from artwall.catalog.translating.names_queue import TranslatingNames
from artwall.catalog.translating.queue import Translating
from artwall.core.busy_database import is_busy, once_free
from artwall.curator.queue.now import Now
from artwall.curator.translating.many_names import NamesOutcome
from artwall.curator.translating.work import Outcome, Result

logger = logging.getLogger(__name__)

TranslateWork = Callable[[Translating], Awaitable[Outcome]]
TranslateNames = Callable[[TranslatingNames], Awaitable[NamesOutcome]]

One = TypeVar("One", Translating, TranslatingNames)
Came = TypeVar("Came", Outcome, NamesOutcome)


class _Kind(Protocol, Generic[One, Came]):
    """What differs between a work and names."""

    async def translate(self, one: One) -> Came:
        """Have the Curator translate it."""

    def broke(self, one: One, result: Result) -> Came:
        """Return what came of it when that went wrong in another way."""

    def settle(self, one: One, came: Came, result: Result) -> bool:
        """Keep how it ended, in one transaction. Return whether pages have something
        new to show."""


class _Works:
    def __init__(self, catalog: Catalog, translate: TranslateWork) -> None:
        self._store = catalog.translations.by_curator
        self._translate = translate

    async def translate(self, one: Translating) -> Outcome:
        return await self._translate(one)

    def broke(self, one: Translating, result: Result) -> Outcome:
        # Its names can be saved by then.
        return Outcome(result, has_saved=True)

    def settle(self, one: Translating, came: Outcome, result: Result) -> bool:
        has_left = result in ("done", "gone")
        if has_left:
            self._store.done(one)
        elif result == "failed":
            has_left = self._store.failed(one)
        else:
            self._store.release(one, put_off=result == "lost")
        # Its page says that it waits.
        return came.has_saved or has_left


class _Names:
    def __init__(self, catalog: Catalog, translate: TranslateNames) -> None:
        self._store = catalog.translations.names
        self._translate = translate

    async def translate(self, one: TranslatingNames) -> NamesOutcome:
        return await self._translate(one)

    def broke(self, one: TranslatingNames, result: Result) -> NamesOutcome:
        return NamesOutcome(result, left=one.keys)

    def settle(self, one: TranslatingNames, came: NamesOutcome, result: Result) -> bool:
        if result in ("done", "failed"):
            return self._store.keep(one, came.given, came.left)
        return self._store.keep_and_release(one, came.given, put_off=result == "lost")


class TranslatingWorks:
    """Translates the works and the names that the queue took."""

    def __init__(
        self,
        catalog: Catalog,
        translate: TranslateWork,
        translate_names: TranslateNames,
        *,
        on_saved: Callable[[], None],
        on_progress: Callable[[], None],
        on_free: Callable[[], None],
    ) -> None:
        self._works = _Works(catalog, translate)
        self._names = _Names(catalog, translate_names)
        self._on_saved = on_saved
        self._on_progress = on_progress
        self._on_free = on_free

    async def translate(self, now: Now, work: Translating) -> None:
        """Translate a work that is busy, and keep what came of it."""
        now.translating_pace.start(work)
        try:
            result = await self._carry_out(now, work, self._works)
            if result == "lost":
                now.translating_pace.forget()
            elif result in ("done", "failed"):
                now.translating_pace.count(work)
        finally:
            now.translating_pace.stop(work)

    async def translate_names(self, now: Now, names: TranslatingNames) -> None:
        """Translate names that are busy, and keep what came of it."""
        await self._carry_out(now, names, self._names)

    async def _carry_out(self, now: Now, one: One, kind: _Kind[One, Came]) -> Result:
        """Do all that goes with either, and return how it ended."""
        try:
            try:
                came = await kind.translate(one)
            except Exception as error:  # A model and sources fail in many ways.
                logger.exception("Translating failed: %s", one)
                # A busy catalog says nothing about it, so it waits as it was.
                came = kind.broke(one, "changed" if is_busy(error) else "failed")
            result = came.result
            if result == "lost":
                if await now.blame.is_on(one):
                    result = "failed"
            elif result != "no-model":
                await now.blame.answered(one)
            try:
                is_new = await once_free(partial(kind.settle, one, came, result))
            except Exception:  # Or it would stay busy until the next start.
                logger.exception("What came of a translation could not be kept")
                came = kind.broke(one, "failed")
                is_new = await once_free(partial(kind.settle, one, came, "failed"))
            if is_new:
                self._on_saved()
            else:
                self._on_progress()
            return result
        finally:
            now.translating.discard(one)
            self._on_free()
