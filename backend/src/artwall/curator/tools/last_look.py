"""The last look before the Curator gives a work up: asking the sources again that did
not answer, and searching the title without the artist when nobody did.

It is part of saving "no clear match", so it happens whatever the model does, and in one
round, so that the model hears all of it at once.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord
from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.asking_again import (
    NO_ROOM,
    ROOM,
    AskedAgain,
    ask_again,
    can_decide,
)
from artwall.curator.tools.compared import Users, users_work
from artwall.curator.tools.searching import (
    SearchAnswer,
    answer_of,
    only_new,
    switched_on,
)
from artwall.curator.tools.title_search import (
    TitleAlone,
    search_title,
    title_to_search,
)
from artwall.curator.workbench import Workbench

LOOK = (
    "Look at them before you are done. When one is clearly the same work, save the"
    " details again with it as result."
)
WHEN_KEPT = " When none is, leave it at what you saved."
WHEN_REFUSED = " When none is, save again as the problem asks."


@dataclass(frozen=True)
class _ByTitle:
    """What the title alone found that is new."""

    title: TitleAlone
    answer: SearchAnswer
    recognized: bool

    def told(self, *, kept: bool) -> dict[str, object]:
        """What the model hears of it."""
        what_to_do = LOOK + (WHEN_KEPT if kept else WHEN_REFUSED)
        about = {"words": self.title.words, "why": self.title.why, "next": what_to_do}
        return {"title_search": {**about, **self.answer.value}}


@dataclass
class LastLook:
    """What came of the last look."""

    again: AskedAgain = field(default_factory=AskedAgain)
    by_title: _ByTitle | None = None
    """None when there was nothing to search, or nothing new."""
    steps: list[str] = field(default_factory=list)
    failed: set[str] = field(default_factory=set)
    """The steps of the sources that did not answer."""

    def told(self, *, kept: bool) -> dict[str, object]:
        """What the model hears of it, by whether its save was kept. Without room for
        everything, that is the recognized work, or else what it searched for itself."""
        told = self.again.told(kept=kept)
        if self.by_title is None:
            return told
        more = self.by_title.told(kept=kept)
        if len(json.dumps({**told, **more})) <= ROOM:
            return {**told, **more}
        if self.by_title.recognized:
            told.pop("answered_since", None)
            return {**told, **more, "left_out": NO_ROOM}
        return told


async def look_once_more(ctx: RunContext[Workbench], record: ArtworkRecord) -> LastLook:
    """Ask the sources what is still open for a work, until it is recognized. The record
    is the one that the Curator may know."""
    workbench = ctx.deps
    async with workbench.unanswered.one_at_a_time:
        open_ones = workbench.unanswered.to_ask_again(record.id)
        if not open_ones and title_to_search(workbench, record) is None:
            return LastLook()
        try:
            users = await users_work(ctx, record.id)
        except ToolProblemError:
            users = None  # Then nothing is compared.
        again = await ask_again(ctx, record.id, users)
        look = LastLook(again, steps=again.steps, failed=again.failed)
        if users is not None and can_decide(ctx):
            await _search_title(ctx, users, look)
    return look


async def _search_title(
    ctx: RunContext[Workbench], users: Users, look: LastLook
) -> None:
    """Search the title, if that is still to be done, and add what comes of it. A source
    that has just been silent is not asked for it as well."""
    workbench, again = ctx.deps, look.again
    title = title_to_search(workbench, users[0])
    sources = [
        source
        for source in (await switched_on(workbench)).first
        if source.name not in again.still_silent
    ]
    if title is None or not sources:
        return
    asked = await search_title(workbench, sources, title, users)
    for one in asked:
        if one.error is not None and one.error.temporary:
            # There is no later in this task, so this was the one time.
            workbench.unanswered.start_asking_again(title.asked_of(one.source))
            again.still_silent.append(one.source.name)
    again.nothing_new = [
        name for name in again.nothing_new if name not in again.still_silent
    ]
    new = only_new(workbench, asked)
    told = {one.source.id for one in new}
    # Those without anything new are left out there, but keep their step.
    rest = [one.only([]) for one in asked if one.source.id not in told]
    look.steps += answer_of(workbench, rest, title.words).steps
    answer = answer_of(workbench, new, title.words)
    look.steps += answer.steps
    look.failed |= answer.failed
    if any(one.results for one in new):
        recognized = any(one.recognized for one in asked)
        look.by_title = _ByTitle(title, answer, recognized)
