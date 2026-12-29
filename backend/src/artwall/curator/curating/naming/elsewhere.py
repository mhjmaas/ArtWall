"""What else tells how a work or its artist is called: the item of the match in
Wikidata, and other results in which Artwall recognized the work. No model is asked for
that, and what goes wrong only leaves the names to the Curator."""

from __future__ import annotations

import asyncio
from collections.abc import Collection
from dataclasses import dataclass

from fastapi.concurrency import run_in_threadpool

from artwall.artworks.artists.names import same_artist
from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.words import versions_in, words_of
from artwall.core.codes import told
from artwall.curator.curating.matching.confirmed import recognized_results
from artwall.curator.workbench import Workbench
from artwall.lookup.asking.pace import Priority
from artwall.lookup.exceptions import SourceError
from artwall.lookup.in_wikidata import artist_in_wikidata, work_in_wikidata
from artwall.lookup.results.in_languages import artist_told
from artwall.lookup.results.recent import FoundResult
from artwall.lookup.sources.source import WIKIDATA_ID, Source
from artwall.lookup.sources.store import UnreadableSourcesError

SECONDS_FOR_NAMES = 20.0
"""How long Wikidata may take, because a work can do without."""


@dataclass(frozen=True)
class CalledElsewhere:
    """The results that are the same work as a match, that itself first."""

    results: tuple[FoundResult, ...] = ()
    is_certain: bool = True
    """The pictures confirmed that match."""

    @property
    def pages_read(self) -> tuple[str, ...]:
        """The pages of which all titles are known by now, which nobody has to ask for
        again: those of sources that tell them by language, and that of the match when
        Wikidata told what it knows of it."""
        in_languages = [one for one in self.results if one.result.titles]
        if any(one.source.id == WIKIDATA_ID for one in in_languages):
            in_languages = [*self.results[:1], *in_languages]
        links = (one.result.link for one in in_languages)
        return tuple(dict.fromkeys(filter(None, links)))

    @property
    def artists(self) -> tuple[ToldArtist, ...]:
        """What those other than the match tell about the artist."""
        told = (
            artist_told(one, is_certain=self.is_certain) for one in self.results[1:]
        )
        return tuple(one for one in told if one is not None)


async def called_elsewhere(
    workbench: Workbench, artwork_id: str, match: FoundResult, *, is_certain: bool
) -> CalledElsewhere:
    """Return a match with its item in Wikidata, unless it tells its names in several
    languages itself, and with the other results that are surely the same work."""
    item = None if match.result.titles else await _item_of(workbench, match)
    # Without that, those can show the work while the match is another one.
    recognized = recognized_results(workbench, artwork_id) if is_certain else []
    others = [
        one
        for one in recognized
        if one.reference != match.reference and _is_the_same(one, match)
    ]
    return CalledElsewhere(
        (match, *((item,) if item else ()), *others), is_certain=is_certain
    )


async def artist_called(workbench: Workbench, name: str) -> ToldArtist | None:
    """Return what Wikidata tells about the artist of a work without a match, when it
    has exactly one with this name."""
    wikidata = await _wikidata(workbench)
    if wikidata is None:
        return None
    workbench.doing(told("searching-source", source=wikidata.name, words=name))
    try:
        async with asyncio.timeout(workbench.seconds_for(SECONDS_FOR_NAMES)):
            return await artist_in_wikidata(
                wikidata,
                name,
                workbench.language,
                workbench.library.courtesy,
                Priority.CURATOR,
            )
    except (SourceError, TimeoutError):
        return None


def _is_the_same(found: FoundResult, match: FoundResult) -> bool:
    """Tell whether another result in which Artwall recognized the work is the same one
    as the match: by the same artist, and no study or copy unless the match is one."""
    ours, theirs = match.result, found.result
    if not same_artist(ours.artist, theirs.artist):
        return False
    artists = words_of(f"{ours.artist} {theirs.artist}")
    return _versions(ours.every_title, artists) == _versions(
        theirs.every_title, artists
    )


def _versions(titles: Collection[str], artists: Collection[str]) -> set[str]:
    return {one for title in titles for one in versions_in(title, artists)}


async def _item_of(workbench: Workbench, match: FoundResult) -> FoundResult | None:
    wikidata = await _wikidata(workbench)
    if wikidata is None:
        return None
    library = workbench.library
    try:
        async with asyncio.timeout(workbench.seconds_for(SECONDS_FOR_NAMES)):
            item = await work_in_wikidata(
                wikidata, match.result, library.courtesy, Priority.CURATOR
            )
    except (SourceError, TimeoutError):
        return None
    if item is None:
        return None
    [found] = library.recent.found(wikidata, [item])
    return found


async def _wikidata(workbench: Workbench) -> Source | None:
    """Return Wikidata when it is on."""
    try:
        in_use = await run_in_threadpool(workbench.in_use)
    except UnreadableSourcesError:
        return None
    return next((one for one in in_use.first if one.id == WIKIDATA_ID), None)
