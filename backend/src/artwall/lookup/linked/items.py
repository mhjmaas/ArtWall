"""Reading many items of Wikidata at once: the titles of works in every language, and
the names of their artists.

1. One request for each Wikipedia has the items of up to 50 articles.
2. One has the titles of up to 50 works, with the items of their artists.
3. One has the names of up to 50 artists. Each is kept by itself, because many works
   have the same artist.

numbers.py finds the items of works of museums, before the second.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from pydantic import TypeAdapter, ValidationError
from typing_extensions import TypedDict

from artwall.lookup.asking.client import SourceClient
from artwall.lookup.exceptions import SourceError
from artwall.lookup.linked.pages import LinkedArticle
from artwall.lookup.results.result import NamedArtist, SourceResult
from artwall.lookup.search import read_from_wikidata
from artwall.lookup.sources.source import Source, WikidataSites
from artwall.lookup.wikidata.asking import (
    answered,
    api_address,
    entities_of,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.items import (
    CREATOR,
    KIND,
    own_details,
    referred_ids,
)
from artwall.lookup.wikidata.names import ARTICLES, names_of
from artwall.lookup.wikidata.numbers import numbers_of
from artwall.lookup.wikidata.search import KINDS_OF_ART

AT_ONCE = 50
"""As many items as Wikidata answers for in one request."""


class Item(TypedDict):
    """What is kept of an item, with the items of its artists."""

    id: str
    title: str
    titles: dict[str, str]
    names: list[str]
    year: list[str]
    picture: list[str]
    link: str
    artists: list[str]
    is_work: bool
    """Whether it is a work of art, and not such as the artist, whose article can be
    what a match from the web links to."""
    numbers: list[str]
    """Those that it has at museums, each as "P4610=1"."""


_ITEMS = TypeAdapter(dict[str, Item])
_NAMES = TypeAdapter(dict[str, str])


async def items_of_articles(
    client: SourceClient, sites: WikidataSites, articles: Sequence[LinkedArticle]
) -> dict[LinkedArticle, str | None]:
    """Return the items of up to 50 articles of one Wikipedia, or None for one that is
    not there. Raises SourceError."""
    site = articles[0].site
    answer = await client.fetch(
        api_address(
            f"{sites.wikidata}/w/api.php",
            action="wbgetentities",
            sites=site,
            titles="|".join(article.title for article in articles),
            props="sitelinks",
            sitefilter=site,
        ),
        "articles",
        usable=answered,
    )
    entities = value_at(answer, "entities")
    if not isinstance(entities, dict):
        raise unexpected()
    by_title = {
        title: item
        for entity in entities.values()
        if isinstance(item := value_at(entity, "id"), str)
        and isinstance(title := value_at(entity, "sitelinks", site, "title"), str)
    }
    return {article: by_title.get(article.title) for article in articles}


def read_work(
    wikidata: Source, item: Item, artists: Mapping[str, Mapping[str, str]]
) -> SourceResult:
    """Return a work of art with what it is called, and its artists, as far as their
    names are known, by their items."""
    named = [
        NamedArtist(id=one, names=artists[one])
        for one in item["artists"]
        if one in artists
    ]
    shown = [next(iter(one["names"].values()), "") for one in named]
    return read_from_wikidata(
        wikidata, {**item, "artist": shown, "artists": named, "style": [], "tags": []}
    )


async def items_by_id(
    client: SourceClient, sites: WikidataSites, ids: Sequence[str]
) -> dict[str, Item]:
    """Return up to 50 items by their IDs, without those that are gone. Raises
    SourceError."""
    kept_as = f"{sites.wikidata}/#titles-of-items={'|'.join(ids)}"
    kept = await client.kept(kept_as, "json")
    if kept is not None:
        try:
            return _ITEMS.validate_json(kept)
        except ValidationError:
            pass  # Damaged, so it is asked again.
    try:
        entities = await entities_of(
            client.fetch,
            f"{sites.wikidata}/w/api.php",
            list(ids),
            "labels|claims",
            "details",
            articles=ARTICLES,
            keep=False,
        )
    except SourceError as error:
        if error.reason["code"] != "address-too-much" or len(ids) == 1:
            raise
        half = len(ids) // 2
        return {
            **await items_by_id(client, sites, ids[:half]),
            **await items_by_id(client, sites, ids[half:]),
        }
    items = {
        item: {
            **own_details(entity, sites),
            "artists": referred_ids(entity, CREATOR),
            "is_work": _is_a_work(entity),
            "numbers": numbers_of(entity),
        }
        for item, entity in _by_asked(entities).items()
        if "missing" not in entity
    }
    try:
        read = _ITEMS.validate_python(items)
    except ValidationError:
        raise unexpected() from None
    await client.keep(kept_as, "json", json.dumps(read).encode())
    return read


def _by_asked(entities: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the items by the IDs that they were asked by. One that became one with
    another since has the ID of that."""
    found = {item: one for item, one in entities.items() if isinstance(one, dict)}
    for one in tuple(found.values()):
        before = value_at(one, "redirects", "from")
        if isinstance(before, str):
            found.setdefault(before, one)
    return found


def _is_a_work(entity: dict[str, Any]) -> bool:
    """Tell whether an item is a work. A match can be of another kind of art than those
    that Artwall searches for, such as a sculpture."""
    is_art = not set(KINDS_OF_ART).isdisjoint(referred_ids(entity, KIND))
    return is_art or bool(referred_ids(entity, CREATOR))


async def known_artists(
    client: SourceClient, sites: WikidataSites, items: Iterable[str]
) -> dict[str, dict[str, str]]:
    """Return the names of those of the artists who were asked for before."""
    found: dict[str, dict[str, str]] = {}
    for item in items:
        if (kept := await client.kept(_kept_name(sites, item), "json")) is not None:
            try:
                found[item] = _NAMES.validate_json(kept)
            except ValidationError:
                pass  # Damaged, so it is asked again.
    return found


async def artists_by_item(
    client: SourceClient, sites: WikidataSites, items: Sequence[str]
) -> dict[str, dict[str, str]]:
    """Return the names of up to 50 artists by language, by their items. Raises
    SourceError."""
    entities = await entities_of(
        client.fetch,
        f"{sites.wikidata}/w/api.php",
        list(items),
        "labels",
        "names",
        articles=ARTICLES,
        keep=False,
    )
    by_asked = _by_asked(entities)
    found = {item: names_of(by_asked.get(item)) for item in items}
    for item, names in found.items():
        kept_as = _kept_name(sites, item)
        await client.keep(kept_as, "json", json.dumps(names).encode())
    return found


def _kept_name(sites: WikidataSites, item: str) -> str:
    # Another Artwall can have more languages, and would find those of this one lacking.
    return f"{sites.wikidata}/#names-of={item}&in={ARTICLES}"
