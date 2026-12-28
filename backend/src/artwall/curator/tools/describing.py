"""The tool that finds a text to describe a result by: what Wikipedia tells about it, or
else its own description.

Neither can hold a task up: a work with a match only goes without a description.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import RunContext

from artwall.core.codes import told
from artwall.curator.situations import Situation
from artwall.curator.steps import TOO_SLOW, Step, article_not_read, why_of
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.details import with_details_if_quick
from artwall.curator.tools.references import Reference, result_in_task
from artwall.curator.tools.searching import result_for_model
from artwall.curator.workbench import Workbench
from artwall.lookup.client import SourceClient
from artwall.lookup.exceptions import SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.recent_results import FoundResult
from artwall.lookup.search import SourceResult
from artwall.lookup.source import Source
from artwall.lookup.wikipedia.article import article_about, item_of

SECONDS_FOR_WIKIPEDIA = 60.0
"""How long Wikipedia may take to tell what it has about a result, at most."""


async def find_description(ctx: RunContext[Workbench], reference: Reference) -> Answer:
    """Find a text that describes a result, to write a description from.

    Each text has a reference of its own.
    """
    answer = await texts_about(ctx.deps, reference)
    if answer.steps:
        return answer
    found = result_in_task(ctx.deps, reference)
    return replace(answer, steps=(_read(found.result.title, found.source.name),))


async def texts_about(workbench: Workbench, reference: str) -> Answer:
    """Find the texts about a result, as the tool does. It takes no step when only the
    result itself can have one."""
    given = result_in_task(workbench, reference).reference
    # A text that was found before stands for its result.
    before = result_in_task(workbench, workbench.articles.get(given, given))
    in_use = await run_in_threadpool(workbench.in_use)
    # A result of WikiArt has its text, and the link to its page, only with its details.
    about = await with_details_if_quick(workbench, before)
    read = _Read()
    if in_use.wikipedia is not None:
        read = await _read_in_time(workbench, in_use.wikipedia, about)
    text = read.text
    if text is None and about.result.description:
        shown = result_for_model(about.reference, about.result)["description"]
        text = _text(about.reference, about.source, about.result, shown)
    value: dict[str, object] = {"texts": [text] if text else []}
    if read.failed:
        value["problems"] = [step.text for step in read.steps]
    if about.result != before.result:
        value["result"] = result_for_model(about.reference, about.result)
    situation: Situation = (
        "not described yet" if read.can_ask_again else "not described"
    )
    return Answer(
        value,
        read.steps,
        situations=("described" if text else situation,),
    )


def _read(title: str | None, source: str) -> Step:
    """Tell that the task read about a result in a source."""
    return Step(
        told("read-about", title=title or "", source=source),
        f"Read about “{title or 'a result'}” in {source}",
    )


@dataclass(frozen=True)
class _Read:
    """What came of reading about a result in Wikipedia, which can be off."""

    steps: tuple[Step, ...] = ()
    text: dict[str, object] | None = None
    """What the model gets of the article, if there is one."""
    failed: bool = False
    can_ask_again: bool = False
    """Whether what went wrong can pass within the task."""


async def _read_in_time(
    workbench: Workbench, wikipedia: Source, about: FoundResult
) -> _Read:
    """Read the article about a result. What goes wrong is told, and never ends the
    task."""
    try:
        async with asyncio.timeout(workbench.seconds_for(SECONDS_FOR_WIKIPEDIA)):
            return await _read_article(workbench, wikipedia, about)
    except SourceError as error:
        why, can_ask_again = why_of(error), error.temporary
    except TimeoutError:
        why, can_ask_again = TOO_SLOW, True
    return _Read((article_not_read(why),), failed=True, can_ask_again=can_ask_again)


async def _read_article(
    workbench: Workbench, wikipedia: Source, about: FoundResult
) -> _Read:
    """Read the article about a result. Raises SourceError."""
    result = about.result
    workbench.doing(told("reading-about", title=result.title or ""))
    courtesy = workbench.library.courtesy
    async with SourceClient(wikipedia, courtesy, priority=Priority.CURATOR) as client:
        item = await item_of(client.fetch, courtesy.wikidata, result)
        article = item and await article_about(client.fetch, courtesy.wikidata, item)
    if not article:
        nothing = Step(
            told("nothing-more-about", title=result.title or ""),
            f"Found nothing more about “{result.title or 'a result'}” in Wikipedia",
        )
        return _Read((nothing,))
    read = replace(result, description=article.text, link=article.link, details_id=None)
    [reference] = workbench.library.recent.remember(wikipedia, [read])
    workbench.references.add(reference)
    workbench.articles[reference] = about.reference
    text = _text(reference, wikipedia, replace(read, title=article.title), article.text)
    return _Read(
        (_read(result.title, wikipedia.name),),
        {**text, "language": article.language},
    )


def _text(
    reference: str, source: Source, result: SourceResult, text: object
) -> dict[str, object]:
    """Return a text as the model gets it."""
    text_of = {
        "reference": reference,
        "source": source.name,
        "title": result.title,
        "year": result.year,
        "text": text,
    }
    return {name: value for name, value in text_of.items() if value}
