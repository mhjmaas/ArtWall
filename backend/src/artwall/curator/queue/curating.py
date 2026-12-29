"""Curating one work of the Curator's queue, and keeping what came of it."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from functools import partial

from artwall.catalog.queue.entries import Queued
from artwall.catalog.store import Catalog
from artwall.catalog.translating.queue import Translating
from artwall.core.busy_database import once_free
from artwall.core.codes import told
from artwall.curator.curating.work import NOT_THERE, WorkResult
from artwall.curator.queue.finished import GAVE_UP, Finished
from artwall.curator.queue.now import Now
from artwall.curator.queue.works import Busy, Ended
from artwall.curator.steps import Step
from artwall.curator.translating.work import Outcome
from artwall.curator.workbench import Doing, OnDoing, OnStep

logger = logging.getLogger(__name__)

Curate = Callable[[Queued, OnStep, OnDoing], Awaitable[WorkResult]]
TranslateRest = Callable[[Translating, OnStep, OnDoing], Awaitable[Outcome]]


class CuratingWorks:
    """Curates the works that the queue took."""

    def __init__(
        self,
        catalog: Catalog,
        curate: Curate,
        translate_rest: TranslateRest,
        *,
        on_step: Callable[[], None],
        on_saved: Callable[[], None],
        on_free: Callable[[], None],
    ) -> None:
        self._catalog = catalog
        self._queue = catalog.queue
        self._curate = curate
        self._translate_rest = translate_rest
        self._on_step = on_step
        self._on_saved = on_saved
        self._on_free = on_free

    async def curate(self, now: Now, work: Queued, busy: Busy) -> None:
        """Curate a work that is busy, and keep what came of it."""
        label = now.works.new(work.artwork_id, waiting=False)

        def stepped(step: Step) -> None:
            busy.steps.append(step)
            label.steps.append(step.told)
            self._on_step()

        def does(doing: Doing | None) -> None:
            busy.doing = doing
            self._on_step()

        try:
            try:
                result = await self._curate(work, stepped, does)
            except Exception:  # A model and sources fail in many ways.
                logger.exception("Curating an artwork failed")
                result = WorkResult("failed", told("went-wrong"), "error")
            try:
                ended = await self._settle(now, work, busy, result)
            except Exception:  # Or it would stay busy until the next start.
                logger.exception("What came of a work could not be kept")
                result = WorkResult("failed", told("went-wrong"), "error")
                ended = await self._settle(now, work, busy, result)
            if result.lacks is not None and not ended[1]:
                busy.is_curated = True
                await self._translate(now, work, result.lacks, stepped, does)
            label.ended, label.waiting = ended
        finally:
            label.running = False
            now.busy.pop(work.artwork_id, None)
            now.pace.stop(work.artwork_id)
            self._on_free()

    async def _translate(
        self, now: Now, work: Queued, language: str, on_step: OnStep, on_doing: OnDoing
    ) -> None:
        """Translate what a work still lacks after it was curated. Whatever goes wrong,
        it stays curated, and an order can do the same later."""
        find = self._catalog.translations.by_curator.left_after_curating
        try:
            one = await once_free(partial(find, work.artwork_id, language))
            if one is None:
                return
            came = await self._translate_rest(one, on_step, on_doing)
            if came.result == "lost":
                await now.blame.no_answer_after_all()
        except Exception:  # A model fails in many ways.
            logger.exception("What a curated work lacks could not be translated")
            return
        if came.has_saved:
            self._on_saved()

    async def _settle(
        self, now: Now, work: Queued, busy: Busy, result: WorkResult
    ) -> tuple[Ended, bool]:
        """Keep what came of a work. Return how it ended for its label, and whether
        it waits in the queue again."""
        artwork_id = work.artwork_id
        if result.result == "lost":
            now.pace.forget()
            if await now.blame.is_on(work.artwork_id):
                result = WorkResult("failed", told("went-wrong"), "error")
        elif result.result != "no-model":
            await now.blame.answered(work.artwork_id)
        failed: Ended = {"result": "failed", "message": result.message}
        if result.result == "waits":
            now.wikiart_wait.add(artwork_id)
        else:
            now.wikiart_wait.remove(frozenset({artwork_id}))
        if result.result in ("lost", "no-model", "waits"):
            await once_free(partial(self._queue.release, artwork_id))
            return failed, True
        record = await once_free(partial(self._catalog.find, artwork_id))
        if record is None or result.result == "gone":
            await once_free(partial(self._queue.leave, artwork_id))
            message = NOT_THERE if record is None else result.message
            return {"result": "failed", "message": message}, False
        reason = None
        if result.result == "failed":
            reason = GAVE_UP[result.failure or "error"]
            if not await once_free(partial(self._queue.failed, artwork_id, reason)):
                message = told("tries-again", why=result.message)
                return {"result": "failed", "message": message}, True
            result = WorkResult("unable-to-match", told("no-match-found"))
            record = await once_free(partial(self._catalog.find, artwork_id))
        now.pace.count(artwork_id)
        if record is not None:
            now.finished.appendleft(Finished(record, reason))
        self._on_saved()
        return {"result": result.result, "message": result.message}, False
