"""Searching the title of the user's work alone, after a search that recognized nothing.

A source can have a work under its engraver or its publisher, or spell the artist's name
in another way. Then only a search without the artist finds it. It costs requests, so
Artwall does it once for a work of a task, and tells only what the results so far do
not have.
"""

from __future__ import annotations

import json
import time
from dataclasses import replace

from artwall.artworks.record import ArtworkRecord
from artwall.curator.tools.answers import MAX_ANSWER_CHARACTERS
from artwall.curator.tools.compared import SECONDS_TO_DECIDE, Users, passed_by
from artwall.curator.tools.searching import (
    Asked,
    SearchAnswer,
    answer_of,
    ask_each,
    only_new,
)
from artwall.curator.tools.title_alone import (
    TitleAlone,
    title_alone,
    words_key,
)
from artwall.curator.workbench import Workbench
from artwall.lookup.source import Source

SECONDS_FOR_ONE = 30.0
"""How long one source may take. The Curator's requests wait for a busy source, which can
ask for an hour, and the model has to hear what it searched for itself."""
SECONDS_FOR_ALL = 90.0
"""How long the sources may take together, however many are on."""
NO_ROOM = "There was no room for the results of your own search."
ROOM_FOR_THE_REST = 1_000
"""What an answer also tells, beside the results."""


async def with_title_search(
    workbench: Workbench, found: SearchAnswer, searched: list[Asked], users: Users
) -> SearchAnswer:
    """Return what a search found, with what the title alone finds in the sources that
    answered, when the work was not recognized yet and its title was not searched
    before. One that did not answer for now is asked for it later."""
    record = users[0]
    title = title_to_search(workbench, record)
    if title is None:
        return found
    for one in searched:
        if one.error is not None and one.error.temporary:
            workbench.unanswered.add(one.source, title.asked_of(one.source), record.id)
    answering = [one.source for one in searched if one.error is None]
    asked = await search_title(workbench, answering, title, users)
    if not answering:
        return found
    by_title = answer_of(workbench, only_new(workbench, asked), title.words)
    return _together(
        found, by_title, title, recognized=any(one.recognized for one in asked)
    )


def title_to_search(workbench: Workbench, record: ArtworkRecord) -> TitleAlone | None:
    """Return the title that Artwall still has to search for a work, or None: when the
    work was recognized, when its title was searched, or compared with what a search for
    the same words found, when it has none, or when the model needs the time."""
    if passed_by(workbench, record) or record.id in workbench.searched_titles:
        return None
    if workbench.seconds_left() < SECONDS_TO_DECIDE:
        return None
    title = title_alone(record)
    if title is None or (record.id, words_key(title.words)) in workbench.compared_words:
        return None
    return title


async def search_title(
    workbench: Workbench, sources: list[Source], title: TitleAlone, users: Users
) -> list[Asked]:
    """Search the title of a work in these sources, which happens once in a task, with
    a limited time for each."""
    # Before waiting for the sources, because a model can search twice in one turn.
    workbench.searched_titles.add(users[0].id)
    workbench.compared_words.add((users[0].id, words_key(title.words)))
    ends_at = time.monotonic() + SECONDS_FOR_ALL

    def seconds() -> float:
        return min(
            SECONDS_FOR_ONE,
            ends_at - time.monotonic(),
            workbench.seconds_left() - SECONDS_TO_DECIDE,
        )

    return await ask_each(
        workbench, sources, title.words, users, seconds, by_title=True
    )


def _together(
    found: SearchAnswer, by_title: SearchAnswer, title: TitleAlone, *, recognized: bool
) -> SearchAnswer:
    """Return both answers as one. Without room for both, that is the one with the
    recognized work, or else what the model searched for itself."""
    more = {"title_search": {"words": title.words, "why": title.why, **by_title.value}}
    value = {**found.value, **more}
    if len(json.dumps(value)) > MAX_ANSWER_CHARACTERS - ROOM_FOR_THE_REST:
        value = {"sources": [], "left_out": NO_ROOM, **more}
        if not recognized:
            value = found.value
    return replace(
        found,
        value=value,
        steps=found.steps + by_title.steps,
        failed=found.failed | by_title.failed,
    )
