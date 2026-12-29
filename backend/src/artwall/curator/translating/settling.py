"""What a work of an order gets from the page of its match, by the rules of a match."""

from __future__ import annotations

from dataclasses import replace

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import Origin
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.saving.settled import Settled
from artwall.catalog.translating.saving import FoundNames, match_origins
from artwall.curator.curating.naming.titles import GivenTitle, settled_title
from artwall.languages.offered import ENGLISH, NOT_KNOWN
from artwall.lookup.results.in_languages import artist_told
from artwall.lookup.results.recent import FoundResult
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import WIKIDATA, Source

_ONLY_ITS_PAGE = SourceResult(None, None, None, None, None, (), None, None)


def found_names(
    work: int, link: str, source: Source, result: SourceResult | None, language: str
) -> FoundNames:
    """Return what a work gets from what is told about it on the page of its match.
    Without a result, only that the page was read is kept."""
    if result is None:
        return FoundNames(work, link)

    def titles(record: ArtworkRecord) -> Settled:
        on_page = results_on_page(record, link, source, result)
        return _settled(record, on_page, language)

    def artist(record: ArtworkRecord) -> ToldArtist | None:
        _, found = results_on_page(record, link, source, result)
        return artist_told(found, is_certain=not record.match_not_confirmed)

    is_of_page = result.link == link
    also_read = () if is_of_page or result.link is None else (result.link,)
    return FoundNames(work, link, also_read, titles, artist)


def results_on_page(
    record: ArtworkRecord, link: str, source: Source, result: SourceResult
) -> tuple[FoundResult, FoundResult]:
    """Return a match of a work by its page, and what was found by it."""
    origin = replace(match_origins(record)[link], type="source")
    # The item in Wikidata of a work of a museum gives names of its own.
    by = {"title": origin, "artist": origin} if result.link == link else {}
    return match_from(origin), FoundResult("", source, result, 0, by)


def match_from(origin: Origin) -> FoundResult:
    """Return the match of a work, which tells nothing more than who gave the work its
    title. Which source that is does not count beside the origin."""
    return FoundResult("", WIKIDATA, _ONLY_ITS_PAGE, 0, {"title": origin})


def _settled(
    record: ArtworkRecord, results: tuple[FoundResult, ...], language: str
) -> Settled:
    """Return the titles that a work gets. One that a user typed before Artwall kept
    languages showed in English, and goes on to, whatever a source calls the work."""
    settled = settled_title(
        record, results, GivenTitle(), language, again=False
    ).settled
    original = settled.original
    if original is None or original.origin.type != "user":
        return settled
    if original != record.texts["title"].get(NOT_KNOWN):
        return settled
    others = {one: text for one, text in settled.titles.items() if one != ENGLISH}
    return (
        replace(settled, language_told=ENGLISH, titles=others) if others else Settled()
    )
