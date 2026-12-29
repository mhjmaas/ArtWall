"""What Wikidata calls a work that another source has, and an artist of whom only the
name is known."""

from __future__ import annotations

from urllib.parse import quote

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import Origin
from artwall.lookup.asking.client import BeforeAsking, SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.by_artist.wikidata import artists_called, page_of_works
from artwall.lookup.results.result import SourceResult
from artwall.lookup.search import read_from_wikidata
from artwall.lookup.sources.source import Source
from artwall.lookup.wikidata.asking import entities_of
from artwall.lookup.wikidata.names import ARTICLES, names_of
from artwall.lookup.wikidata.search import works_of
from artwall.lookup.wikipedia.article import item_of


async def work_in_wikidata(
    wikidata: Source, result: SourceResult, courtesy: Courtesy, priority: Priority
) -> SourceResult | None:
    """Return the item of a work that another source has, by the number that it has
    there, or None when Wikidata does not know that. Raises SourceError."""
    sites = courtesy.wikidata
    async with SourceClient(wikidata, courtesy, priority=priority) as client:
        item = await item_of(client.fetch, sites, result)
        works = await works_of(client.fetch, sites, [item]) if item else []
    return read_from_wikidata(wikidata, works[0]) if works else None


async def artist_in_wikidata(
    wikidata: Source,
    name: str,
    language: str,
    courtesy: Courtesy,
    priority: Priority,
    before_asking: BeforeAsking | None = None,
) -> ToldArtist | None:
    """Return what Wikidata tells about the artist with this very name, or None unless
    exactly one with works of art there has it. Raises SourceError."""
    sites = courtesy.wikidata
    api = f"{sites.wikidata}/w/api.php"
    async with SourceClient(
        wikidata, courtesy, priority=priority, before_asking=before_asking
    ) as client:
        found: list[str] = []
        called = await artists_called(client, api, name, language)
        for artist_id in dict.fromkeys(one for one, _ in called):
            works, _ = await page_of_works(client, api, artist_id, 0)
            if works:
                found.append(artist_id)
            if len(found) > 1:
                return None
        if not found:
            return None
        [artist_id] = found
        items = await entities_of(
            client.fetch, api, [artist_id], "labels", "names", articles=ARTICLES
        )
    names = names_of(items.get(artist_id))
    if not names:
        return None
    link = f"{sites.wikidata}/wiki/{quote(artist_id, safe='')}"
    return ToldArtist(
        names,
        Origin("source", wikidata.name, link),
        artist_id,
        found_by=name,
    )
