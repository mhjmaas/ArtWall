"""Searching the sources that are on, for the tools that search, and what a model gets
of a result."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool

from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import Users, compared_results, how_close
from artwall.curator.unanswered import Request
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.comparing import Close
from artwall.lookup.client import SourceError
from artwall.lookup.found_text import shortened
from artwall.lookup.pace import Priority
from artwall.lookup.search import SourceResult, search
from artwall.lookup.source import WIKIART_ID, WIKIPEDIA_ID, Source
from artwall.lookup.spent import SourceSpentError

WAITS = "WikiArt was asked as often as it allows in an hour, so this work waits."
SEARCHING_WIKIART = "search WikiArt"
MAX_DESCRIPTION = 1_500
"""How much of a description a model gets with each result. Some museums tell pages
about a work, and ten of those would leave no room for the rest."""

MOST_NEW = 3
"""How many new results of each source the model gets of what it did not search itself."""


@dataclass(frozen=True)
class SwitchedOn:
    """The sources that are on, by when they are asked."""

    first: list[Source]
    """Those that are searched first, in the user's order."""
    wikiart: Source | None
    wikipedia: Source | None

    @property
    def none(self) -> bool:
        """Whether every source is off."""
        return not self.first and self.wikiart is None and self.wikipedia is None


@dataclass(frozen=True)
class SearchAnswer(Answer):
    """What the sources answered, by source."""

    value: dict[str, object]


def result_for_model(reference: str, result: SourceResult) -> dict[str, object]:
    return {
        "reference": reference,
        "title": result.title,
        "artist": result.artist,
        "year": result.year,
        "style": result.style,
        "description": result.description
        and shortened(result.description, MAX_DESCRIPTION),
        "tags": list(result.tags),
        "link": result.link,
        "has_picture": result.picture is not None,
    }


def waiting(workbench: Workbench, spent: SourceSpentError) -> ToolProblemError:
    """End the task, because its work waits for WikiArt."""
    workbench.waits_until = spent.again_at
    return ToolProblemError(SEARCHING_WIKIART, WAITS)


async def enabled_sources(workbench: Workbench) -> dict[str, Source]:
    """Return the sources that are on, by their IDs, in the user's order."""
    return {
        source.id: source
        for source in await run_in_threadpool(workbench.library.sources.list)
        if source.enabled
    }


async def switched_on(workbench: Workbench) -> SwitchedOn:
    """Return the sources that are on, with WikiArt and Wikipedia by themselves."""
    sources = await enabled_sources(workbench)
    wikiart = sources.pop(WIKIART_ID, None)
    wikipedia = sources.pop(WIKIPEDIA_ID, None)
    return SwitchedOn(list(sources.values()), wikiart, wikipedia)


@dataclass(frozen=True)
class Asked:
    """What came of searching one source."""

    source: Source
    results: tuple[SourceResult, ...] = ()
    close: dict[int, Close] = field(default_factory=dict)
    """How close their pictures are to the user's, by their place in the results."""
    error: SourceError | None = None
    """Why it could not be searched."""

    @property
    def same(self) -> list[int]:
        """The places of the results in whose pictures the work was recognized."""
        return [number for number, one in self.close.items() if one.same]

    @property
    def recognized(self) -> bool:
        """Whether the work was recognized in what it found."""
        return bool(self.same)

    def only(self, numbers: Sequence[int]) -> Asked:
        """Return it with only the results at these places, in this order."""
        return replace(
            self,
            results=tuple(self.results[number] for number in numbers),
            close={
                place: self.close[number]
                for place, number in enumerate(numbers)
                if number in self.close
            },
        )


async def searched(
    workbench: Workbench,
    sources: list[Source],
    words: str,
    users: Users | None = None,
) -> SearchAnswer:
    """Search the sources, and return what the model gets of it."""
    asked = await ask_each(workbench, sources, words, users)
    return answer_of(workbench, asked, words)


