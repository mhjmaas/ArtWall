"""Searching Wikidata, which Artwall knows how to read: three requests at most.

1. The full-text search finds items whose labels, in any language, or descriptions
   have the words, limited to kinds of art.
2. One request has the details of all of them.
3. One more has the names of what the details refer to: artists, movements, genres,
   and what a work depicts.

What is found becomes a record with the fields of the built-in source's mapping, so
that it is read and cleaned like the answer of any other source.
"""

from __future__ import annotations

from typing import Any

from artwall.lookup.results.result import NamedArtist
from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    Fetch,
    answered,
    api_address,
    entities_of,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.items import (
    CREATOR,
    DEPICTS,
    GENRE,
    KIND,
    MOVEMENT,
    own_details,
    referred_ids,
    unique,
)
from artwall.lookup.wikidata.names import ARTICLES, label_of, names_of

MAX_WORKS = 5
MAX_NAMES = 50
"""As many items as Wikidata answers for in one request."""
KINDS_OF_ART = (
    "Q3305213",  # painting
    "Q11060274",  # print
    "Q18761202",  # woodblock print
    "Q93184",  # drawing
    "Q838948",  # work of art
    "Q15727816",  # painting series
)
"""What a result is an instance of. Add a kind here to find it too."""

ONLY_ART = "haswbstatement:" + "|".join(f"P31={kind}" for kind in KINDS_OF_ART)


async def search_wikidata(
    fetch: Fetch, sites: WikidataSites, words: str
) -> list[dict[str, Any]]:
    """Return up to five works of art that have the words, in Wikidata's order.

    The requests hold the words and nothing else about the artwork.
    """
    api = f"{sites.wikidata}/w/api.php"
    # A quote would make the kinds of art part of a phrase.
    unquoted = words.replace('"', " ")
    query = f"{unquoted} {ONLY_ART}"
    found = await fetch(
        api_address(
            api,
            action="query",
            list="search",
            srsearch=query,
            srnamespace=0,
            srlimit=MAX_WORKS,
            srprop="",
        ),
        "search",
        usable=answered,
    )
    hits = value_at(found, "query", "search")
    if not isinstance(hits, list):
        raise unexpected()
    ids = [
        title
        for hit in hits
        if isinstance(title := value_at(hit, "title"), str) and title.startswith("Q")
    ][:MAX_WORKS]
    return await works_of(fetch, sites, ids)


async def works_of(
    fetch: Fetch, sites: WikidataSites, ids: list[str]
) -> list[dict[str, Any]]:
    """Return the works of art among these items, in their order, in two requests."""
    if not ids:
        return []
    api = f"{sites.wikidata}/w/api.php"
    items = await entities_of(
        fetch, api, ids, "labels|claims", "details", articles=ARTICLES
    )
    works = [
        item
        for one in ids
        if isinstance(item := items.get(one), dict)
        and set(KINDS_OF_ART) & set(referred_ids(item, KIND))
    ]
    referred = unique(
        one
        for prop in (CREATOR, MOVEMENT, GENRE, DEPICTS)
        for item in works
        for one in referred_ids(item, prop)
    )[:MAX_NAMES]
    names = (
        await entities_of(fetch, api, referred, "labels", "names", articles=ARTICLES)
        if referred
        else {}
    )

    def named(item: dict[str, Any], prop: str) -> list[str]:
        return [label_of(names.get(one)) for one in referred_ids(item, prop)]

    return [
        {
            **own_details(item, sites),
            "artist": named(item, CREATOR),
            "artists": [
                NamedArtist(id=one, names=names_of(names.get(one)))
                for one in referred_ids(item, CREATOR)
            ],
            "style": named(item, MOVEMENT),
            "tags": [*named(item, GENRE), *named(item, DEPICTS)],
        }
        for item in works
    ]
