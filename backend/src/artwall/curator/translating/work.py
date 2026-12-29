"""Translating one work of the queue: asking its sources once more, translating the
names that it needs, and then its texts, and saving what came of each."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import Literal, NamedTuple

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.translating.by_curator import CuratorsTranslations
from artwall.catalog.translating.queue import Translating
from artwall.catalog.translating.saving import match_origins
from artwall.core.busy_database import once_free
from artwall.curator.curator import Curator
from artwall.curator.exceptions import NoModelError
from artwall.curator.task import Task, TaskLimits, TaskOutcome
from artwall.curator.translating.after_curating import LIMITS as AFTER_CURATING
from artwall.curator.translating.evidence import gathered
from artwall.curator.translating.fetching import (
    ChangedMeanwhileError,
    Fetching,
    OnceMore,
)
from artwall.curator.translating.goal import goal_for_work
from artwall.curator.translating.names import Names, names_task
from artwall.curator.translating.saving import save_translation_tool
from artwall.curator.translating.titles import title_is_missing
from artwall.curator.translating.translation import Translation
from artwall.curator.workbench import OnDoing, OnStep
from artwall.curator.writing import called
from artwall.lookup.sources.store import UnreadableSourcesError

logger = logging.getLogger(__name__)

LIMITS = TaskLimits(requests=8, seconds=600)
"""A translation takes one or two requests, and each text that is refused another
one."""

Result = Literal["done", "failed", "lost", "no-model", "gone", "changed"]
"""How it went: nothing is left to do, something is still missing, the model did not
answer, there is none, the work is gone or no art any more, or it changed meanwhile, so
that it has to be looked at again. Only the second is a failed try."""


class Outcome(NamedTuple):
    """What came of translating a work."""

    result: Result
    has_saved: bool
    """The catalog has something new of it, whatever the result is."""


@dataclass(frozen=True)
class Translate:
    """Translates the works that the queue takes."""

    curator: Curator
    fetching: Fetching

    async def __call__(
        self,
        one: Translating,
        on_step: OnStep | None = None,
        on_doing: OnDoing | None = None,
    ) -> Outcome:
        """Translate a work. What it saves goes to the catalog without a new snapshot;
        the queue publishes that at a limited rate."""
        run = _Run(self.curator, self.fetching, one, on_step, on_doing)
        return await _outcome(run, run.translate)

    async def after_curating(
        self,
        one: Translating,
        on_step: OnStep | None = None,
        on_doing: OnDoing | None = None,
    ) -> Outcome:
        """Translate the texts that a work still lacks once it was curated, likewise.
        Its names were settled by that."""
        run = _Run(self.curator, self.fetching, one, on_step, on_doing, AFTER_CURATING)
        return await _outcome(run, run.translate_texts)


async def _outcome(run: _Run, translate: Callable[[], Awaitable[Result]]) -> Outcome:
    try:
        result = await translate()
    except NoModelError:
        result = "no-model"
    except ChangedMeanwhileError:
        # The work waits to be curated now, or left the queue.
        result = "changed"
    return Outcome(result, run.has_saved)


@dataclass
class _Run:
    """The translation of one work."""

    curator: Curator
    fetching: Fetching
    one: Translating
    on_step: OnStep | None
    on_doing: OnDoing | None
    limits: TaskLimits = LIMITS
    has_saved: bool = False

    async def translate(self) -> Result:
        """Translate the names that the work needs, and then its texts."""
        asked = await self._ask_once_more()
        ended = await self._names()
        if ended not in ("done", "failed"):
            return ended
        of_texts = await self._texts(asked)
        # Names that are still missing are a failed try, but the texts did not wait.
        return ended if of_texts == "done" else of_texts

    async def translate_texts(self) -> Result:
        """Translate only its texts, without asking the sources for its title."""
        return await self._texts(OnceMore(silent=""))

    @property
    def _store(self) -> CuratorsTranslations:
        return self.curator.library.catalog.translations.by_curator

    async def _ask_once_more(self) -> OnceMore:
        """Ask what no source answered yet, and what they have for a missing title."""
        one, catalog = self.one, self.curator.library.catalog
        known = await run_in_threadpool(catalog.curators_art.find, one.artwork_id)
        stored = await run_in_threadpool(catalog.find, one.artwork_id)
        if known is None or stored is None:
            return OnceMore()  # The task finds the same.
        lacks_title = title_is_missing(known, stored, one.language)
        links = [*match_origins(known)] if lacks_title else []
        try:
            asked = await self.fetching.once_more(one, links)
        except UnreadableSourcesError:
            logger.warning("The sources of a work to translate are not known")
            return OnceMore(silent="")
        self.has_saved |= asked.has_saved
        return asked

    async def _names(self) -> Result:
        """Translate the names of the artist, the style, the tags, and the collections
        that are missing."""
        one = self.one
        look_up = partial(self._store.names_lacking, one)
        if not await run_in_threadpool(look_up):
            return "done"
        names = Names(one.language)
        task = names_task(names, look_up, about_work=one.artwork_id)
        outcome = await self._run(task)
        if outcome.problem == "gone":
            return "gone"
        if names.accepted:
            keep = partial(self._store.keep_names, one, names.accepted)
            self.has_saved |= await once_free(keep)
        if outcome.problem == "unreachable":
            return "lost"
        return "failed" if names.left else "done"

    async def _texts(self, asked: OnceMore) -> Result:
        """Translate the title, the description, and the notes with their reasons."""
        one = self.one
        translation = Translation(one.language)
        task = Task(
            name="Translating",
            goal=goal_for_work(one.language),
            request=f"Translate the work into {called(one.language)}.",
            tools=(),
            extra=(save_translation_tool(translation),),
            limits=self.limits,
            language=one.language,
            gather=partial(
                gathered,
                artwork_id=one.artwork_id,
                translation=translation,
                asked=asked,
            ),
            forget=translation.forget,
            artwork_id=one.artwork_id,
        )
        outcome = await self._run(task)
        if outcome.problem == "gone":
            return "gone"
        saved = await once_free(
            partial(self._store.keep, one, translation.done, translation.hidden)
        )
        self.has_saved |= saved.changed
        if not saved.is_there:
            return "gone"
        if translation.silent:
            await once_free(partial(self._store.note_silent, one, translation.silent))
        if outcome.problem == "unreachable":
            return "lost"
        if translation.left or not outcome.done:
            return "failed"
        return "changed" if saved.has_moved_on else "done"

    async def _run(self, task: Task) -> TaskOutcome:
        """Run a task of which the work keeps no steps: those tell how its match was
        found. With one tool, a program would only be one more thing to get wrong."""
        ways = replace(await self.curator.ways(), code=False)
        return await self.curator.run(
            task,
            on_step=self.on_step,
            on_doing=self.on_doing,
            ways=ways,
            keep_steps=False,
        )
