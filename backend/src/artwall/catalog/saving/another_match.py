"""Telling whether what the Curator found is about another match than what a work has."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping

from artwall.artworks.origins import Origin, OriginField, is_a_source
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import WORK_PARTS, texts_of, values_of
from artwall.languages.offered import OFFERED

_Work = tuple[str | None, str | None]
"""A work in a source: the name of that, and the link."""
_OF_THE_MATCH: tuple[OriginField, ...] = ("title", "artist")


def is_another_match(
    record: ArtworkRecord,
    found: Mapping[OriginField, tuple[str | int, Origin]],
    pages: Collection[str] = (),
) -> bool:
    """Tell whether what was found is about another match than what the work has.

    The title and the artist tell, because they come from the match itself. A year or a
    description can be from elsewhere, such as an article about both. While one of the
    two stays from an earlier match, the work still has that one. So it has when the
    page of its match is among those that were read of the new one: they are one work in
    two sources, such as a museum and Wikidata."""
    before: set[_Work] = set()
    for name in _OF_THE_MATCH:
        if has_a_users(record, name):
            continue
        given = _works_of(_current_origins(record, name))
        if given and name not in found:
            return False
        before |= given
    now = _works_of(found[name][1] for name in _OF_THE_MATCH if name in found)
    is_same_work = any(link in pages for _, link in before)
    return bool(now) and now.isdisjoint(before) and not is_same_work


def _current_origins(record: ArtworkRecord, name: OriginField) -> list[Origin]:
    """Return who gave what a work has of a detail, without what is outdated."""
    if name == "title":
        titles = texts_of(record, name).values()
        return [one.origin for one in titles if not one.outdated]
    return [origin for _, origin in values_of(record, name)]


def _works_of(origins: Iterable[Origin]) -> set[_Work]:
    """Return the works in sources that these origins name."""
    return {(one.name, one.link) for one in origins if is_a_source(one)}


def has_a_users(record: ArtworkRecord, name: OriginField) -> bool:
    return any(origin.type == "user" for _, origin in values_of(record, name))


def languages_made(record: ArtworkRecord) -> set[str]:
    """Return the languages in which a work has a text by the Curator or a user, also an
    outdated one. A title that a source or a file gave alone is no reason to have a work
    in a language: sources give those in every language that they have."""
    return {
        language
        for part in WORK_PARTS
        for language, one in texts_of(record, part).items()
        if one.text and one.origin.type in ("curator", "user")
    }.intersection(OFFERED)
