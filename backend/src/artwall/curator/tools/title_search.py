"""Searching the title of the user's work alone, after a search that recognized nothing.

A source can have a work under its engraver or its publisher, or spell the artist's name
in another way. Then only a search without the artist finds it. It costs requests, so
Artwall does it once for a work of a task, and tells only what the results so far do
not have. A title can also have an ending that the source lacks, such as "from Birds of
America", so when the title recognizes nothing, it is searched once more without that.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, replace

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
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
    without_ending,
    words_key,
)
from artwall.curator.unanswered import OutOfTimeError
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


@dataclass(frozen=True)
class TitleSearch:
    """What came of searching a title."""

    title: TitleAlone
    asked: list[Asked]
    cut_short: frozenset[str] = frozenset()
    """The sources, by ID, that had less time than one gets, and did not answer in it. So
    it was Artwall that had no time for them."""

    @property
    def recognized(self) -> bool:
        """Whether the work was recognized in what it found."""
        return any(one.recognized for one in self.asked)

    @property
    def silent(self) -> list[Source]:
        """The sources that did not answer for now."""
        return [one.source for one in self.asked if one.error and one.error.temporary]


@dataclass(frozen=True)
class FoundByTitle:
    """What the model hears of searching a title."""

    title: TitleAlone
    answer: SearchAnswer
    recognized: bool
    has_new: bool


@dataclass
class TitleSearches:
    """The searches for the title of a work, with what there is to tell."""

    done: list[TitleSearch]
    steps: tuple[str, ...] = ()
    failed: frozenset[str] = frozenset()
    """The steps of the sources that did not answer."""
    told: FoundByTitle | None = None
    """What the model hears: of the title without its ending only when that recognized
    the work, and then nothing of the whole title."""


async def with_title_search(
    workbench: Workbench, found: SearchAnswer, searched: list[Asked], users: Users
) -> SearchAnswer:
    """Return what a search found, with what the title alone finds in the sources that
    answered, when the work was not recognized yet and its title was not searched
    before. One that did not answer for now is asked for it later."""
    answering = [one.source for one in searched if one.error is None]
    silent = [one.source for one in searched if one.error and one.error.temporary]
    searches = await search_titles(workbench, answering, users, ask_later=silent)
    if not answering:
        return found
    told = _together(found, searches.told) if searches.told else found
    return replace(
        told,
        steps=found.steps + searches.steps,
        failed=found.failed | searches.failed,
    )


async def search_titles(
    workbench: Workbench,
    sources: list[Source],
    users: Users,
    ask_later: list[Source] | None = None,
) -> TitleSearches:
    """Search the title of a work in these sources, and without its ending when that
    recognizes nothing, as far as either is still to be done. A source that does not
    answer the first is not asked for the second. Those to ask later are asked once
    more before the work is given up, and so are those that do not answer now."""
    record, later = users[0], list(ask_later or [])
    done = []
    for still_to_search in (title_to_search, shorter_to_search):
        title = still_to_search(workbench, record)
        if title is None:
            continue
        for source in later:
            workbench.unanswered.add(source, title.asked_of(source), record.id)
        search = await _search(workbench, sources, title, users)
        done.append(search)
        sources = [one.source for one in search.asked if one.error is None]
        if ask_later is not None:
            later += search.silent
    return _told(workbench, done)


def _told(workbench: Workbench, done: list[TitleSearch]) -> TitleSearches:
    """Return what there is to tell of the searches, with a step for every source."""
    searches = TitleSearches(done)
    for one in done:
        # The last one is the only one that can have recognized the work.
        tell = one.recognized or not (one.title.without_ending or done[-1].recognized)
        new = only_new(workbench, one.asked) if tell else []
        told = {found.source.id for found in new}
        rest = [found.only([]) for found in one.asked if found.source.id not in told]
        for asked in (rest, new):
            answer = answer_of(workbench, asked, one.title.words)
            searches.steps += answer.steps
            searches.failed |= answer.failed
        if tell:
            has_new = any(found.results for found in new)
            searches.told = FoundByTitle(one.title, answer, one.recognized, has_new)
    return searches


def title_to_search(workbench: Workbench, record: ArtworkRecord) -> TitleAlone | None:
    """Return the title that Artwall still has to search for a work, or None: when the
    work was recognized, when its title was searched, or compared with what a search for
    the same words found, when it has none, or when the model needs the time."""
    if record.id in workbench.searched_titles or not _can_search(workbench, record):
        return None
    title = title_alone(record)
    if title is None or _is_compared(workbench, record, title):
        return None
    return title


def shorter_to_search(workbench: Workbench, record: ArtworkRecord) -> TitleAlone | None:
    """Return the title without its ending, once the search for the whole title is over
    and the work was not recognized. Whoever searches the whole title goes on with this
    one, so another search in the same turn leaves it alone. None when it has no ending,
    or for the reasons for which the title is not searched."""
    if record.id in workbench.searched_shorter or not _can_search(workbench, record):
        return None
    title = title_alone(record)
    whole = (record.id, words_key(title.words)) if title else None
    if title is None or whole not in workbench.done_comparing:
        return None
    words = without_ending(title.words)
    if words is None:
        return None
    shorter = TitleAlone(words, title.has_no_artist, without_ending=True)
    return None if _is_compared(workbench, record, shorter) else shorter


def _can_search(workbench: Workbench, record: ArtworkRecord) -> bool:
    """Tell whether searching is still of use for a work, and leaves the model time."""
    if passed_by(workbench, record):
        return False
    return workbench.seconds_left() >= SECONDS_TO_DECIDE


def _is_compared(
    workbench: Workbench, record: ArtworkRecord, title: TitleAlone
) -> bool:
    return (record.id, words_key(title.words)) in workbench.compared_words


async def _search(
    workbench: Workbench, sources: list[Source], title: TitleAlone, users: Users
) -> TitleSearch:
    """Search a title of a work, which happens once in a task, with a limited time for
    each source, and for both searches for a work together."""
    artwork_id = users[0].id
    searched = (
        workbench.searched_shorter
        if title.without_ending
        else workbench.searched_titles
    )
    # Before waiting for the sources, because a model can search twice in one turn.
    searched.add(artwork_id)
    words = artwork_id, words_key(title.words)
    workbench.compared_words.add(words)
    workbench.searched_names.add(name_key(title.words))
    started = time.monotonic()
    before = workbench.title_seconds.get(artwork_id, 0.0)

    given: list[float] = []

    def seconds() -> float:
        """Return how long the next source may take, and note it."""
        most = min(
            SECONDS_FOR_ONE,
            SECONDS_FOR_ALL - before - (time.monotonic() - started),
            workbench.seconds_left() - SECONDS_TO_DECIDE,
        )
        given.append(most)
        return most

    asked = await ask_each(
        workbench,
        sources,
        title.words,
        users,
        seconds,
        by_title=True,
        without_ending=title.without_ending,
    )
    workbench.title_seconds[artwork_id] = before + time.monotonic() - started
    workbench.done_comparing.add(words)
    cut_short = frozenset(
        one.source.id
        for one, most in zip(asked, given, strict=True)
        if isinstance(one.error, OutOfTimeError) and most < SECONDS_FOR_ONE
    )
    return TitleSearch(title, asked, cut_short)


def _together(found: SearchAnswer, by_title: FoundByTitle) -> SearchAnswer:
    """Return the answer with what the title found. Without room for both, that is the
    one with the recognized work, or else what the model searched for itself."""
    title = by_title.title
    about = {"words": title.words, "why": title.why}
    more = {"title_search": {**about, **by_title.answer.value}}
    value = {**found.value, **more}
    if len(json.dumps(value)) > MAX_ANSWER_CHARACTERS - ROOM_FOR_THE_REST:
        value = {"sources": [], "left_out": NO_ROOM, **more}
        if not by_title.recognized:
            value = found.value
    return replace(found, value=value)
