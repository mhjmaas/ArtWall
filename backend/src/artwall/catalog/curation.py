"""What the Curator found for an artwork, and saving it without changing what a user
filled in, cleared, or removed."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from artwall.artworks.origins import FILE, Origin, OriginField, Origins
from artwall.artworks.record import ArtworkRecord, Candidate, CurationStatus
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.choices import EVERYTHING, Choices, Part

Curated = Literal["curated", "unable-to-match"]
# What a work keeps when a new run finds no match.
KEPT_STATUSES: tuple[CurationStatus, ...] = ("curated", "checked-by-you")


def without_a_match(earlier: CurationStatus) -> CurationStatus:
    """Return the status of a work for which a new run found no match: the match
    that it had, or that the user checked it, stays."""
    return earlier if earlier in KEPT_STATUSES else "unable-to-match"


# The keys of the names that the Curator may not use, by list.
SwitchedOff = Mapping[ListName, Collection[str]]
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


def _replaced(
    names: tuple[str, ...], origins: Mapping[str, Origin], switched_off: Collection[str]
) -> tuple[str, ...]:
    """Return the names but those that the Curator gave and may still use."""
    return tuple(
        name
        for name in names
        if origins.get(name, FILE).type != "curator" or name_key(name) in switched_off
    )


def _without_the_curators(
    record: ArtworkRecord,
    curation: Curation,
    choices: Choices,
    switched_off: SwitchedOff,
) -> ArtworkRecord:
    """Take off the tags and collections that the Curator gave before, where it
    does them all again and chose new ones. Names from files, sources, and the
    user stay, and so do those that the Curator may not use any more."""
    tags, collections = record.tags, record.collections
    origins = record.origins
    if "tags" in choices.again and curation.tags:
        tags = _replaced(tags, origins.tags, switched_off.get("tag", ()))
    if "collections" in choices.again and curation.collections:
        collections = _replaced(
            collections, origins.collections, switched_off.get("collection", ())
        )
    return replace(
        record,
        tags=tags,
        collections=collections,
        origins=replace(
            origins,
            tags={name: origins.tags[name] for name in tags if name in origins.tags},
            collections={
                name: origins.collections[name]
                for name in collections
                if name in origins.collections
            },
        ),
    )


def _from_a_source(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether a value came from a source, also through the Curator, which
    only a new match replaces."""
    origin = record.origins.fields.get(name, FILE)
    return origin.type == "source" or (origin.type == "curator" and bool(origin.name))


def _missing(record: ArtworkRecord, name: OriginField) -> bool:
    return getattr(record, name) in (None, "")


def _part_of(name: OriginField) -> Part:
    return "style" if name == "style" else "details"


def _status(
    earlier: CurationStatus, curation: Curation, choices: Choices
) -> CurationStatus:
    """Return the status after a run: a run that did not look the details up
    tells nothing about a match, and without a match, a work keeps the match that
    it had, or that the user checked it."""
    if "details" not in choices.parts:
        return earlier
    if curation.status == "unable-to-match":
        return without_a_match(earlier)
    return curation.status


def apply_curation(
    record: ArtworkRecord,
    curation: Curation,
    choices: Choices = EVERYTHING,
    earlier: CurationStatus | None = None,
    switched_off: SwitchedOff | None = None,
) -> ArtworkRecord:
    """Return the artwork with what the Curator found in the parts that it was to
    look at, but for the user's values.

    Earlier is the status that the work had before it waited in the queue, and
    switched_off the names of the entries that the Curator may not use, by list.
    """
    if record.kind != "art":
        raise NotArtError(record.id)
    fields = {
        name: value
        for name, value in curation.fields.items()
        if _part_of(name) in choices.parts
        and (_part_of(name) in choices.again or _missing(record, name))
        and (curation.status == "curated" or not _from_a_source(record, name))
    }
    tags = curation.tags if "tags" in choices.parts else {}
    collections = curation.collections if "collections" in choices.parts else {}
    status = _status(earlier or record.curation_status, curation, choices)
    kept = _without_the_curators(record, curation, choices, switched_off or {})
    return replace(
        _with_new_values(kept, fields, tags, collections),
        curation_status=status,
        curators_notes=curation.notes,
        # A work that keeps its match did not consider those results.
        curator_candidates=curation.candidates
        if status == curation.status
        else record.curator_candidates,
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
