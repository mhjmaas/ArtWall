"""The results that the Curator considered for an artwork, to look up from."""

from __future__ import annotations

from dataclasses import dataclass, field

from artwall.artworks.record import Candidate
from artwall.lookup.results.recent import FoundResult, RecentResults
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.settings import blank
from artwall.lookup.sources.source import Source
from artwall.lookup.sources.store import SourceNotFoundError, SourceStore


@dataclass
class ConsideredSource:
    """One source with the results of it that the Curator considered."""

    source: Source
    # It was removed since, so that its pictures cannot be fetched.
    gone: bool = False
    results: list[SourceResult] = field(default_factory=list)


def _result(candidate: Candidate, *, asks: bool) -> SourceResult:
    return SourceResult(
        title=candidate.title,
        artist=candidate.artist,
        year=candidate.year,
        style=candidate.style,
        description=candidate.description,
        tags=candidate.tags,
        picture=candidate.picture if asks else None,
        link=candidate.link,
        details_id=candidate.details_id if asks else None,
        picture_not_shared=candidate.picture_not_shared,
        titles=candidate.titles,
        descriptions=candidate.descriptions,
        artist_names=candidate.artist_names,
        artist_id=candidate.artist_id,
    )


def considered_by_source(
    candidates: tuple[Candidate, ...], sources: SourceStore
) -> list[ConsideredSource]:
    """Return the considered results by source, in the order of the candidates.

    A source that is gone has no settings to fetch a picture or details with, so its
    results come without them.
    """
    by_source: dict[str, ConsideredSource] = {}
    for candidate in candidates:
        found = by_source.get(candidate.source_id)
        if found is None:
            try:
                found = ConsideredSource(sources.get(candidate.source_id))
            except SourceNotFoundError:
                found = ConsideredSource(
                    blank(candidate.source_id, candidate.source), gone=True
                )
            by_source[candidate.source_id] = found
        found.results.append(_result(candidate, asks=not found.gone))
    return list(by_source.values())


def remembered(
    considered: list[ConsideredSource], recent: RecentResults
) -> list[tuple[Source, list[FoundResult]]]:
    """Give each result a reference, as a search does."""
    return [(one.source, recent.found(one.source, one.results)) for one in considered]