async def ask_each(
    workbench: Workbench,
    sources: list[Source],
    words: str,
    users: Users | None = None,
    seconds: Callable[[], float] | None = None,
    *,
    by_title: bool = False,
    without_ending: bool = False,
) -> list[Asked]:
    """Search the sources one after the other, and compare what they find with the
    user's work, if given. One that fails tells why, except that an hour that is spent
    ends the search. With seconds, which is asked before each source, that one has to
    answer within those. By title is for a search that Artwall adds itself, also without
    the ending of the title."""
    asked = []
    artwork_id = users[0].id if users else None
    for source in sources:
        request = Request(
            source.id,
            "search",
            words,
            by_title=by_title,
            without_ending=without_ending,
        )
        most = seconds() if seconds else None
        if most is not None and most <= 0:
            workbench.unanswered.add(source, request, artwork_id)
            asked.append(Asked(source, error=_no_time_for(source)))
            continue
        workbench.doing(f"Searching {source.name} for “{words}”")
        try:
            results = await workbench.unanswered.answer(
                source,
                request,
                artwork_id,
                search(
                    source, words, workbench.library.courtesy, priority=Priority.CURATOR
                ),
                most,
            )
        except SourceSpentError:
            raise
        except SourceError as error:
            asked.append(Asked(source, error=error))
            continue
        close = (
            await compared_results(workbench, source, results, users) if users else {}
        )
        asked.append(Asked(source, tuple(results), close))
    return asked


def _no_time_for(source: Source) -> SourceError:
    message = f"There was no time left to ask {source.name}."
    return SourceError("busy", message, temporary=True)


def answer_of(workbench: Workbench, asked: list[Asked], words: str) -> SearchAnswer:
    """Return what the model gets of a search. It can name each result from now on."""
    answers: list[dict[str, object]] = []
    steps: list[str] = []
    failed: list[str] = []
    for one in asked:
        name = one.source.name
        if one.error is not None:
            answers.append({"source": name, "problem": str(one.error)})
            failed.append(f"Could not search {name}: {one.error}")
            steps.append(failed[-1])
            continue
        references = workbench.library.recent.remember(one.source, one.results)
        workbench.references.update(references)
        told = list(map(result_for_model, references, one.results))
        for number, close in one.close.items():
            told[number] |= how_close(close)
        steps.append(f"Searched {name} for “{words}”")
        if one.recognized:
            steps.append(f"Recognized the work in a picture from {name}")
        answers.append({"source": name, "results": told})
    return SearchAnswer({"sources": answers}, tuple(steps), failed=frozenset(failed))


def only_new(workbench: Workbench, asked: list[Asked]) -> list[Asked]:
    """Return what each source found that the task did not have yet, the closest first.
    When the work was recognized, that is all there is to tell."""
    if any(one.recognized for one in asked):
        return [one.only(one.same) for one in asked if one.recognized]
    known = _known(workbench)
    chosen = []
    for one in asked:
        new = [
            number
            for number, result in enumerate(one.results)
            if _identity(one.source, result) not in known
        ]
        # Those without a picture to compare come last, as the source has them.
        new.sort(key=lambda n: -one.close[n].closeness if n in one.close else 1.0)
        if new or one.error is not None:
            chosen.append(one.only(new[:MOST_NEW]))
    return chosen


def without_known(workbench: Workbench, asked: list[Asked]) -> list[Asked]:
    """Return what each source found, as it has it, without what the task has already.
    A recognized work stays, because the task may not know yet that it is the same."""
    known = _known(workbench)
    return [
        one.only(
            [
                number
                for number, result in enumerate(one.results)
                if number in one.same or _identity(one.source, result) not in known
            ]
        )
        for one in asked
    ]


def _known(workbench: Workbench) -> set[tuple[object, ...]]:
    """Return which results the task has, whatever found them."""
    results = map(workbench.library.recent.get, workbench.references)
    return {_identity(one.source, one.result) for one in results if one is not None}


def _identity(source: Source, result: SourceResult) -> tuple[object, ...]:
    return source.id, result.link, result.title, result.artist, result.year
