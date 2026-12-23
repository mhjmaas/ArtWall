"""Curating one work of the queue: running its task, and saving what it found."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.curation import NotArtError
from artwall.catalog.queue.entries import Queued
from artwall.curator.curating.task import curating_task
from artwall.curator.curating.tool import Saved
from artwall.curator.curator import Curator
from artwall.curator.exceptions import NoModelError
from artwall.curator.task import TaskOutcome
from artwall.curator.workbench import OnDoing, OnStep

NOTHING_CHANGED = "Nothing about this work changed."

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
    """How curating a work went, with a message in plain words."""

    result: Result
    message: str
    failure: Failure | None = None
    waits_until: float | None = None
    """When WikiArt can be asked again, in seconds since 1970."""


def _failure_of(outcome: TaskOutcome) -> Failure:
    if outcome.stopped == "time":
        return "time"
    if outcome.stopped == "requests":
        return "requests"
    return "answers"


async def curate_work(
    curator: Curator, work: Queued, on_step: OnStep, on_doing: OnDoing | None = None
) -> WorkResult:
    """Curate one work in a task of its own, and save what it found.

    What it saves goes to the catalog without a new snapshot; the queue publishes
    the saves at a limited rate.
    """
    saved: Saved = {}
    artwork_ids = (work.artwork_id,)
    try:
        wikiart = await run_in_threadpool(curator.library.wikiart_per_hour)
        wikipedia = await run_in_threadpool(curator.library.uses_wikipedia)
        web = await run_in_threadpool(curator.library.web.state)
        lists = await run_in_threadpool(curator.library.catalog.lists.lists)
        task = curating_task(
            artwork_ids,
            saved,
            work.choices,
            lists=lists,
            wikiart=wikiart is not None,
            wikipedia=wikipedia,
            web=web == "ready",
        )
        outcome = await curator.run(task, on_step=on_step, on_doing=on_doing)
    except NoModelError:
        return WorkResult("no-model", f"The Curator has no model. {NOTHING_CHANGED}")
    if outcome.problem == "unreachable":
        return WorkResult("lost", f"The model does not answer. {NOTHING_CHANGED}")
    if outcome.waits_until is not None:
        return WorkResult(
            "waits",
            "This work waits until WikiArt can be asked again, within the hour.",
            waits_until=outcome.waits_until,
        )
    if outcome.result != "Done":
        return WorkResult(
            "failed", f"{outcome.result}. {NOTHING_CHANGED}", _failure_of(outcome)
        )
    curation = saved.get(work.artwork_id)
    if curation is None:
        return WorkResult(
            "failed",
            f"The Curator ended without saving details. {NOTHING_CHANGED}",
            "answers",
        )
    try:
        record = await run_in_threadpool(
            curator.library.catalog.save_curation,
            work.artwork_id,
            curation,
            choices=work.choices,
            publish=False,
        )
    except NotArtError:
        return WorkResult("gone", f"This work is no longer art. {NOTHING_CHANGED}")
    if record is None:
        return WorkResult("gone", "This work is no longer in your art folder.")
    if record.curation_status == "curated":
        return WorkResult("curated", "Curated.")
    return WorkResult("unable-to-match", "Unable to match. The notes say why.")
