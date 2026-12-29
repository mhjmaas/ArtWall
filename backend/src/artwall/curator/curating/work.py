"""Curating one work of the queue: running its task, and saving what it found."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.queue.entries import Queued
from artwall.catalog.saving.curation import NotArtError
from artwall.core.codes import ToldCode, told
from artwall.curator.curating.saving.tool import Saved
from artwall.curator.curating.still_lacking import language_lacking
from artwall.curator.curating.task import curating_task
from artwall.curator.curator import Curator
from artwall.curator.exceptions import NoModelError
from artwall.curator.task import TaskOutcome
from artwall.curator.workbench import OnDoing, OnStep

NO_ART = told("no-art-any-more")
NOT_THERE = told("work-gone")

# How it went: saved, failed in a way that is worth trying again, the model did not
# answer, there is no model, the work is gone or no art any more, or it waits until
# WikiArt can be asked again.
Result = Literal[
    "curated", "unable-to-match", "failed", "lost", "no-model", "gone", "waits"
]
# Why a task failed: it took too long, needed too many requests, its answers could
# not be used, or something else went wrong.
Failure = Literal["time", "requests", "answers", "error"]


@dataclass(frozen=True)
class WorkResult:
    """How curating a work went."""

    result: Result
    message: ToldCode
    """What a user is told of it, and for one that failed only why."""
    failure: Failure | None = None
    lacks: str | None = None
    """The language in which a text of the work still has to be translated, which is
    done once this is kept."""


def _failed(outcome: TaskOutcome) -> WorkResult:
    """Tell why a task did not come to its end."""
    limits = outcome.limits
    if outcome.stopped == "time":
        why = told("stopped-by-time", seconds=limits.seconds)
        return WorkResult("failed", why, "time")
    if outcome.stopped == "requests":
        why = told("stopped-by-requests", requests=limits.requests)
        return WorkResult("failed", why, "requests")
    if outcome.problem == "misused tools":
        return WorkResult("failed", told("tools-misused"), "answers")
    if outcome.problem == "unusable answers":
        return WorkResult("failed", told("answers-unusable"), "answers")
    if outcome.problem == "hidden too often":
        return WorkResult("failed", told("art-kept-changing"), "error")
    raise ValueError(f"Nothing is told about a work that is {outcome.problem!r}")


async def _gone(curator: Curator, artwork_id: str) -> WorkResult:
    """Tell of a work that was gone, or no art any more, before the model was asked."""
    record = await run_in_threadpool(curator.library.catalog.find, artwork_id)
    return WorkResult("gone", NOT_THERE if record is None else NO_ART)


async def curate_work(
    curator: Curator, work: Queued, on_step: OnStep, on_doing: OnDoing | None = None
) -> WorkResult:
    """Curate one work in a task of its own, and save what it found.

    What it saves goes to the catalog without a new snapshot; the queue publishes
    the saves at a limited rate.
    """
    saved = Saved()
    try:
        task = await curating_task(
            curator.library, work.artwork_id, saved, work.choices
        )
        outcome = await curator.run(task, on_step=on_step, on_doing=on_doing)
    except NoModelError:
        return WorkResult("no-model", told("works-without-model"))
    if outcome.problem == "gone":
        return await _gone(curator, work.artwork_id)
    if outcome.problem == "unreachable":
        return WorkResult("lost", told("model-lost"))
    if outcome.waits:
        return WorkResult("waits", told("waits-for-wikiart"))
    if not outcome.done:
        return _failed(outcome)
    if saved.curation is None:
        return WorkResult("failed", told("nothing-saved"), "answers")
    try:
        # By the ID that it had when the task began, also when a scan renamed it since.
        record = await run_in_threadpool(
            curator.library.catalog.save_curation,
            work.artwork_id,
            saved.curation,
            choices=work.choices,
            publish=False,
        )
    except NotArtError:
        return WorkResult("gone", NO_ART)
    if record is None:
        return WorkResult("gone", NOT_THERE)
    has_switched = await run_in_threadpool(
        curator.library.catalog.translations.has_switched
    )
    lacks = language_lacking(
        record, saved.curation, work.choices, has_switched=has_switched
    )
    if record.curation_status == "curated":
        return WorkResult("curated", told("curated"), lacks=lacks)
    return WorkResult("unable-to-match", told("no-match-found"), lacks=lacks)
