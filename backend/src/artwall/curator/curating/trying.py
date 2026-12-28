"""Trying the Curator out on many works of art with the connected model, before it
curates the whole collection, without changing the catalog.

The owner runs it on about a hundred varied works:

    uv run --project backend python -m artwall.curator.curating.trying --works 100

with the same ART_ROOT and DATA_DIR as Artwall. It writes a report page to
DATA_DIR/curator_trials/, which compares the ways of working. With --language, the
Curator works as if Artwall were in that language. For that it reads a copy of the
catalog, which goes away afterwards. When the trial is killed, the next one removes the
copy, or Artwall when it starts.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import time
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path

from fastapi.concurrency import contextmanager_in_threadpool, run_in_threadpool

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.filters.active import NO_FILTERS
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from artwall.catalog.trial_copy import as_it_would_be, copied_catalog
from artwall.catalog.trial_folders import FOLDER
from artwall.core.config import Settings
from artwall.curator.curating.report import Tried, Way, report_page
from artwall.curator.curating.report_texts import given_texts
from artwall.curator.curating.saving.tool import Saved
from artwall.curator.curating.task import curating_task
from artwall.curator.curator import Curator
from artwall.curator.log import CuratorLog
from artwall.curator.model.connection import Limits
from artwall.curator.model.settings import environment_connection
from artwall.curator.model.store import ModelStore
from artwall.curator.model.trial import try_model
from artwall.curator.task import TaskOutcome, Ways
from artwall.curator.tools.pictures import UNREADABLE_ERRORS, small_copy
from artwall.curator.workbench import Library
from artwall.languages.offered import OFFERED
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.exceptions import SourceError
from artwall.lookup.results.picture import UnusablePictureError, fetch_small_picture
from artwall.lookup.results.recent import RecentResults
from artwall.lookup.sources.source import WikidataSites, is_website
from artwall.lookup.sources.store import SourceNotFoundError, SourceStore
from artwall.lookup.web.search import WebSearch
from artwall.lookup.web.sites import website
from artwall.thumbnails.store import ThumbnailStore

WAYS: dict[str, Way] = {
    "at-once": Way("Several steps at once", at_once=True),
    "step-by-step": Way("One step at a time", at_once=False),
}


def _chosen(catalog: Catalog, works: int, seed: int) -> list[ArtworkRecord]:
    """Choose works of art at random, as the Curator knows them."""
    art = list(catalog.curators_art.page(10_000_000, 0, NO_FILTERS).records)
    random.Random(seed).shuffle(art)
    return art[:works]


def _is_still_art(library: Library, record: ArtworkRecord) -> bool:
    """Tell whether the user has not hidden a work since the trial began, so that not
    even its title goes to a source."""
    return library.catalog.curators_art.find(record.id) is not None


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
    if not outcome.done:
        return outcome.result
    if curation is None:
        return "Ended without saving details"
    return "Curated" if curation.status == "curated" else "Unable to match"


async def _tried(
    curator: Curator,
    known: ArtworkRecord,
    kept: Saved,
    outcome: TaskOutcome,
    seconds: float,
) -> Tried:
    """What came of one work, which the catalog does not keep."""
    library, curation = curator.library, kept.curation
    # The report is for the user, who can see all of it.
    record = await run_in_threadpool(library.catalog.find, known.id) or known
    saved = curation if outcome.done else None
    would_be = saved and await run_in_threadpool(
        as_it_would_be, library.catalog, known.id, saved
    )
    return Tried(
        before=record,
        after=would_be.record if would_be else None,
        curation=saved,
        result=_result(outcome, curation),
        steps=tuple(step.text for step in outcome.steps),
        seconds=seconds,
        picture=await run_in_threadpool(_small_picture, library, record),
        found_picture=await _found_picture(library, saved),
        given=given_texts(would_be) if would_be else {},
        written_again=kept.questions.to_write_again,
        in_another_language=kept.in_another_language if saved else 0,
    )


async def _try_way(
    curator: Curator, records: list[ArtworkRecord], way: Way, pictures: bool
) -> list[Tried]:
    tried: list[Tried] = []
    for record in records:
        if not await run_in_threadpool(_is_still_art, curator.library, record):
            continue
        saved = Saved()
        task = await curating_task(curator.library, record.id, saved)
        started = time.monotonic()
        outcome = await curator.run(
            task, ways=Ways(code=way.at_once, pictures=pictures), keep_steps=False
        )
        seconds = time.monotonic() - started
        tried.append(await _tried(curator, record, saved, outcome, seconds))
    return tried


async def try_curating(
    curator: Curator,
    *,
    works: int,
    ways: Sequence[Way],
    seed: int = 0,
    language: str | None = None,
) -> Path:
    """Curate a number of works in each way, and return the report page. The Curator
    works as if Artwall were in the language, or else in the one that it is in."""
    users = curator.library.catalog
    chosen = language or await run_in_threadpool(users.lists.language)
    pictures = (await curator.ways()).pictures
    folder = users.data_dir / FOLDER
    async with contextmanager_in_threadpool(
        copied_catalog(users, folder, chosen)
    ) as copied:
        library = replace(curator.library, open_catalog=copied.current)
        there = curator.reading(library)
        records = await run_in_threadpool(_chosen, library.catalog, works, seed)
        sections = [
            (way, await _try_way(there, records, way, pictures)) for way in ways
        ]
    started = datetime.now()
    report = folder / f"trial-{started:%Y-%m-%d-%H%M%S}.html"
    report.write_text(report_page(sections, started, chosen), encoding="utf-8")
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
        lambda: catalog,
        ThumbnailStore(settings.art_root, catalog.content_hashes, catalog.vouches_for),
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
    parser.add_argument(
        "--language",
        choices=list(OFFERED),
        help="The language that the Curator writes in, without switching Artwall."
        " Without it, that is the language of Artwall.",
    )
    given = parser.parse_args(arguments)
    names = [name.strip() for name in given.ways.split(",") if name.strip()]
    unknown = [name for name in names if name not in WAYS]
    if unknown or given.works < 1:
        parser.error(f"Choose at least one work, and ways of {', '.join(WAYS)}.")
    curator = curator_from(Settings.from_env())
    if not curator.connected():
        parser.error("Connect the Curator’s model in Settings first.")
    report = asyncio.run(
        try_curating(
            curator,
            works=given.works,
            ways=[WAYS[name] for name in names],
            seed=given.seed,
            language=given.language,
        )
    )
    print(f"The report is in {report}")


if __name__ == "__main__":
    main()
