"""Listing the works of an artist that a source has, for the sources that can."""

from __future__ import annotations

from dataclasses import dataclass

from artwall.core.text import tidy_name
from artwall.lookup.by_artist.listed import artist_key
from artwall.lookup.by_artist.museums import is_known_museum, list_in_museum
from artwall.lookup.by_artist.wikiart import list_on_wikiart
from artwall.lookup.by_artist.wikidata import list_on_wikidata
from artwall.lookup.client import SourceClient
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.pace import Priority
from artwall.lookup.search import (
    SourceResult,
    read_from_wikiart,
    read_from_wikidata,
    read_result,
)
from artwall.lookup.source import WIKIART_ID, WIKIDATA_ID, Source
from artwall.lookup.wikiart.client import WikiArtClient

_WHO = Priority.CURATOR


@dataclass(frozen=True)
class ArtistWorks:
    """The works of an artist that a source listed."""

    results: tuple[SourceResult, ...]
    total: int | None
    """How many there are, or None when only more than these is known."""
    complete: bool
    """Whether these are all of them."""


def can_list(source: Source) -> bool:
    """Tell whether a source can be asked for the works of an artist."""
    return source.id in (WIKIDATA_ID, WIKIART_ID) or is_known_museum(source)


async def works_by(source: Source, artist: str, courtesy: Courtesy) -> ArtistWorks:
    """Return the works of an artist, or none when the source does not know them.

    The source has to be one that can list. What it answered before is used again,
    also when another task asks for the same artist now. It is asked as the Curator
    asks, so lookups by hand go first. Raises SourceError.
    """
    artist = tidy_name(artist)
    async with courtesy.one_at_a_time(f"{source.id} {artist_key(artist)}"):
        if source.id == WIKIART_ID:
            async with WikiArtClient(source, courtesy, priority=_WHO) as wikiart:
                listed = await list_on_wikiart(wikiart, courtesy.wikiart, artist)
            read = read_from_wikiart
        else:
            async with SourceClient(source, courtesy, priority=_WHO) as client:
                if source.id == WIKIDATA_ID:
                    listed = await list_on_wikidata(client, courtesy.wikidata, artist)
                    read = read_from_wikidata
                else:
                    listed = await list_in_museum(client, source, artist)
                    read = read_result
    results = tuple(read(source, work) for work in listed.works)
    return ArtistWorks(results, listed.total, listed.complete)
