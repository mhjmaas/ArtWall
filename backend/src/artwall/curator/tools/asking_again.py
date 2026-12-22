"""Asking sources again that did not answer, when the Curator is about to give a work
up.

It is part of saving "no clear match", so it happens whatever the model does. Until
then a source had time to recover, and after a match nothing has to be asked. Each
request is asked again once, so a model that keeps saving comes to its end.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from pydantic_ai import RunContext

from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.answers import MAX_ANSWER_CHARACTERS, Answer
from artwall.curator.tools.artist_works import listed_works
from artwall.curator.tools.compared import SECONDS_TO_DECIDE, Users, users_work
from artwall.curator.tools.searching import (
    Asked,
    answer_of,
    ask_each,
    enabled_sources,
    only_new,
    result_for_model,
    waiting,
    without_known,
)
from artwall.curator.unanswered import Request
from artwall.curator.workbench import Workbench
from artwall.lookup.source import Source
from artwall.lookup.spent import SourceSpentError

WHY = (
    "These sources did not answer before, and do now. Look at what they have before you"
    " are done. When a result is clearly the same work, save the details again with it"
    " as result. When none is, leave it at what you saved, unless your notes say that"
    " one of them did not answer: then save again without that."
)
NOTHING_NEW = (
    "These sources did not answer before. Artwall asked them again, and now they did,"
    " with nothing new. What you saved stays. Only when your notes say that one of them"
    " did not answer, save the details again without that."
)
STILL_SILENT = (
    "Artwall asked these sources again, and they still did not answer. Artwall adds"
    " that to your notes itself. What you saved stays. Only when your notes say it as"
    " well, save the details again without that."
)
NO_ROOM = (
    "Other sources answered too. Ask them again if none of these is the same work."
)
REQUESTS_TO_DECIDE = 6
"""How many requests to the model it leaves, to look at both pictures and save again. A
task that runs out of them saves nothing, not even what it saved before."""
SECONDS_FOR_ONE = 120.0
"""How long one request may take, which is enough for the list of an artist. A busy
source can ask to wait for an hour."""
ROOM = MAX_ANSWER_CHARACTERS - 5_000
"""For what the sources have, beside what the answer to a save tells otherwise."""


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
    def told(self) -> dict[str, object]:
        """What the model hears of it."""
        told: dict[str, object] = {}
        if self.found:
            told["answered_since"] = _that_fits(self.found)
        if self.nothing_new:
            told["nothing_new"] = {"sources": self.nothing_new, "why": NOTHING_NEW}
        if self.still_silent:
            told["still_silent"] = {"sources": self.still_silent, "why": STILL_SILENT}
        return told


async def ask_again(ctx: RunContext[Workbench], artwork_id: str) -> AskedAgain:
    """Ask again what sources did not answer for a work, in the order in which it was
    asked, until the work is recognized. The model has to be able to look at what they
    have, so near the end of the task they are not asked and count as silent."""
    workbench, unanswered = ctx.deps, ctx.deps.unanswered
    asked = AskedAgain()
    async with unanswered.one_at_a_time:
        requests = unanswered.to_ask_again(artwork_id)
        if not requests:
            return asked
        sources = await enabled_sources(workbench)
        try:
            users = await users_work(ctx, artwork_id)
        except ToolProblemError:
            users = None  # Then nothing is compared.
        without_new: list[str] = []
        with_new: set[str] = set()
        for number, request in enumerate(requests):
            source = sources.get(request.source_id)
            if source is None:
                unanswered.remove(request)
                continue
            seconds = _seconds_for_one(ctx, len(requests) - number)
            if not unanswered.start_asking_again(request) or seconds <= 0:
                continue
            answer, recognized = await _ask_one(ctx, source, request, users, seconds)
            asked.steps += answer.steps
            asked.failed |= answer.failed
            if answer.value:
                with_new.add(source.name)
                asked.found.append(answer.value)
            elif unanswered.is_open(request):
                asked.still_silent.append(source.name)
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
    if ctx.deps.most_requests - ctx.usage.requests < REQUESTS_TO_DECIDE:
        return 0.0
    left = ctx.deps.seconds_left() - SECONDS_TO_DECIDE
    return min(SECONDS_FOR_ONE, left / to_ask)


async def _ask_one(
    ctx: RunContext[Workbench],
    source: Source,
    request: Request,
    users: Users | None,
    seconds: float,
) -> tuple[Answer, bool]:
    """Ask a source again. Return its answer, and whether the work was recognized in
    it. The answer has no value when that gives nothing new."""
    workbench = ctx.deps
    before = len(workbench.recognized)
    ask = _list_again if request.what == "works" else _search_again
    try:
        answer = await ask(ctx, source, request, users, seconds)
    except SourceSpentError as spent:
        raise waiting(workbench, spent) from spent
    return answer, len(workbench.recognized) > before


async def _list_again(
    ctx: RunContext[Workbench],
    source: Source,
    request: Request,
    users: Users | None,
    seconds: float,
) -> Answer:
    like = users[0].id if users else None
    listed = await listed_works(ctx, [source], request.words, like, seconds=seconds)
    has_new = bool(listed.value["works"])
    told = {"works_by": request.words, **listed.value} if has_new else None
    return Answer(told, listed.steps, failed=listed.failed)


async def _search_again(
    ctx: RunContext[Workbench],
    source: Source,
    request: Request,
    users: Users | None,
    seconds: float,
) -> Answer:
    """Search again, for all that is new, as the model would have had it. Of a search
    that Artwall added itself, or without room for all, that is the closest."""
    workbench, words = ctx.deps, request.words
    results = await ask_each(
        workbench,
        [source],
        words,
        users,
        lambda: seconds,
        by_title=request.by_title,
    )
    new = without_known(workbench, results)
    if request.by_title or not _has_room(new):
        # A source without anything new is left out there, but keeps its step.
        new = only_new(workbench, results) or new
    answer = answer_of(workbench, new, words)
    has_new = any(one.results for one in new)
    told = {"searched_for": words, **answer.value} if has_new else None
    return Answer(told, answer.steps, failed=answer.failed)


def _has_room(asked: list[Asked]) -> bool:
    told = [result_for_model("", result) for one in asked for result in one.results]
    return len(json.dumps(told)) < ROOM


def _that_fits(found: list[object]) -> dict[str, object]:
    """Return what the model gets, without the last ones when it is too much at once."""
    told: dict[str, object] = {"why": WHY, "found": found}
    while found and len(json.dumps(told)) > ROOM:
        found = found[:-1]
        told = {"why": WHY, "found": found, "left_out": NO_ROOM}
    return told
