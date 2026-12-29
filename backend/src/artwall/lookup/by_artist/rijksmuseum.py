"""Listing the works of an artist that the Rijksmuseum has.

Its search tells only numbers, and each work is a request, so for an artist with many
works only some are listed: the paintings first, because it has far more prints.
"""

from __future__ import annotations

from artwall.lookup.asking.client import SourceClient
from artwall.lookup.by_artist.listed import NOTHING, Listed, same_artist
from artwall.lookup.by_artist.museums import MOST_DETAILED
from artwall.lookup.rijksmuseum.search import (
    PAINTING,
    page_at,
    search_address,
    works_with,
)


async def list_in_rijksmuseum(client: SourceClient, site: str, artist: str) -> Listed:
    """Return the artist's works, with the fields of the source's mapping."""
    # A page has as many works as are listed at most, so the first one is enough.
    every = await page_at(client, search_address(site, creator=artist))
    numbers = every.numbers
    if every.total > MOST_DETAILED:
        address = search_address(site, creator=artist, **PAINTING)
        numbers = [*(await page_at(client, address)).numbers, *numbers]
    numbers = list(dict.fromkeys(numbers))[:MOST_DETAILED]
    read = await works_with(client, site, numbers)
    # It finds every artist whose name has the words, such as Jan Vermeer van Haarlem.
    own = [
        work
        for work in read
        if any(same_artist(name, artist) for name in work["every_artist_name"])
    ]
    if not own:
        return NOTHING
    return Listed(own, every.total - (len(read) - len(own)))
