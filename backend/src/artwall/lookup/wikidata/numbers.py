"""The numbers that works in Wikidata have at other sources."""

from __future__ import annotations

import re
from typing import Any, NamedTuple
from urllib.parse import unquote

from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    Fetch,
    answered,
    api_address,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.items import texts_in

# The page of a work at a source, and the property of Wikidata with its ID there.
_PAGES = (
    (re.compile(r"https?://www\.artic\.edu/artworks/(\d+)(?:[/?#].*)?"), "P4610"),
    (
        re.compile(
            r"https?://www\.metmuseum\.org/art/collection/search/(\d+)(?:[/?#].*)?"
        ),
        "P3634",
    ),
    (
        re.compile(r"https?://www\.wikiart\.org/[a-z]{2}/([\w.()'-]+/[\w.()'-]+)"),
        "P6002",
    ),
)


PROPS = tuple(prop for _, prop in _PAGES)


class NumberThere(NamedTuple):
    """What tells a work apart at a source."""

    prop: str
    """The property of Wikidata with it."""
    number: str
    """Of WikiArt, this is the last part of the address."""


def number_at_museum(link: str) -> NumberThere | None:
    """Return the number of a work by the page about it, or None for a page of which
    Wikidata keeps none."""
    link = unquote(link)
    for page, prop in _PAGES:
        if match := page.fullmatch(link):
            return NumberThere(prop, match[1])
    return None


def numbers_of(item: dict[str, Any]) -> list[str]:
    """Return the numbers that an item has at those sources, each as "P4610=1"."""
    return [f"{prop}={number}" for prop in PROPS for number in texts_in(item, prop)]


async def item_with(
    fetch: Fetch, sites: WikidataSites, there: NumberThere
) -> str | None:
    """Return the one item with a number, or None when there is none, or when two leave
    open which of them it is."""
    found = await fetch(
        api_address(
            f"{sites.wikidata}/w/api.php",
            action="query",
            list="search",
            srsearch=f"haswbstatement:{there.prop}={there.number}",
            srnamespace=0,
            srlimit=2,
            srprop="",
        ),
        "search",
        usable=answered,
    )
    hits = value_at(found, "query", "search")
    if not isinstance(hits, list):
        raise unexpected()
    title = value_at(hits[0], "title") if len(hits) == 1 else None
    return title if isinstance(title, str) else None
