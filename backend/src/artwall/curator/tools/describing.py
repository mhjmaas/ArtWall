"""The tool that finds a text to describe a result by: what Wikipedia tells about it,
its own description, or else that of WikiArt, which answers only so often in an hour.

None of these can hold a task up: a work with a match only goes without a description.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import RunContext

from artwall.artworks.search_text import searchable
from artwall.curator.situations import Situation
from artwall.curator.tools.answers import SPENT, Answer
from artwall.curator.tools.details import with_details_if_quick
from artwall.curator.tools.references import Reference, result_in_task
from artwall.curator.tools.searching import result_for_model
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.listed import artist_key
from artwall.lookup.client import SourceClient, SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.recent_results import FoundResult
from artwall.lookup.search import SourceResult, search
from artwall.lookup.source import WIKIART_ID, Source
from artwall.lookup.spent import SourceSpentError
from artwall.lookup.wikipedia.article import ENOUGH, article_about, item_of

SECONDS_FOR_TEXTS = 60.0
"""How long each place may take to tell what it has about a result, at most."""
TOO_SLOW = "It took too long."
IN_WIKIPEDIA = "read about this work in Wikipedia"
IN_WIKIART = "look for a description in WikiArt"


async def find_description(ctx: RunContext[Workbench], reference: Reference) -> Answer:
    """Find a text that describes a result, to write a description from.

    Each text has a reference of its own. One with may_be_another_work was only found by
    its artist, and can be about another work.
    """
    answer = await texts_about(ctx.deps, reference)
    if answer.steps:
        return answer
    found = result_in_task(ctx.deps, reference)
    step = f"Read about “{found.result.title or 'a result'}” in {found.source.name}"
    return replace(answer, steps=(step,))


async def texts_about(workbench: Workbench, reference: str) -> Answer:
    """Find the texts about a result, as the tool does. It takes no step when only the
    result itself can have one."""
    given = result_in_task(workbench, reference).reference
    # A text that was found before stands for its result.
    before = result_in_task(workbench, workbench.articles.get(given, given))
    in_use = await run_in_threadpool(workbench.library.in_use)
    # A result of WikiArt has its text, and the link to its page, only with its details.
    about = await with_details_if_quick(workbench, before)
    texts = _Texts(workbench, about)
    if in_use.wikipedia is not None:
        await texts.ask(IN_WIKIPEDIA, texts.read_article(in_use.wikipedia))
    own = about.result.description or ""
    says_little = len(own) < ENOUGH and about.source.id != WIKIART_ID
    if in_use.wikiart is not None and says_little and not texts.found:
        await texts.ask(IN_WIKIART, texts.search_wikiart(in_use.wikiart))
    if own and (not texts.found or texts.uncertain):
        texts.add_own()
    more: dict[str, object] = {}
    if about.result != before.result:
        more = {"result": result_for_model(about.reference, about.result)}
    return texts.answer(more)


@dataclass
class _Texts:
    """The texts that were found about a result so far."""

    workbench: Workbench
    about: FoundResult
    found: list[dict[str, object]] = field(default_factory=list)
    """What the model gets of each."""
    uncertain: bool = False
    """Whether one of them may be about another work."""
    problems: list[str] = field(default_factory=list)
    """The steps that did not work."""
    steps: list[str] = field(default_factory=list)
    can_ask_again: bool = False
    """Whether one of the problems can pass within the task."""

    def answer(self, more: dict[str, object]) -> Answer:
        """Return it all as the tool answers it."""
        problems = {"problems": self.problems} if self.problems else {}
        return Answer(
            {"texts": self.found, **problems, **more},
            tuple(self.steps),
            failed=frozenset(self.problems),
            situations=(self._situation(),),
        )

    def _situation(self) -> Situation:
        if self.uncertain:
            return "perhaps described"
        if self.found:
            return "described"
        return "not described yet" if self.can_ask_again else "not described"

    async def ask(self, doing: str, asking: Awaitable[None]) -> None:
        """Wait for a place to tell what it has. What goes wrong is told, and never ends
        the task."""
        try:
            async with asyncio.timeout(self.workbench.seconds_for(SECONDS_FOR_TEXTS)):
                await asking
            return
        except SourceSpentError:
            why = SPENT
        except SourceError as error:
            why = str(error)
            self.can_ask_again |= error.temporary
        except TimeoutError:
            why = TOO_SLOW
            self.can_ask_again = True
        self.problems.append(f"Could not {doing}: {why}")
        self.steps.append(self.problems[-1])

    async def read_article(self, wikipedia: Source) -> None:
        """Read the article about the result."""
        result = self.about.result
        name = result.title or "a result"
        self.workbench.doing(f"Reading about “{name}” in Wikipedia")
        courtesy = self.workbench.library.courtesy
        async with SourceClient(
            wikipedia, courtesy, priority=Priority.CURATOR
        ) as client:
            item = await item_of(client.fetch, courtesy.wikidata, result)
            article = item and await article_about(
                client.fetch, courtesy.wikidata, item
            )
        if not article:
            self.steps.append(f"Found nothing more about “{name}” in Wikipedia")
            return
        told = replace(
            result, description=article.text, link=article.link, details_id=None
        )
        text = _told(
            self._remember(wikipedia, told),
            wikipedia,
            replace(told, title=article.title),
            article.text,
        )
        self.found.append({**text, "language": article.language})
        self.steps.append(f"Read about “{name}” in Wikipedia")

    async def search_wikiart(self, wikiart: Source) -> None:
        """Find the works with a description by the artist of the result, by its title.
        Only pictures tell which it is when the title or year differs, or when several
        have the title, so a model that sees none gets only one that is certain."""
        result = self.about.result
        title, artist = result.title, result.artist
        if not title or not artist:
            return
        self.workbench.doing(f"Looking for a description of “{title}” in WikiArt")
        results = await search(
            wikiart,
            f"{title} {artist}",
            self.workbench.library.courtesy,
            priority=Priority.CURATOR,
        )
        by_artist = [
            one for one in results if artist_key(one.artist or "") == artist_key(artist)
        ]
        alone = sum(_has_title(result, one) for one in by_artist) == 1
        for one in by_artist:
            is_sure = alone and _has_title(result, one) and _fits_year(result, one)
            if one.description and (is_sure or self.workbench.sees_pictures):
                self._add_from_wikiart(wikiart, one, is_sure=is_sure)
        looked = "Looked for a" if self.found else "Found no"
        self.steps.append(f"{looked} description of “{title}” in WikiArt")

    def _add_from_wikiart(
        self, wikiart: Source, work: SourceResult, *, is_sure: bool
    ) -> None:
        reference = self._remember(wikiart, work)
        text = _told(reference, wikiart, work, _shown(reference, work))
        if not is_sure:
            self.workbench.to_compare.add(reference)
            self.uncertain = True
            text["may_be_another_work"] = True
        self.found.append(text)

    def add_own(self) -> None:
        """Add the description of the result itself."""
        about = self.about
        text = _shown(about.reference, about.result)
        self.found.append(_told(about.reference, about.source, about.result, text))

    def _remember(self, source: Source, text: SourceResult) -> str:
        """Give a text a reference, which stands for the result that it is about."""
        [reference] = self.workbench.library.recent.remember(source, [text])
        self.workbench.references.add(reference)
        self.workbench.articles[reference] = self.about.reference
        return reference


def _shown(reference: str, result: SourceResult) -> object:
    """Return as much of a description as a model gets."""
    return result_for_model(reference, result)["description"]


def _told(
    reference: str, source: Source, result: SourceResult, text: object
) -> dict[str, object]:
    """Return a text as the model gets it."""
    told = {
        "reference": reference,
        "source": source.name,
        "title": result.title,
        "year": result.year,
        "text": text,
    }
    return {name: value for name, value in told.items() if value}


def _has_title(result: SourceResult, other: SourceResult) -> bool:
    """Tell whether another result has the title of this one, in some language."""
    titles = {searchable(one) for one in (result.title, *result.names) if one}
    return searchable(other.title or "") in titles


def _fits_year(result: SourceResult, other: SourceResult) -> bool:
    """Tell whether the years are the same, or one of them is not known."""
    return not result.year or not other.year or result.year == other.year
