"""Who goes before whom: which details of an artwork stay when the Curator saves
others."""

from __future__ import annotations

from typing import Literal

from artwall.artworks.origins import FILE, Origin, OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import texts_of
from artwall.catalog.saving.choices import Choices, Part
from artwall.catalog.saving.texts import is_users_text

Curated = Literal["curated", "unable-to-match"]
# Why a field stays as it is: the Curator does not look at this part, the user filled
# it in or cleared it, it is a description from the file, only what is missing is
# filled in, or it came from a source and there is no new match.
WhyItStays = Literal["not-looked-at", "user", "file", "not-missing", "no-match"]


def is_users(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether the user filled in or cleared a field, in any language."""
    if name == "title" or name == "description":
        return is_users_text(record, name)
    origin = record.origins.fields.get(name)
    return origin is not None and origin.type == "user"


def _from_a_source(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether a value came from a source, also through the Curator, which
    only a new match replaces."""
    return is_a_source(record.origins.fields.get(name, FILE))


def is_a_source(origin: Origin) -> bool:
    return origin.type == "source" or (origin.type == "curator" and bool(origin.name))


def _missing(record: ArtworkRecord, name: OriginField) -> bool:
    if name == "title" or name == "description":
        return not any(one.text for one in texts_of(record, name).values())
    return getattr(record, name) in (None, "")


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
    from_file = not missing and record.origins.fields.get(name, FILE) == FILE
    if name == "description" and from_file:
        return "file"
    found_by_user = part in choices.keeps_found and _from_a_source(record, name)
    if (part not in choices.again or found_by_user) and not missing:
        return "not-missing"
    if status != "curated" and _from_a_source(record, name):
        return "no-match"
    return None
