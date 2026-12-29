"""Asking sources for the names of the works of one turn, and saving what they tell."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.lacking import ToAsk
from artwall.catalog.translating.queue import Translating
from artwall.catalog.translating.saving import FoundArtist
from artwall.catalog.translating.store import TranslationStore
from artwall.catalog.translating.turns import Turn
from artwall.core.busy_database import can_pass
from artwall.curator.translating.items import Told, names_of_turn
from artwall.curator.translating.settling import found_names
from artwall.lookup.asking.client import BeforeAsking, SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.exceptions import SourceError
from artwall.lookup.in_wikidata import artist_in_wikidata
from artwall.lookup.linked.items import AT_ONCE
from artwall.lookup.linked.pages import STEPS_OF, Step, can_ask, could_ask, step_of
from artwall.lookup.linked.rijksmuseum import work_on_page
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import Source
from artwall.lookup.sources.store import SourceStore, UnreadableSourcesError

logger = logging.getLogger(__name__)

_ONE_AT_A_TIME = (Step.RIJKSMUSEUM, Step.ARTISTS)
"""Where asking for several works is no request less, so that one without an answer says
nothing about the others."""


class ChangedMeanwhileError(Exception):
    """A work of the turn may not be asked for any more, such as one that a user marked
    as an AI image while the request waited."""


def ends_the_turn(error: Exception) -> bool:
    """Tell what says nothing about a work: that, and that the catalog cannot be used
    now. Another error of the network is no reason, although it is an OSError too."""
    is_of_catalog = isinstance(error, sqlite3.Error) and can_pass(error)
    return is_of_catalog or isinstance(error, ChangedMeanwhileError)


@dataclass
class Fetched:
    """What came of a turn."""

    changed: bool = False
    has_answer: bool = True
    """The source answered something."""
    unanswered: list[int] = field(default_factory=list)
    """The works for which it did not, by their numbers."""
    went_wrong: list[int] = field(default_factory=list)
    """Those with which something else went wrong, which the log tells."""
    told: Mapping[str, SourceResult] = field(default_factory=dict)
    """What is on the pages of matches, by their addresses."""

    def fail(self, works: Iterable[int], error: Exception) -> None:
        """Keep that something went wrong with some works."""
        if isinstance(error, SourceError):
            logger.warning("An order for translations got no answer: %s", error)
            self.unanswered += works
        else:
            logger.error("Fetching the names of a work failed", exc_info=error)
            self.went_wrong += works


@dataclass(frozen=True)
class OnceMore:
    """What came of asking about a work when the Curator is to translate it."""

    on_pages: Mapping[str, tuple[Source, SourceResult]] = field(default_factory=dict)
    """What is on the pages of its matches, by their addresses, with who was asked."""
    silent: str | None = None
    """The name of a source that did not answer now either."""
    has_saved: bool = False
    """Something that was told is saved."""


class Fetching:
    """Asks the sources that are on, at their pace and after whatever a user asks."""

    def __init__(
        self, store: TranslationStore, sources: SourceStore, courtesy: Courtesy
    ) -> None:
        self._store = store
        self._sources = sources
        self._courtesy = courtesy

    def next_turn(self) -> tuple[Turn, Source] | None:
        """Return what to ask next and which source, or None when nothing can be asked
        now. Raises UnreadableSourcesError."""
        sources = [source for source in self._sources.list() if source.enabled]
        sites = self._courtesy.wikidata
        turn = self._store.next_turn(can_ask(sources, sites), self.could_ask(), AT_ONCE)
        if turn is None:
            return None
        step = _step_of(turn)
        if step in _ONE_AT_A_TIME:
            turn = replace(turn, to_ask=turn.to_ask[:1])
        return turn, next(one for one in sources if step in STEPS_OF.get(one.id, ()))

    def can_ask(self) -> CanAsk:
        """Return what can be asked now. Raises UnreadableSourcesError."""
        return can_ask(self._sources.list(), self._courtesy.wikidata)

    def can_ask_or_unknown(self) -> CanAsk:
        """Return the same, also while nobody knows which sources are on."""
        try:
            return self.can_ask()
        except UnreadableSourcesError:
            return CanAsk(is_known=False)  # Settings tells what is wrong.

    def could_ask(self) -> CanAsk:
        """Return what could be asked with every source on."""
        return could_ask(self._courtesy.wikidata)

    def names_of(self, steps: Iterable[int]) -> list[str]:
        """Return the names of the sources that are asked in some steps."""
        asked = set(steps)
        return [
            source.name
            for source in self._sources.list()
            if asked.intersection(STEPS_OF.get(source.id, ()))
        ]

    async def fetch(self, turn: Turn, source: Source) -> Fetched:
        """Ask for the works of a turn, and save what is told. What goes wrong with some
        costs the others nothing. Raises what ends the turn when nothing may be
        asked, or the catalog is busy."""

        async def before_asking() -> None:
            if not await run_in_threadpool(self._store.may_ask, turn):
                raise ChangedMeanwhileError

        step = _step_of(turn)
        if step is Step.ARTISTS:
            return await self._alone(
                turn, lambda: self._artist(turn, source, before_asking)
            )
        async with SourceClient(
            source,
            self._courtesy,
            priority=Priority.CURATOR,
            before_asking=before_asking,
        ) as client:
            if step is Step.RIJKSMUSEUM:
                return await self._alone(turn, lambda: self._page(turn, client, source))
            told = await names_of_turn(
                client, source, self._courtesy.wikidata, turn, ends_the_turn
            )
            return await self._keep(turn, source, told)

    async def once_more(self, one: Translating, links: Sequence[str]) -> OnceMore:
        """Ask for a work what no source answered yet, and what is on the pages of its
        matches, because those have titles in more languages than a work keeps. Raises
        what ends the turn, and UnreadableSourcesError."""

        def to_ask() -> tuple[list[ToAsk], list[Source]]:
            sites, sources = self._courtesy.wikidata, self._sources.list()
            left = self._store.by_curator.still_to_ask(one, self.can_ask())
            asked = {ask.link for ask in left}
            steps = {link: step_of(link, sites) for link in links if link not in asked}
            pages = [
                ToAsk(one.work, step, link)
                for link, step in steps.items()
                if step is not None
            ]
            return [*left, *pages], [source for source in sources if source.enabled]

        asks, sources = await run_in_threadpool(to_ask)
        on_pages: dict[str, tuple[Source, SourceResult]] = {}
        silent = None
        has_saved = False
        for ask in asks:
            source = next(
                (it for it in sources if ask.step in STEPS_OF.get(it.id, ())), None
            )
            if source is None:
                continue
            fetched = await self.fetch(Turn(one.language, (ask,)), source)
            has_saved |= fetched.changed
            if fetched.unanswered:
                silent = source.name
            for link, result in fetched.told.items():
                on_pages[link] = (source, result)
        await run_in_threadpool(self._store.by_curator.note_silent, one, silent)
        return OnceMore(on_pages, silent, has_saved)

    async def _alone(
        self, turn: Turn, ask: Callable[[], Awaitable[Fetched]]
    ) -> Fetched:
        """Ask for the one work of a turn."""
        try:
            return await ask()
        # Sources and reading them fail in many ways, which fail() logs.
        except Exception as error:
            if ends_the_turn(error):
                raise
            fetched = Fetched(has_answer=not isinstance(error, SourceError))
            fetched.fail([turn.to_ask[0].work], error)
            return fetched

    async def _page(self, turn: Turn, client: SourceClient, source: Source) -> Fetched:
        [asked] = turn.to_ask
        link = asked.link or ""
        site = self._courtesy.rijksmuseum
        result = await work_on_page(client, source, site, link)
        return await self._keep(turn, source, Told({link: result} if result else {}))

    async def _keep(self, turn: Turn, source: Source, told: Told) -> Fetched:
        """Save what was told, and keep what went wrong."""
        fetched = Fetched(has_answer=told.has_answer, told=told.works)
        found = [
            replace(
                found_names(
                    one.work, one.link, source, told.works.get(one.link), turn.language
                ),
                is_all=one.link not in told.failed,
            )
            for one in turn.to_ask
            if one.link is not None
            and (one.link in told.works or one.link not in told.failed)
        ]
        saved = await run_in_threadpool(self._store.keep_names, found)
        fetched.changed = saved.changed
        for work, error in saved.failed.items():
            fetched.fail([work], error)
        by_error: dict[int, tuple[Exception, list[int]]] = {}
        for one in turn.to_ask:
            error = told.failed.get(one.link or "")
            if error is not None and one.work not in saved.failed:
                by_error.setdefault(id(error), (error, []))[1].append(one.work)
        for error, works in by_error.values():
            fetched.fail(works, error)
        return fetched

    async def _artist(
        self, turn: Turn, wikidata: Source, check: BeforeAsking
    ) -> Fetched:
        name = await run_in_threadpool(self._store.artist_of, turn)
        if name is None:
            return Fetched()
        told = await artist_in_wikidata(
            wikidata, name, turn.language, self._courtesy, Priority.CURATOR, check
        )
        [asked] = turn.to_ask
        found = FoundArtist(asked.work, name, turn.language, told)
        return Fetched(await run_in_threadpool(self._store.keep_artist, found))


def _step_of(turn: Turn) -> Step:
    return Step(turn.to_ask[0].step)
