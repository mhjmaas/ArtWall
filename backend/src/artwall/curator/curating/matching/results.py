"""The results of its task that the Curator saves: what a match gives a work, and those
that it considered."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from artwall.artworks.origins import Origin, OriginField
from artwall.artworks.reasons import Reason, in_language
from artwall.artworks.record import Candidate
from artwall.artworks.text_languages import language_told
from artwall.catalog.saving.curation import Value
from artwall.curator.curating.texts import MAX_ACCEPTED, MAX_REASON, fitted, plain
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED
from artwall.curator.tools.references import result_of
from artwall.curator.workbench import Workbench
from artwall.languages.offered import NOT_KNOWN
from artwall.lookup.results.in_languages import (
    artist_told,
    descriptions_of,
    titles_of,
)
from artwall.lookup.results.recent import FoundResult

NOT_FOUND = (
    "There is no result with this reference in this task. A match must be a result"
    " that a source returned in this task."
)
LEFT_OUT = (
    "{number} of the results that you considered {names} no reference of this task, so"
    " Artwall left {them} out. Give each as “reference: why it is another work”."
)


def found_in_task(workbench: Workbench, reference: str) -> FoundResult:
    """Return a result that this task found, or refuse."""
    found = result_of(workbench, reference)
    if found is None:
        raise RefusedError(NOT_ACCEPTED, NOT_FOUND)
    return found


def facts_of(found: FoundResult) -> dict[OriginField, tuple[Value, Origin]]:
    """Return the title, artist, and year of a match, from the source."""
    result = found.result
    values: dict[OriginField, Value | None] = {
        "title": result.title,
        "artist": result.artist,
        "year": result.year,
    }
    return {
        name: (value, found.origin_of(name))
        for name, value in values.items()
        if value is not None
    }


def considered_in(
    workbench: Workbench, given: Iterable[str], language: str
) -> tuple[tuple[Candidate, ...], str]:
    """Return the results that the Curator considered, each given as its reference with
    why it is another work, in the language in which it writes. Those that name none are
    left out, and the other text tells that."""
    results, unread = [], 0
    for text in given:
        # The reason can name another result.
        found = result_of(workbench, text.partition(":")[0]) or result_of(
            workbench, text
        )
        if found is None:
            unread += 1
            continue
        why = plain(text[:MAX_ACCEPTED].partition(found.reference)[2])
        why = fitted(why.lstrip(" :–—-])"), MAX_REASON)
        results.append(candidate(found, in_language(why, language)))
    if not unread:
        return tuple(results), ""
    names, them = ("names", "it") if unread == 1 else ("name", "them")
    return tuple(results), LEFT_OUT.format(number=unread, names=names, them=them)


def candidate(found: FoundResult, why: Reason | None = None) -> Candidate:
    """Return a result as the catalog keeps it, with why it is not the same work."""
    result = found.result
    artist = artist_told(found, is_certain=True)

    def worth_keeping(texts: Mapping[str, str], name: OriginField) -> dict[str, str]:
        told_anyway = language_told(found.origin_of(name), NOT_KNOWN)
        return {} if texts.keys() == {told_anyway} else dict(texts)

    return Candidate(
        source_id=found.source.id,
        source=found.source.name,
        title=result.title,
        artist=result.artist,
        year=result.year,
        style=result.style,
        description=result.description,
        tags=result.tags,
        picture=result.picture,
        link=result.link,
        why=why or {},
        details_id=result.details_id,
        picture_not_shared=result.picture_not_shared,
        titles=worth_keeping(titles_of(found), "title"),
        descriptions=worth_keeping(descriptions_of(found), "description"),
        artist_names=worth_keeping(artist.names, "artist") if artist else {},
        artist_id=result.artist_id,
    )
