"""What Wikidata calls the works of a turn, whose matches lead to its items."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from typing import TypeVar

from artwall.catalog.translating.orders import Turn
from artwall.lookup.asking.client import SourceClient
from artwall.lookup.linked.items import (
    AT_ONCE,
    Item,
    artists_by_item,
    items_by_id,
    items_of_articles,
    known_artists,
    read_work,
)
from artwall.lookup.linked.numbers import bundles_of, items_with_numbers
from artwall.lookup.linked.pages import LinkedArticle, Step, article_in, item_in
from artwall.lookup.linked.parts import Asked, ask_in_parts
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import Source, WikidataSites
from artwall.lookup.wikidata.items import unique
from artwall.lookup.wikidata.numbers import number_at_museum

K = TypeVar("K")
V = TypeVar("V")


@dataclass
class Told:
    """What a source told about works, by the pages of their matches."""

    works: dict[str, SourceResult] = field(default_factory=dict)
    failed: dict[str, Exception] = field(default_factory=dict)
    """What went wrong with some. A work can be among both, when only the names of its
    artist did not come."""
    has_answer: bool = True
    """The source answered something, or nothing had to be asked."""


async def names_of_turn(
    client: SourceClient,
    wikidata: Source,
    sites: WikidataSites,
    turn: Turn,
    lets_through: tuple[type[Exception], ...],
) -> Told:
    """Return what the works of a turn and their artists are called.

    Works that are asked for together share a request. When that fails for the second
    time, it is asked for in halves, so that one work costs no other its names."""
    asking = _Asking(client, wikidata, sites, turn.tries > 0, lets_through)
    links = unique(one.link for one in turn.to_ask if one.link is not None)
    if turn.to_ask[0].step == Step.ITEMS:
        items = await asking.items_on_pages(links)
    else:
        items = await asking.items_of_museums(links)
    works = {link: item for link, item in items.items() if item and item["is_work"]}
    artists, silent = await asking.artists_of(works.values())
    for link, item in works.items():
        try:
            read = read_work(wikidata, item, artists)
        # Nobody knows yet what an item can have. Whoever asks logs it.
        except Exception as error:  # noqa: BLE001
            asking.told.failed[link] = error
            continue
        # The match itself, also when that is an article about the item.
        is_match = turn.to_ask[0].step == Step.ITEMS
        asking.told.works[link] = replace(read, link=link) if is_match else read
        for artist in item["artists"]:
            if artist in silent:
                asking.told.failed[link] = silent[artist]
    asking.told.has_answer = asking.has_answer or not asking.told.failed
    return asking.told


@dataclass
class _Asking:
    """The requests of one turn."""

    client: SourceClient
    wikidata: Source
    sites: WikidataSites
    splits: bool
    lets_through: tuple[type[Exception], ...]
    told: Told = field(default_factory=Told)
    has_answer: bool = False

    async def items_on_pages(self, links: Sequence[str]) -> dict[str, Item | None]:
        """Return the items that pages of Wikidata and Wikipedia are about."""
        ids: dict[str, str | None] = {link: item_in(link, self.sites) for link in links}
        articles = {
            link: article
            for link in links
            if (article := article_in(link, self.sites)) is not None
        }
        by_site: dict[str, list[LinkedArticle]] = {}
        for article in dict.fromkeys(articles.values()):
            by_site.setdefault(article.site, []).append(article)
        asked = await self._ask(list(by_site.values()), items_of_articles)
        for link, article in articles.items():
            ids[link] = asked.told.get(article)
            if article in asked.failed:
                self.told.failed[link] = asked.failed[article]
        items = await self._ask(
            _in_parts(unique(one for one in ids.values() if one)), items_by_id
        )
        for link, item in ids.items():
            if item in items.failed:
                self.told.failed[link] = items.failed[item]
        return {link: items.told.get(item or "") for link, item in ids.items()}

    async def items_of_museums(self, links: Sequence[str]) -> dict[str, Item | None]:
        """Return the items of works by the numbers that they have at museums."""
        numbers = {
            link: number
            for link in links
            if (number := number_at_museum(link)) is not None
        }
        asked = await self._ask(bundles_of(numbers.values()), items_with_numbers)
        for link, number in numbers.items():
            if number in asked.failed:
                self.told.failed[link] = asked.failed[number]
        return {link: asked.told.get(number) for link, number in numbers.items()}

    async def artists_of(
        self, works: Iterable[Item]
    ) -> tuple[dict[str, dict[str, str]], dict[str, Exception]]:
        """Return the names of the artists of some works, by their items, and what went
        wrong with others."""
        items = unique(artist for work in works for artist in work["artists"])
        known = await known_artists(self.client, self.sites, items)
        left = [item for item in items if item not in known]
        asked = await self._ask(_in_parts(left), artists_by_item)
        return {**known, **asked.told}, asked.failed

    async def _ask(
        self,
        parts: Sequence[Sequence[K]],
        ask: Callable[
            [SourceClient, WikidataSites, Sequence[K]], Awaitable[Mapping[K, V]]
        ],
    ) -> Asked[K, V]:
        asked = await ask_in_parts(
            parts,
            partial(ask, self.client, self.sites),
            splits=self.splits,
            lets_through=self.lets_through,
        )
        self.has_answer |= bool(asked.told)
        return asked


def _in_parts(items: Sequence[str]) -> list[Sequence[str]]:
    return [items[start : start + AT_ONCE] for start in range(0, len(items), AT_ONCE)]
