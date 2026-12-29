"""Listing the works of an artist in the museums that Artwall starts with.

All of them have a search by artist at the address of their other search, so it is
asked in place of the words. Only Artwall knows how; the settings of a source do not
tell, so a source that the user added, or gave another address, cannot be listed
from.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from urllib.parse import parse_qsl, urlencode, urlsplit

from artwall.lookup.asking.client import SourceClient
from artwall.lookup.by_artist.listed import MAX_WORKS, NOTHING, Listed, same_artist
from artwall.lookup.search import (
    listed_results,
    read_result,
    results_with_details,
)
from artwall.lookup.sources.mapping import values_at
from artwall.lookup.sources.source import CLEVELAND_ID, STARTING_SOURCES, Source

PAGE_SIZE = 100
"""As many as each museum gives at once."""
MOST_DETAILED = 100
"""How many works are listed from a museum that takes a request for each."""


@dataclass(frozen=True)
class _ByArtist:
    """How a museum is asked for the works of an artist."""

    asks: Callable[[int], dict[str, str]]
    """What its address gets in place of the words, by the number of the page."""
    total: str
    """Where the answer tells how many works there are."""


_KNOWN = {
    "art-institute-of-chicago": _ByArtist(
        lambda page: {
            "query[match_phrase][artist_title]": "{query}",
            "page": str(page),
        },
        "pagination.total",
    ),
    "the-met": _ByArtist(
        lambda page: {
            "artistOrCulture": "true",
            "q": "{query}",
            "offset": str((page - 1) * PAGE_SIZE),
        },
        "total",
    ),
    CLEVELAND_ID: _ByArtist(
        lambda page: {
            "artists": "{query}",
            "skip": str((page - 1) * PAGE_SIZE),
        },
        "info.total",
    ),
}
_PATHS = {one.id: urlsplit(one.search_address).path for one in STARTING_SOURCES}


def is_known_museum(source: Source) -> bool:
    """Tell whether Artwall knows how to ask this source for an artist's works."""
    return (
        source.id in _KNOWN
        and urlsplit(source.search_address).path == _PATHS[source.id]
    )


async def list_in_museum(client: SourceClient, source: Source, artist: str) -> Listed:
    """Return the artist's works, with the fields of the source's mapping."""
    museum = _KNOWN[source.id]
    most = MOST_DETAILED if source.details_address else MAX_WORKS
    works: list[object] = []
    total, page = 0, 1
    while True:
        address = _paged(source, museum, page).search_url(artist)
        answer = await client.fetch(address, "list")
        found = listed_results(source, answer)
        works += found
        told = values_at(answer, museum.total)
        total = told[0] if told and isinstance(told[0], int) else len(works)
        if not found or len(works) >= min(total, most):
            break
        page += 1
    read = works[:most]
    if source.details_address and read:
        read = await results_with_details(source, client, read)
    # The museums also answer with works after the artist, or by a namesake.
    own = [one for one in read if same_artist(read_result(source, one).artist, artist)]
    if not own:
        return NOTHING
    return Listed(own, total - (len(read) - len(own)))


def _paged(source: Source, museum: _ByArtist, page: int) -> Source:
    """Return the source with an address that searches by artist."""
    parts = urlsplit(source.search_address)
    others = {
        name: value
        for name, value in parse_qsl(parts.query)
        if "{query}" not in value and name != "limit"
    }
    query = {**others, **museum.asks(page), "limit": str(PAGE_SIZE)}
    # The places for the artist and the key stay as they are, to be filled in.
    address = parts._replace(query=urlencode(query, safe="{}")).geturl()
    return replace(source, search_address=address)
