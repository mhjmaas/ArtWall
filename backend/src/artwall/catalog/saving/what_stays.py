"""Who goes before whom: which details of an artwork stay when the Curator saves
others."""

from __future__ import annotations

from typing import Literal

from artwall.artworks.origins import FILE, OriginField, is_a_source
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import values_of
from artwall.catalog.saving.choices import Choices, Part

Curated = Literal["curated", "unable-to-match"]
# Why a field stays as it is: the Curator does not look at this part, the user filled
# it in or cleared it, it is a description from the file, only what is missing is
# filled in, or it came from a source and there is no new match.
WhyItStays = Literal["not-looked-at", "user", "file", "not-missing", "no-match"]


def is_users(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether the user filled in or cleared a field, in any language."""
    return any(origin.type == "user" for _, origin in values_of(record, name))


def _from_a_source(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether a value came from a source, in any language and also through the
    Curator, which only a new match replaces."""
    return any(is_a_source(origin) for _, origin in values_of(record, name))


def _missing(record: ArtworkRecord, name: OriginField) -> bool:
    return all(value in (None, "") for value, _ in values_of(record, name))


def _part_of(name: OriginField) -> Part:
    return "style" if name == "style" else "details"


def why_it_stays(
    record: ArtworkRecord, name: OriginField, choices: Choices, status: Curated
) -> WhyItStays | None:
    """Tell why a new value for a field would not be saved, or None when it would:
    the one rule for what stays, by what the work has now, what the Curator was to
    look at, and whether it found a match."""
    part = _part_of(name)
    if part not in choices.parts:
        return "not-looked-at"
    if is_users(record, name):
        return "user"
    missing = _missing(record, name)
    from_file = any(value and one == FILE for value, one in values_of(record, name))
    if name == "description" and from_file:
        return "file"
    found_by_user = part in choices.keeps_found and _from_a_source(record, name)
    if (part not in choices.again or found_by_user) and not missing:
        return "not-missing"
    if status != "curated" and _from_a_source(record, name):
        return "no-match"
    return None
