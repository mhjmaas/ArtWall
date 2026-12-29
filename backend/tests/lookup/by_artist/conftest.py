"""The sources on this computer, and asking them for an artist's works."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.by_artist.listing import ArtistWorks, works_by
from artwall.lookup.sources.source import WIKIART, Codes, Limits, Source, WikidataSites
from support.artist_requests import Ask
from support.fake_museums import Museums, open_museums
from support.fake_wikiart import ACCESS, SECRET, WikiArt
from support.fake_wikidata import Wikidata, open_wikidata

AT_ONCE = Limits(per_minute=600_000, at_once=4)


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    """Run Wikidata on this computer."""
    with open_wikidata() as found:
        yield found


@pytest.fixture
def museums() -> Iterator[Museums]:
    """Run the museums that Artwall starts with on this computer."""
    with open_museums() as found:
        yield found


@pytest.fixture
def signed_in() -> Source:
    """WikiArt with the user's keys, and without waiting between requests."""
    limits = replace(AT_ONCE, per_hour=400)
    return replace(WIKIART, enabled=True, codes=Codes(ACCESS, SECRET), limits=limits)


@pytest.fixture
def ask(tmp_path: Path, wikidata: Wikidata, wikiart: WikiArt) -> Ask:
    """Ask a source for an artist's works, as after a restart each time: only what
    is kept in files is still known."""

    def asked(source: Source, artist: str) -> ArtistWorks:
        async def run() -> ArtistWorks:
            sites = WikidataSites(wikidata.base, wikidata.base, wikidata.base)
            courtesy = Courtesy(tmp_path, sites, wikiart.base)
            quick = source if source.limits else replace(source, limits=AT_ONCE)
            return await works_by(quick, artist, courtesy)

        return asyncio.run(run())

    return asked
