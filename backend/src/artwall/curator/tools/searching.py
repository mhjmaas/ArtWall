"""Searching the sources that are on, for the tools that search, and what a model gets
of a result."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi.concurrency import run_in_threadpool

from artwall.curator.exceptions import ToolProblemError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import Users, compared_results, how_close
from artwall.curator.workbench import Workbench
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


async def switched_on(workbench: Workbench) -> SwitchedOn:
    """Return the sources that are on, with WikiArt and Wikipedia by themselves."""
    sources = {
        source.id: source
        for source in await run_in_threadpool(workbench.library.sources.list)
        if source.enabled
    }
    wikiart = sources.pop(WIKIART_ID, None)
    wikipedia = sources.pop(WIKIPEDIA_ID, None)
    return SwitchedOn(list(sources.values()), wikiart, wikipedia)


async def searched(
    workbench: Workbench,
    sources: list[Source],
    words: str,
    users: Users | None = None,
) -> SearchAnswer:
    """Search the sources one after the other, and compare what they find with the
    user's work, if given. One that fails tells why, except that an hour that is spent
    ends the search."""
    library = workbench.library
    answers: list[dict[str, object]] = []
    steps: list[str] = []
    failed: list[str] = []
    for source in sources:
        workbench.doing(f"Searching {source.name} for “{words}”")
        try:
            results = await search(
                source, words, library.courtesy, priority=Priority.CURATOR
            )
        except SourceSpentError:
            raise
        except SourceError as error:
            answers.append({"source": source.name, "problem": str(error)})
            failed.append(f"Could not search {source.name}: {error}")
            steps.append(failed[-1])
            continue
        references = library.recent.remember(source, results)
        workbench.references.update(references)
        told = list(map(result_for_model, references, results))
        steps.append(f"Searched {source.name} for “{words}”")
        if users is not None:
            close = await compared_results(workbench, source, results, users)
            for number, one in close.items():
                told[number] |= how_close(one)
            if any(one.same for one in close.values()):
                steps.append(f"Recognized the work in a picture from {source.name}")
        answers.append({"source": source.name, "results": told})
    return SearchAnswer({"sources": answers}, tuple(steps), failed=frozenset(failed))
