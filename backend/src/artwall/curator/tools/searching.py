"""Searching the sources that are on, for the tools that search, and what a model gets
of a result."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from artwall.core.codes import told
from artwall.curator.steps import Step, source_not_searched, why_of
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import (
    ComparedResult,
    Users,
    compared_results,
    how_close,
)
from artwall.curator.unanswered import Request, no_time_for
from artwall.curator.workbench import Workbench
from artwall.lookup.asking.pace import Priority
from artwall.lookup.by_artist.comparing import Close
from artwall.lookup.exceptions import SourceError, SourceSpentError
from artwall.lookup.results.found_text import shortened
from artwall.lookup.results.result import SourceResult
from artwall.lookup.search import search
from artwall.lookup.sources.source import Source

MAX_DESCRIPTION = 1_500
"""How much of the description of a result a model gets. Some museums tell pages."""
ENOUGH_TO_JUDGE = 300
"""How much of it a model gets of one that may be another work. A search finds dozens,
which stay in the conversation, and find_description tells the rest."""


def result_for_model(
    reference: str, result: SourceResult, most: int = MAX_DESCRIPTION
) -> dict[str, object]:
    """Return what a model gets of a result, with the most characters of its
    description, and without what the source does not tell. A model needs no link."""
    description = result.description or ""
    known = {
        "reference": reference,
        "title": result.title,
        "artist": result.artist,
        "year": result.year,
        "style": result.style,
        "description": shortened(description, most),
        "description_is_shortened": len(description) > most,
        "tags": list(result.tags),
        "has_picture": result.picture is not None,
    }
    return {name: value for name, value in known.items() if value}


@dataclass(frozen=True)
class Told:
    """A result that the model can name by its reference."""

    source: Source
    reference: str
    result: SourceResult
    close: Close | None = None
    """How close its picture is to the user's, if they were compared."""

    @property
    def same(self) -> bool:
        """Whether Artwall recognized the user's work in its picture."""
        return self.close is not None and self.close.same

    @property
    def value(self) -> dict[str, object]:
        """What the model gets of it: all, when it shows the user's work."""
        most = MAX_DESCRIPTION if self.same else ENOUGH_TO_JUDGE
        close = how_close(self.close) if self.close else {}
        return {**result_for_model(self.reference, self.result, most), **close}

    @property
    def with_source(self) -> dict[str, object]:
        """That with the source, for a list of results of several sources."""
        return {"source": self.source.name, **self.value}

    @property
    def identity(self) -> tuple[object, ...]:
        """What it has in common with the same result of another search."""
        return identity_of(self.source, self.result)


@dataclass(frozen=True)
class FoundAnswer(Answer):
    """What the sources have, with the results that the model gets of it. A page of a
    list has none here, because those were compared with nothing."""

    value: dict[str, object]
    results: tuple[Told, ...] = ()

    @property
    def recognized(self) -> bool:
        """Whether Artwall recognized the user's work in one of them."""
        return any(one.same for one in self.results)


@dataclass(frozen=True)
class Asked:
    """What came of searching one source."""

    source: Source
    results: Sequence[ComparedResult] = ()
    error: SourceError | None = None
    """Why it could not be searched."""


async def ask_each(
    workbench: Workbench,
    sources: list[Source],
    words: str,
    users: Users | None = None,
    most_seconds: float | None = None,
) -> list[Asked]:
    """Search the sources one after the other, and compare what they find with the
    user's work, if given. One that fails tells why, except that an hour that is spent
    ends the search. With the most seconds that one may take, each has to answer within
    those, and within its share of the time that is left."""
    asked = []
    for number, source in enumerate(sources):
        most = (
            None
            if most_seconds is None
            else workbench.seconds_for(most_seconds, len(sources) - number)
        )
        try:
            found = Asked(source, await _ask(workbench, source, words, users, most))
        except SourceSpentError:
            raise
        except SourceError as error:
            found = Asked(source, error=error)
        workbench.order.note_searched(source, words)
        asked.append(found)
    return asked


async def _ask(
    workbench: Workbench,
    source: Source,
    words: str,
    users: Users | None,
    most_seconds: float | None,
) -> Sequence[ComparedResult]:
    """Search one source, and compare what it finds. Raises SourceError."""
    request = Request(source.id, "search", words)
    artwork_id = users[0].id if users else None
    if most_seconds is not None and most_seconds <= 0:
        workbench.unanswered.add(source, request, artwork_id)
        raise no_time_for(source.name)
    workbench.doing(told("searching-source", source=source.name, words=words))
    results = await workbench.unanswered.answer(
        source,
        request,
        artwork_id,
        search(
            source,
            words,
            workbench.library.courtesy,
            priority=Priority.CURATOR,
            language=workbench.language,
        ),
        most_seconds,
    )
    if users is None:
        return [(result, None) for result in results]
    return await compared_results(workbench, source, results, users)


def answer_of(workbench: Workbench, asked: list[Asked], words: str) -> FoundAnswer:
    """Return what the model gets of a search. It can name each result from now on."""
    answers: list[dict[str, object]] = []
    results: list[Told] = []
    steps: list[Step] = []
    for one in asked:
        name = one.source.name
        if one.error is not None:
            answers.append({"source": name, "problem": str(one.error)})
            steps.append(source_not_searched(name, why_of(one.error)))
            continue
        references = workbench.library.recent.remember(
            one.source, [result for result, _ in one.results]
        )
        workbench.references.update(references)
        given = [
            Told(one.source, reference, result, close)
            for reference, (result, close) in zip(references, one.results, strict=True)
        ]
        results += given
        steps.append(
            Step(
                told("source-searched", source=name, words=words),
                f"Searched {name} for “{words}”",
            )
        )
        if any(found.same for found in given):
            steps.append(
                Step(
                    told("work-recognized", source=name),
                    f"Recognized the work in a picture from {name}",
                )
            )
        answers.append({"source": name, "results": [found.value for found in given]})
    return FoundAnswer(
        {"sources": answers},
        tuple(steps),
        results=tuple(results),
    )


def identity_of(source: Source, result: SourceResult) -> tuple[object, ...]:
    """Return what a result has in common with the same one of another search."""
    return source.id, result.link, result.title, result.artist, result.year


def closest_first(results: list[Told]) -> list[Told]:
    """Return each result once, those that show the work first, and then those with the
    closest pictures."""

    def distance(one: Told) -> tuple[bool, float]:
        if one.close is None:
            return True, 1.0
        return not one.close.same, -one.close.closeness

    once: dict[tuple[object, ...], Told] = {}
    for one in sorted(results, key=distance):
        once.setdefault(one.identity, one)
    return list(once.values())
