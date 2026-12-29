"""Which pages of matches lead to names in several languages, and to what."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import replace
from enum import IntEnum
from typing import NamedTuple
from urllib.parse import unquote

from artwall.catalog.translating.lacking import CanAsk
from artwall.lookup.sources.source import (
    RIJKSMUSEUM,
    RIJKSMUSEUM_ID,
    WIKIDATA,
    WIKIDATA_ID,
    Source,
    WikidataSites,
)
from artwall.lookup.wikidata.numbers import number_at_museum

RIJKSMUSEUM_PAGES = "https://www.rijksmuseum.nl/en/collection/object/"


class Step(IntEnum):
    """What an order asks for, first what tells most works at once."""

    ITEMS = 0
    """The items in Wikidata that matches link to, also through Wikipedia."""
    NUMBERS = 1
    """Those of works of museums, each by the number that it has there."""
    RIJKSMUSEUM = 2
    """The works of the Rijksmuseum, which has titles in Dutch itself."""
    ARTISTS = 3
    """The artists of works without a match, by name. By then, the matches of other
    works have told of many of them."""


STEPS_OF = {
    WIKIDATA_ID: (Step.ITEMS, Step.NUMBERS, Step.ARTISTS),
    RIJKSMUSEUM_ID: (Step.RIJKSMUSEUM,),
}
"""Which source is asked in each step, by its ID."""
_SOURCES = (WIKIDATA, RIJKSMUSEUM)


def can_ask(sources: Collection[Source], sites: WikidataSites) -> CanAsk:
    """Return what can be asked now: only sources that are on."""
    on = {source.id for source in sources if source.enabled}
    # As GLOB patterns, which find the works quickly. What a page is exactly is read
    # from its address when it has its turn.
    patterns = (
        (f"{sites.wikidata}/wiki/Q[1-9]*", Step.ITEMS),
        (f"{sites.wikipedia.replace('{language}', '*')}/wiki/?*", Step.ITEMS),
        ("http*://www.artic.edu/artworks/[0-9]*", Step.NUMBERS),
        ("http*://www.metmuseum.org/art/collection/search/[0-9]*", Step.NUMBERS),
        ("http*://www.wikiart.org/??/?*/?*", Step.NUMBERS),
        (f"{RIJKSMUSEUM_PAGES}?*", Step.RIJKSMUSEUM),
    )
    steps = {step for one in on for step in STEPS_OF.get(one, ())}
    return CanAsk(
        tuple((pattern, int(step)) for pattern, step in patterns if step in steps),
        int(Step.ARTISTS) if Step.ARTISTS in steps else None,
    )


def could_ask(sites: WikidataSites) -> CanAsk:
    """Return what could be asked if every source were on."""
    return can_ask([replace(one, enabled=True) for one in _SOURCES], sites)


def item_in(link: str, sites: WikidataSites) -> str | None:
    """Return the item of Wikidata that a page is about by its address, or None."""
    page = re.fullmatch(rf"{re.escape(sites.wikidata)}/wiki/(Q[1-9]\d{{0,9}})", link)
    return page[1] if page else None


def step_of(link: str, sites: WikidataSites) -> Step | None:
    """Return the step in which the page of a match is asked for, or None when it leads
    to no names."""
    if item_in(link, sites) or article_in(link, sites):
        return Step.ITEMS
    if object_in(link):
        return Step.RIJKSMUSEUM
    return Step.NUMBERS if number_at_museum(link) else None


class LinkedArticle(NamedTuple):
    """An article of Wikipedia."""

    site: str
    """What Wikidata calls the Wikipedia that has it, such as enwiki."""
    title: str


def article_in(link: str, sites: WikidataSites) -> LinkedArticle | None:
    """Return the article that a page is, or None when it is none."""
    before, after = map(re.escape, sites.wikipedia.split("{language}"))
    # On a phone, the address of an article has an m in it.
    page = re.fullmatch(rf"{before}([a-z][a-z-]*)(?:\.m)?{after}/wiki/([^?#]+).*", link)
    if page is None or page[1] == "www":
        return None
    title = unquote(page[2]).replace("_", " ").strip()
    return LinkedArticle(f"{page[1].replace('-', '_')}wiki", title)


def object_in(link: str) -> str | None:
    """Return the number that a work has in the Rijksmuseum, such as SK-C-5, by its page
    there, or None."""
    page = re.fullmatch(
        rf"{re.escape(RIJKSMUSEUM_PAGES)}([^/?#]+?)(?:--[0-9a-f]+)?", unquote(link)
    )
    return page[1] if page else None
