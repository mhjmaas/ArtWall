"""Asking sources again that did not answer, when the Curator is about to give a work
up, whoever asked them before: Artwall or the Curator.

It is part of saving "no clear match", so it happens whatever the model does. Until then
a source had time to recover, and after a match nothing has to be asked. Each request is
asked again once, so a model that keeps saving comes to its end.
"""

from __future__ import annotations

import json
from collections.abc import Collection
from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import RunContext

from artwall.curator.curating.texts import listed
from artwall.curator.tools.answers import MAX_ANSWER_CHARACTERS, Answer
from artwall.curator.tools.artist_works import listed_works
from artwall.curator.tools.compared import Users, passed_by, users_work
from artwall.curator.tools.searching import Asked, answer_of, ask_each, identity_of
from artwall.curator.unanswered import SECONDS_FOR_ANSWER, Request
from artwall.curator.workbench import Workbench
from artwall.lookup.exceptions import SourceSpentError
from artwall.lookup.source import Source

ROOM = MAX_ANSWER_CHARACTERS - 5_000
"""For what the sources have, beside what the answer to a save tells otherwise."""
ANSWERED = (
    "These sources did not answer before, and do now. Look at what they have before you"
    " are done. When a result is clearly the same work, save the details again with it"
    " as result. When none is, only make sure that your notes do not say that one of"
    " them did not answer."
)
NOTHING_NEW = "Artwall asked {sources} again, now with an answer, but nothing new."
STILL_SILENT = (
    "Artwall asked {sources} again, still without an answer. Artwall adds that to your"
    " notes itself."
)
NO_ROOM = (
    "Other sources answered too. Ask them again if none of these is the same work."
)


@dataclass
class AskedAgain:
    """What came of asking again."""

    steps: list[str] = field(default_factory=list)
    failed: set[str] = field(default_factory=set)
    """The steps of the sources that did not answer again."""
    found: list[object] = field(default_factory=list)
    """What is new, for the model."""
    nothing_new: list[str] = field(default_factory=list)
    """The names of the sources that answered, all without anything new."""
    still_silent: list[str] = field(default_factory=list)

    @property
    def changes(self) -> list[str]:
        """What the model hears of the sources without anything new, for its notes."""
        about = ((NOTHING_NEW, self.nothing_new), (STILL_SILENT, self.still_silent))
        return [
            message.format(sources=listed(sources))
            for message, sources in about
            if sources
        ]


async def ask_again(ctx: RunContext[Workbench], artwork_id: str) -> AskedAgain:
    """Ask again what sources did not answer for a work, in the order in which it was
    asked, until the work is recognized. The model has to be able to look at what they
    have, so near the end of the task they are not asked and count as silent. So does
    what is left for a source that stays silent."""
    async with ctx.deps.unanswered.one_at_a_time:
        requests = ctx.deps.unanswered.to_ask_again(artwork_id)
        if not requests:
            return AskedAgain()
        users = await users_work(ctx.deps, None)
        return await _ask_all(ctx, artwork_id, requests, users)


async def _ask_all(
    ctx: RunContext[Workbench],
    artwork_id: str,
    requests: list[Request],
    users: Users | None,
) -> AskedAgain:
    workbench, unanswered = ctx.deps, ctx.deps.unanswered
    asked = AskedAgain()
    sources = (await run_in_threadpool(workbench.in_use)).by_id
    without_new: list[str] = []
    with_new: set[str] = set()
    silent_for: set[tuple[str, str]] = set()
    for number, request in enumerate(requests):
        source = sources.get(request.source_id)
        if source is None:
            unanswered.remove(request)
            continue
        seconds = _seconds_for_one(ctx, len(requests) - number)
        if not unanswered.start_asking_again(request) or seconds <= 0:
            continue
        if (source.id, request.what) in silent_for:
            continue
        try:
            answer, recognized = await _ask_one(
                workbench, source, request, users, seconds
            )
        except SourceSpentError:
            workbench.without_wikiart = True
            continue
        asked.steps += answer.steps
        asked.failed |= answer.failed
        if answer.value:
            with_new.add(source.name)
            asked.found.append(answer.value)
        elif unanswered.is_open(request):
            asked.still_silent.append(source.name)
            silent_for.add((source.id, request.what))
        elif not answer.failed:
            without_new.append(source.name)
        if recognized:
            asked.found = [answer.value]
            break
    silent = unanswered.silent(artwork_id)
    asked.still_silent = list(dict.fromkeys(asked.still_silent))
    asked.nothing_new = [
        name for name in dict.fromkeys(without_new) if name not in {*with_new, *silent}
    ]
    return asked


def _seconds_for_one(ctx: RunContext[Workbench], to_ask: int) -> float:
    """Return how long the next request may take, or nothing when the model needs what
    is left of the task. Each gets its share, so that a slow source leaves time for the
    others."""
    if not ctx.deps.can_decide(ctx.usage.requests):
        return 0.0
    return ctx.deps.seconds_for(SECONDS_FOR_ANSWER, to_ask)


async def _ask_one(
    workbench: Workbench,
    source: Source,
    request: Request,
    users: Users | None,
    seconds: float,
) -> tuple[Answer, bool]:
    """Ask a source again. Return its answer, and whether the work was recognized in
    it. The answer has no value when that gives nothing new."""
    before, words = len(workbench.recognized), request.words
    if request.what == "works":
        answer = await listed_works(
            workbench, [source], words, users, most_seconds=seconds
        )
        what, has_new = "works_by", bool(answer.value["works"])
    else:
        passed = passed_by(workbench, users[0]) if users else set()
        [asked] = await ask_each(workbench, [source], words, users, seconds)
        new = _without_known(workbench, asked, passed)
        answer = answer_of(workbench, [new], words)
        what, has_new = "searched_for", bool(new.results)
    told = {what: words, **answer.value} if has_new else None
    recognized = len(workbench.recognized) > before
    return Answer(told, answer.steps, failed=answer.failed), recognized


def _without_known(
    workbench: Workbench, asked: Asked, recognized: Collection[str]
) -> Asked:
    """Return what a source found without what the task has already. One that shows the
    work stays, because the task does not know that yet, unless its picture is among
    those in which the work was recognized before."""
    earlier = map(workbench.library.recent.get, workbench.references)
    known = {identity_of(one.source, one.result) for one in earlier if one is not None}
    new = [
        (result, close)
        for result, close in asked.results
        if identity_of(asked.source, result) not in known
        or (close and close.same and result.picture not in recognized)
    ]
    return replace(asked, results=new)


def answered_since(asked: AskedAgain) -> dict[str, object]:
    """Return what is new for the model, without the last ones when it is too much at
    once. Nothing when nothing is."""
    found = asked.found
    if not found:
        return {}
    told: dict[str, object] = {"why": ANSWERED, "found": found}
    while found and len(json.dumps(told)) > ROOM:
        found = found[:-1]
        told = {"why": ANSWERED, "found": found, "left_out": NO_ROOM}
    return {"answered_since": told}
