"""Asking the sources that are on for the works of an artist, for the tools that go
through them."""

from __future__ import annotations

from dataclasses import dataclass

from artwall.curator.unanswered import Request
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.listing import can_list, works_by
from artwall.lookup.client import SourceError
from artwall.lookup.search import SourceResult
from artwall.lookup.source import Source
from artwall.lookup.spent import SourceSpentError

CANNOT_LIST = "It cannot list works by artist."
NOT_FOUND = "It does not know an artist with this name."
Works = list[tuple[Source, SourceResult]]


@dataclass(frozen=True)
class Listed:
    """What the sources have of an artist."""

    told: list[dict[str, object]]
    """What each has, for the model."""
    steps: list[str]
    failed: list[str]
    """The steps for the sources that did not answer."""
    works: Works


async def works_in(
    workbench: Workbench,
    sources: list[Source],
    artist: str,
    artwork_id: str | None = None,
    most_seconds: float | None = None,
) -> Listed:
    """Ask the sources one after the other, for a work of the user if given. One that
    fails tells why, except that an hour that is spent ends it. With the most seconds
    that one may take, each has to answer within those, and within its share of the time
    that is left."""
    told: list[dict[str, object]] = []
    steps: list[str] = []
    failed: list[str] = []
    works: Works = []
    for number, source in enumerate(sources):
        if not can_list(source):
            told.append({"source": source.name, "problem": CANNOT_LIST})
            continue
        most = (
            None
            if most_seconds is None
            else workbench.seconds_for(most_seconds, len(sources) - number)
        )
        request = Request(source.id, "works", artist)
        asking = works_by(source, artist, workbench.library.courtesy)
        try:
            found = await workbench.unanswered.answer(
                source, request, artwork_id, asking, most
            )
        except SourceSpentError:
            raise
        except SourceError as error:
            told.append({"source": source.name, "problem": str(error)})
            failed.append(f"Could not list works in {source.name}: {error}")
            steps.append(failed[-1])
            continue
        if not found.results and found.complete:
            told.append({"source": source.name, "problem": NOT_FOUND})
            steps.append(f"Found no works by {artist} in {source.name}")
            continue
        count = len(found.results)
        about: dict[str, object] = {"source": source.name, "works": count}
        if not found.complete:
            about["not_all"] = (
                f"It has more, of which these are {count}."
                if found.total is None
                else f"It has {found.total}, of which these are {count}."
            )
        told.append(about)
        works += [(source, result) for result in found.results]
        noun = "work" if count == 1 else "works"
        steps.append(f"Looked through {count} {noun} by {artist} in {source.name}")
    for source in sources:
        workbench.order.note_listed(source, artist)
    steps = steps or [f"Found no source that lists works by {artist}"]
    return Listed(told, steps, failed, works)
