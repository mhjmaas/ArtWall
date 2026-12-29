"""Reading a work of the Rijksmuseum by its page there."""

from __future__ import annotations

from artwall.lookup.asking.client import SourceClient
from artwall.lookup.linked.pages import object_in
from artwall.lookup.results.result import SourceResult
from artwall.lookup.rijksmuseum.search import page_at, search_address, works_with
from artwall.lookup.search import read_from_rijksmuseum
from artwall.lookup.sources.source import Source

MOST_WITH_NUMBER = 3
"""How many works with a number are looked at."""


async def work_on_page(
    client: SourceClient, museum: Source, site: str, link: str
) -> SourceResult | None:
    """Return the work that a page is about, in two requests, or None when the museum
    does not have it there any more. Raises SourceError."""
    number = object_in(link)
    if number is None:
        return None
    found = await page_at(client, search_address(site, objectNumber=number))
    if not found.numbers:
        return None
    # The number of a part starts with that of the whole, so the page has to tell.
    works = await works_with(client, site, found.numbers[:MOST_WITH_NUMBER])
    results = (read_from_rijksmuseum(museum, work) for work in works)
    return next((one for one in results if one.link == link), None)
