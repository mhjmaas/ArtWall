"""Trying the Curator out on many works of art with the connected model, before it
curates the whole collection, without changing the catalog.

The owner runs it on about a hundred varied works:

    uv run --project backend python -m artwall.curator.curating.trying --works 100

with the same ART_ROOT and DATA_DIR as Artwall. It writes a report page to
DATA_DIR/curator_trials/, which compares the ways of working.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import time
from collections.abc import Sequence
from datetime import datetime
from functools import partial
from pathlib import Path

from fastapi.concurrency import run_in_threadpool

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.active_filters import NO_FILTERS
from artwall.catalog.curation import Curation, apply_curation
from artwall.catalog.store import Catalog
from artwall.core.config import Settings
from artwall.curator.connection import Limits
from artwall.curator.curating.report import Tried, Way, report_page
from artwall.curator.curating.task import MOST_TOGETHER, curating_task, grouped
from artwall.curator.curating.tool import Saved
from artwall.curator.curator import Curator
from artwall.curator.log import CuratorLog
from artwall.curator.settings import environment_connection
from artwall.curator.store import ModelStore
from artwall.curator.task import TaskOutcome, Ways
from artwall.curator.tools.pictures import UNREADABLE_ERRORS, small_copy
from artwall.curator.trial import try_model
from artwall.curator.workbench import Library
from artwall.lookup.client import SourceError
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.pace import Priority
from artwall.lookup.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.source import WikidataSites, is_website
from artwall.lookup.store import SourceNotFoundError, SourceStore
from artwall.lookup.web.search import WebSearch
from artwall.lookup.web.sites import website
from artwall.thumbnails.store import ThumbnailStore

WAYS: dict[str, Way] = {
    "one+at-once": Way("One work per task, several steps at once", "one", True),
    "one+step-by-step": Way("One work per task, one step at a time", "one", False),
    "artist+at-once": Way(
        "A few works by the same artist, several steps at once", "by-artist", True
    ),
    "artist+step-by-step": Way(
        "A few works by the same artist, one step at a time", "by-artist", False
    ),
}
FOLDER = "curator_trials"


def _chosen(catalog: Catalog, works: int, seed: int) -> list[ArtworkRecord]:
    """Choose varied works of art at random, each with a few more by its artist,
    so that both kinds of task have works to do. They are as the Curator knows them."""
    art = catalog.curators_art.page(10_000_000, 0, NO_FILTERS).records
    by_artist: dict[str, list[ArtworkRecord]] = {}
    for record in art:
        by_artist.setdefault(name_key(record.artist or ""), []).append(record)
    order = list(art)
    random.Random(seed).shuffle(order)
    chosen: dict[str, ArtworkRecord] = {}
    for record in order:
        key = name_key(record.artist or "")
        family = by_artist[key][: MOST_TOGETHER - 1] if key else []
        for one in [record, *family]:
            if len(chosen) < works:
                chosen.setdefault(one.id, one)
    return list(chosen.values())


def _small_picture(library: Library, record: ArtworkRecord) -> bytes | None:
    try:
        return small_copy(library.thumbnails.get(record))
    except UNREADABLE_ERRORS:
        return None


async def _found_picture(library: Library, curation: Curation | None) -> bytes | None:
    """Return a small copy of the picture of the result that it found the same."""
    match = curation and curation.match
    if not match or not match.picture:
        return None
    try:
        source = (
            website(match.source)
            if is_website(match.source_id)
            else await run_in_threadpool(library.sources.get, match.source_id)
        )
        found = await fetch_small_picture(
            source, match.picture, library.courtesy, priority=Priority.CURATOR
        )
        return await run_in_threadpool(small_copy, found)
    except (SourceNotFoundError, SourceError, UnusablePictureError, *UNREADABLE_ERRORS):
        return None


def _result(outcome: TaskOutcome, curation: Curation | None) -> str:
    if outcome.result != "Done":
        return outcome.result
    if curation is None:
        return "Ended without saving details"
    return "Curated" if curation.status == "curated" else "Unable to match"


async def _tried(
    curator: Curator,
    known: ArtworkRecord,
    curation: Curation | None,
    outcome: TaskOutcome,
    seconds: float,
) -> Tried:
    """What came of one work, which the catalog does not keep."""
    library = curator.library
    # The report is for the user, who can see all of it.
    record = await run_in_threadpool(library.catalog.find, known.id) or known
    saved = curation if outcome.result == "Done" else None
    return Tried(
        before=record,
        after=apply_curation(record, saved) if saved else None,
        curation=saved,
        result=_result(outcome, curation),
        steps=outcome.steps,
        seconds=seconds,
        picture=await run_in_threadpool(_small_picture, library, record),
        found_picture=await _found_picture(library, saved),
    )


async def _try_way(
    curator: Curator, records: list[ArtworkRecord], way: Way, pictures: bool
) -> list[Tried]:
    by_id = {record.id: record for record in records}
    tried: list[Tried] = []
    for group in grouped(records, way.together):
        saved: Saved = {}
        wikiart = await run_in_threadpool(curator.library.wikiart_per_hour)
        wikipedia = await run_in_threadpool(curator.library.uses_wikipedia)
        web = await run_in_threadpool(curator.library.web.state)
        lists = await run_in_threadpool(curator.library.catalog.lists.lists)
        started = time.monotonic()
        outcome = await curator.run(
            curating_task(
                group,
                saved,
                lists=lists,
                wikiart=wikiart is not None,
                wikipedia=wikipedia,
                web=web == "ready",
            ),
            ways=Ways(code=way.at_once, pictures=pictures),
            keep_steps=False,
        )
        seconds = (time.monotonic() - started) / len(group)
        for artwork_id in group:
            tried.append(
                await _tried(
                    curator, by_id[artwork_id], saved.get(artwork_id), outcome, seconds
                )
            )
    return tried


async def try_curating(
    curator: Curator, *, works: int, ways: Sequence[Way], seed: int = 0
) -> Path:
    """Curate a number of works in each way, and return the report page."""
    catalog = curator.library.catalog
    records = await run_in_threadpool(_chosen, catalog, works, seed)
    pictures = (await curator.ways()).pictures
    sections = [(way, await _try_way(curator, records, way, pictures)) for way in ways]
    folder = catalog.data_dir / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    started = datetime.now()
    report = folder / f"trial-{started:%Y-%m-%d-%H%M%S}.html"
    report.write_text(report_page(sections, started), encoding="utf-8")
    return report


def curator_from(settings: Settings) -> Curator:
    """Return the Curator as Artwall makes it, without starting Artwall."""
    catalog = Catalog(settings.data_dir)
    catalog.initialize()
    courtesy = Courtesy(
        settings.data_dir,
        WikidataSites(
            settings.wikidata_address,
            settings.commons_address,
            settings.wikipedia_address,
        ),
        settings.wikiart_address,
        settings.rijksmuseum_address,
    )
    library = Library(
        catalog,
        ThumbnailStore(
            settings.art_root, catalog.content_hashes, catalog.vouches_for
        ),
        SourceStore(settings.data_dir),
        courtesy,
        RecentResults(),
        WebSearch(settings.data_dir, courtesy, settings.tavily_address),
    )
    limits = Limits(answer_seconds=settings.model_answer_seconds)
    return Curator(
        library,
        ModelStore(settings.data_dir, defaults=environment_connection(settings)),
        limits,
        CuratorLog(settings.data_dir),
        try_out=partial(try_model, limits=limits),
    )


def main(arguments: Sequence[str] | None = None) -> None:
    """Try the Curator out from the command line, and say where the report is."""
    parser = argparse.ArgumentParser(
        description="Curate works of art with the connected model, and write a"
        " report page to DATA_DIR. The catalog does not change."
    )
    parser.add_argument("--works", type=int, default=100, help="How many works.")
    parser.add_argument(
        "--ways",
        default=",".join(WAYS),
        help=f"Which ways, separated by commas: {', '.join(WAYS)}.",
    )
    parser.add_argument("--seed", type=int, default=0, help="Which works to choose.")
    given = parser.parse_args(arguments)
    names = [name.strip() for name in given.ways.split(",") if name.strip()]
    unknown = [name for name in names if name not in WAYS]
    if unknown or given.works < 1:
        parser.error(f"Choose at least one work, and ways of {', '.join(WAYS)}.")
    curator = curator_from(Settings.from_env())
    if not curator.connected():
        parser.error("Connect the Curator’s model in Artwall setup first.")
    report = asyncio.run(
        try_curating(
            curator,
            works=given.works,
            ways=[WAYS[name] for name in names],
            seed=given.seed,
        )
    )
    print(f"The report is in {report}")


if __name__ == "__main__":
    main()
