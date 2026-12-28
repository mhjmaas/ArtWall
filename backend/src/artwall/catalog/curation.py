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
from artwall.core.codes import ToldCode

Curated = Literal["curated", "unable-to-match"]
# Why a field stays as it is: the Curator does not look at this part, the user filled
# it in or cleared it, it is a description from the file, only what is missing is
# filled in, or it came from a source and there is no new match.
WhyItStays = Literal["not-looked-at", "user", "file", "not-missing", "no-match"]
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
    # No picture confirmed that the match is the same work.
    match_not_confirmed: bool = False
    # The results that it considered, without a match.
    candidates: tuple[Candidate, ...] = ()
    # The result that it found the same work, which only a report shows.
    match: Candidate | None = None
    # New entries for the lists.
    suggestions: tuple[Suggested, ...] = ()
    # What Artwall tells below the notes.
    artwalls_notes: tuple[ToldCode, ...] = ()


def _users_value(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether the user filled in or cleared a field."""
    origin = record.origins.fields.get(name)
    return origin is not None and origin.type == "user"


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
    """Return the artwork with new values, and with the new names that a user did
    not remove."""
    values = {name: value for name, (value, _) in fields.items()}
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
            fields={
                **origins.fields,
                **{name: origin for name, (_, origin) in fields.items()},
            },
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
    return _is_a_source(record.origins.fields.get(name, FILE))


def _is_a_source(origin: Origin) -> bool:
    return origin.type == "source" or (origin.type == "curator" and bool(origin.name))


def _missing(record: ArtworkRecord, name: OriginField) -> bool:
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
    if _users_value(record, name):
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


def _match_not_confirmed(
    record: ArtworkRecord,
    curation: Curation,
    choices: Choices,
    saved: Mapping[OriginField, tuple[Value, Origin]],
) -> bool:
    """Tell whether the match that the details come from is not confirmed after a run,
    given which new values it saves. That is an earlier match when the run found none,
    did not look for one, or only filled in what was missing."""
    if "details" not in choices.parts or curation.status != "curated":
        return record.match_not_confirmed
    kept = [
        (name, origin)
        for name, origin in record.origins.fields.items()
        if name not in saved and _is_a_source(origin)
    ]
    if curation.match_not_confirmed:
        adds = any(_is_a_source(origin) for _, origin in saved.values())
        return adds or not kept or record.match_not_confirmed
    # Two works can have the same title and artist, so each detail that stays has to be
    # from the confirmed match, or say the same as it.
    links = {(origin.name, origin.link) for _, origin in curation.fields.values()}
    says = {name: name_key(str(value)) for name, (value, _) in curation.fields.items()}
    return record.match_not_confirmed and not all(
        (origin.link and (origin.name, origin.link) in links)
        or says.get(name) == name_key(str(getattr(record, name)))
        for name, origin in kept
    )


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
        if why_it_stays(record, name, choices, curation.status) is None
    }
    tags = curation.tags if "tags" in choices.parts else {}
    collections = curation.collections if "collections" in choices.parts else {}
    status = _status(earlier or record.curation_status, curation, choices)
    kept = _without_the_curators(record, curation, choices, switched_off or {})
    return replace(
        _with_new_values(kept, fields, tags, collections),
        curation_status=status,
        match_not_confirmed=_match_not_confirmed(record, curation, choices, fields),
        curators_notes=curation.notes,
        artwalls_notes=curation.artwalls_notes,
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
        if record.style is not None or _users_value(record, "style"):
            return record
        return _with_new_values(record, {"style": (name, CURATOR)}, {}, {})
    new = {name: CURATOR}
    if list_name == "tag":
        return _with_new_values(record, {}, new, {})
    return _with_new_values(record, {}, {}, new)
