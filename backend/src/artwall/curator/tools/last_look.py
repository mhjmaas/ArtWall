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
from artwall.curator.tools.searching import switched_on
from artwall.curator.tools.title_search import (
    FoundByTitle,
    search_titles,
    shorter_to_search,
    title_to_search,
)
from artwall.curator.workbench import Workbench

LOOK = (
    "Look at them before you are done. When one is clearly the same work, save the"
    " details again with it as result."
)
WHEN_KEPT = " When none is, leave it at what you saved."
WHEN_REFUSED = " When none is, save again as the problem asks."


def _told_by_title(found: FoundByTitle, *, kept: bool) -> dict[str, object]:
    """What the model hears of what the title found."""
    what_to_do = LOOK + (WHEN_KEPT if kept else WHEN_REFUSED)
    about = {"words": found.title.words, "why": found.title.why, "next": what_to_do}
    return {"title_search": {**about, **found.answer.value}}


@dataclass
class LastLook:
    """What came of the last look."""

    again: AskedAgain = field(default_factory=AskedAgain)
    by_title: FoundByTitle | None = None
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
        more = _told_by_title(self.by_title, kept=kept)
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
        title = title_to_search(workbench, record)
        shorter = shorter_to_search(workbench, record)
        if not open_ones and title is None and shorter is None:
            return LastLook()
        try:
            users = await users_work(ctx, record.id)
        except ToolProblemError:
            users = None  # Then nothing is compared.
        again = await ask_again(ctx, record.id, users)
        look = LastLook(again, steps=again.steps, failed=again.failed)
        if users is not None and can_decide(ctx):
            await _search_titles(ctx, users, look)
    return look


async def _search_titles(
    ctx: RunContext[Workbench], users: Users, look: LastLook
) -> None:
    """Search the title, if that is still to be done, and add what comes of it. A source
    that has just been silent is not asked for it as well."""
    workbench, again = ctx.deps, look.again
    sources = [
        source
        for source in (await switched_on(workbench)).first
        if source.name not in again.still_silent
    ]
    if not sources:
        return
    searches = await search_titles(workbench, sources, users)
    look.steps += searches.steps
    look.failed |= searches.failed
    for one in searches.done:
        for source in one.silent:
            request = one.title.asked_of(source)
            if one.title.without_ending and source.id in one.cut_short:
                # It answered the rest, and the whole title took the time for this.
                workbench.unanswered.remove(request)
                continue
            # There is no later in this task, so this was the one time.
            workbench.unanswered.start_asking_again(request)
            if not one.title.without_ending:
                again.still_silent.append(source.name)
    again.nothing_new = [
        name for name in again.nothing_new if name not in again.still_silent
    ]
    if searches.told is not None and searches.told.has_new:
        look.by_title = searches.told
