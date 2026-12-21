"""What the Curator found for an artwork, and saving it without changing what a user
filled in, cleared, or removed."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from artwall.artworks.origins import FILE, Origin, OriginField, Origins
from artwall.artworks.record import ArtworkRecord, Candidate
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName

Curated = Literal["curated", "unable-to-match"]
Value = str | int
CURATOR = Origin("curator")


@dataclass(frozen=True)
class Suggested:
    """A new style, tag, or collection that the Curator suggests for a work."""

    list_name: ListName
    name: str
    # What belongs there, in a sentence.
    description: str


class NotArtError(ValueError):
    """Only art is curated."""


@dataclass(frozen=True)
class Curation:
    """What the Curator saves for one artwork."""

    status: Curated
    # Plain text, which the Curator's tool has checked.
    notes: str
    # New values with their origins.
    fields: Mapping[OriginField, tuple[Value, Origin]] = field(default_factory=dict)
    tags: Mapping[str, Origin] = field(default_factory=dict)
    collections: Mapping[str, Origin] = field(default_factory=dict)
    # The results that it considered, without a match.
    candidates: tuple[Candidate, ...] = ()
    # The result that it found the same work, which only a report shows.
    match: Candidate | None = None
    # New entries for the lists.
    suggestions: tuple[Suggested, ...] = ()


def _users_value(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether the user filled in or cleared a field."""
    origin = record.origins.fields.get(name)
    return origin is not None and origin.type == "user"


def _kept(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether a field stays: the user's, or a description from the file,
    which is never rewritten."""
    from_file = (
        getattr(record, name) is not None
        and record.origins.fields.get(name, FILE) == FILE
    )
    return _users_value(record, name) or (name == "description" and from_file)


def _added(
    names: tuple[str, ...],
    origins: Mapping[str, Origin],
    removed: tuple[str, ...],
    new: Mapping[str, Origin],
) -> tuple[tuple[str, ...], dict[str, Origin]]:
    """Add new names to tags or collections, but none that a user removed."""
    keys = {name_key(name) for name in (*names, *removed)}
    added = {name: origin for name, origin in new.items() if name_key(name) not in keys}
    return (*names, *added), {**origins, **added}


def _with_new_values(
    record: ArtworkRecord,
    fields: Mapping[OriginField, tuple[Value, Origin]],
    tags: Mapping[str, Origin],
    collections: Mapping[str, Origin],
) -> ArtworkRecord:
    """Return the artwork with new values and names, but for the user's."""
    values = {
        name: value for name, (value, _) in fields.items() if not _kept(record, name)
    }
    origins = record.origins
    new_tags, tag_origins = _added(record.tags, origins.tags, record.removed_tags, tags)
    new_collections, collection_origins = _added(
        record.collections,
        origins.collections,
        record.removed_collections,
        collections,
    )
    return replace(
        record,
        **values,
        tags=new_tags,
        collections=new_collections,
        origins=Origins(
            fields={**origins.fields, **{name: fields[name][1] for name in values}},
            tags=tag_origins,
            collections=collection_origins,
        ),
    )


def apply_curation(record: ArtworkRecord, curation: Curation) -> ArtworkRecord:
    """Return the artwork with what the Curator found, but for the user's values."""
    if record.kind != "art":
        raise NotArtError(record.id)
    return replace(
        _with_new_values(record, curation.fields, curation.tags, curation.collections),
        curation_status=curation.status,
        curators_notes=curation.notes,
        curator_candidates=curation.candidates,
    )


def with_suggested(
    record: ArtworkRecord, list_name: ListName, name: str
) -> ArtworkRecord:
    """Return the artwork with an entry that the Curator suggested for it, once the
    user added it to the lists: a style where it has none, and a tag or collection
    unless the user removed it. The user's values stay, as always."""
    if list_name == "style":
        if record.style is not None:
            return record
        return _with_new_values(record, {"style": (name, CURATOR)}, {}, {})
    new = {name: CURATOR}
    if list_name == "tag":
        return _with_new_values(record, {}, new, {})
    return _with_new_values(record, {}, {}, new)
