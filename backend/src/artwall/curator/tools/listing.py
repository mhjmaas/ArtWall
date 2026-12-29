"""Asking the sources that are on for the works of an artist, for the tools that go
through them."""

from __future__ import annotations

from dataclasses import dataclass

from artwall.core.codes import told
from artwall.curator.steps import Step, why_of, works_not_listed
from artwall.curator.unanswered import Request
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.listing import can_list, works_by
from artwall.lookup.exceptions import SourceError, SourceSpentError
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import Source

CANNOT_LIST = "It cannot list works by artist."
NOT_FOUND = "It does not know an artist with this name."
Works = list[tuple[Source, SourceResult]]


@dataclass(frozen=True)
class Listed:
    """What the sources have of an artist."""

    about: list[dict[str, object]]
    """What each has, for the model."""
    steps: list[Step]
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
    about: list[dict[str, object]] = []
    steps: list[Step] = []
    works: Works = []
    for number, source in enumerate(sources):
        if not can_list(source):
            about.append({"source": source.name, "problem": CANNOT_LIST})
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
            about.append({"source": source.name, "problem": str(error)})
            steps.append(works_not_listed(source.name, why_of(error)))
            continue
        if not found.results and found.complete:
            about.append({"source": source.name, "problem": NOT_FOUND})
            steps.append(
                Step(
                    told("artist-without-works", artist=artist, source=source.name),
                    f"Found no works by {artist} in {source.name}",
                )
            )
            continue
        count = len(found.results)
        one: dict[str, object] = {"source": source.name, "works": count}
        if not found.complete:
            one["not_all"] = (
                f"It has more, of which these are {count}."
                if found.total is None
                else f"It has {found.total}, of which these are {count}."
            )
        about.append(one)
        works += [(source, result) for result in found.results]
        noun = "work" if count == 1 else "works"
        steps.append(
            Step(
                told(
                    "artist-looked-through",
                    works=count,
                    artist=artist,
                    source=source.name,
                ),
                f"Looked through {count} {noun} by {artist} in {source.name}",
            )
        )
    for source in sources:
        workbench.order.note_listed(source, artist)
    if not steps:
        none = f"Found no source that lists works by {artist}"
        steps.append(Step(told("no-source-lists-artist", artist=artist), none))
    return Listed(about, steps, works)
