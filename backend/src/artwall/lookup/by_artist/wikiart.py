"""Listing the works of an artist that WikiArt knows.

WikiArt has no search for artists. Its search for works tells the ID of the artist of
each, and with that ID it lists the artist's works, 60 to a page. Each page is a
request that counts toward the hour, and is kept, so a list that the end of the hour
interrupts goes on from there.
"""

from __future__ import annotations

import re

from artwall.lookup.by_artist.listed import MAX_WORKS, NOTHING, Listed, same_artist
from artwall.lookup.wikiart.client import WikiArtClient
from artwall.lookup.wikiart.search import (
    api_address,
    found_work,
    has_works,
    works_in,
)

# It comes encoded, and encoding it again makes WikiArt answer with an error.
_TOKEN = re.compile(r"[\w%.~-]{1,2000}", re.ASCII)


async def list_on_wikiart(client: WikiArtClient, site: str, artist: str) -> Listed:
    """Return the artist's works, with the fields of WikiArt's mapping."""
    answer = await client.fetch(
        api_address(site, "PaintingSearch", term=artist), "search", usable=has_works
    )
    artist_id = next(
        (
            work["artistId"]
            for work in works_in(answer)
            if isinstance(work.get("artistId"), str)
            and same_artist(_text(work.get("artistName")), artist)
        ),
        None,
    )
    if artist_id is None:
        return NOTHING
    first = api_address(site, "PaintingsByArtist", id=artist_id)
    address, works = first, []
    while True:
        answer = await client.fetch(address, "list", usable=has_works)
        works += works_in(answer)
        if not (isinstance(answer, dict) and answer.get("hasMore")):
            return Listed(list(map(found_work, works)), len(works))
        token = _text(answer.get("paginationToken")) or ""
        if len(works) >= MAX_WORKS or not _TOKEN.fullmatch(token):
            return Listed(list(map(found_work, works)), None)
        address = f"{first}&paginationToken={token}"


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None
