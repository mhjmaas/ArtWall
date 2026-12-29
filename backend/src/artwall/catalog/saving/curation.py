"""What the Curator found for an artwork, and saving it without changing what a user
filled in, cleared, or removed."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import (
    CURATOR,
    FILE,
    Origin,
    OriginField,
    is_a_source,
)
from artwall.artworks.reasons import with_language
from artwall.artworks.record import ArtworkRecord, Candidate, CurationStatus
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.artworks.work_texts import values_of
from artwall.catalog.saving.choices import EVERYTHING, Choices
from artwall.catalog.saving.new_values import Value, with_new_values
from artwall.catalog.saving.settled import Settled, with_settled_titles
from artwall.catalog.saving.texts import TEXT_FIELDS, curated, with_notes
from artwall.catalog.saving.what_stays import Curated, why_it_stays
from artwall.core.codes import ToldCode
from artwall.languages.offered import ENGLISH
from artwall.languages.telling import written_in

# What a work keeps when a new run finds no match.
KEPT_STATUSES: tuple[CurationStatus, ...] = ("curated", "checked-by-you")


def without_a_match(earlier: CurationStatus) -> CurationStatus:
    """Return the status of a work for which a new run found no match: the match
    that it had, or that the user checked it, stays."""
    return earlier if earlier in KEPT_STATUSES else "unable-to-match"


# The keys of the names that the Curator may not use, by list.
SwitchedOff = Mapping[ListName, Collection[str]]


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
    # New values with their origins, as they are in the language that a source shows first.
    fields: Mapping[OriginField, tuple[Value, Origin]] = field(default_factory=dict)
    tags: Mapping[str, Origin] = field(default_factory=dict)
    collections: Mapping[str, Origin] = field(default_factory=dict)
    # No picture confirmed that the match is the same work.
    match_not_confirmed: bool = False
    # The results that it considered, without a match.
    candidates: tuple[Candidate, ...] = ()
    # The result that it found the same work, which only a report shows.
    match: Candidate | None = None
    # The titles of the match by language, with the one among the fields.
    titles: Mapping[str, str] = field(default_factory=dict)
    # What its source tells about the artist.
    artist: ToldArtist | None = None
    # The title and the artist's name in the languages for which the match has none.
    settled: Settled = field(default_factory=Settled)
    pages_read: tuple[str, ...] = ()  # In every language that they have.
    # New entries for the lists.
    suggestions: tuple[Suggested, ...] = ()
    # What Artwall tells below the notes.
    artwalls_notes: tuple[ToldCode, ...] = ()
    # The language in which the Curator was asked to write. A text that clearly tells
    # another one is kept as one in that.
    language: str = ENGLISH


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
        (name, value, origin)
        for name in {*TEXT_FIELDS, *record.origins.fields}
        for value, origin in values_of(record, name)
        if name not in saved and is_a_source(origin)
    ]
    if curation.match_not_confirmed:
        adds = any(is_a_source(origin) for _, origin in saved.values())
        return adds or not kept or record.match_not_confirmed
    # Two works can have the same title and artist, so each detail that stays has to be
    # from the confirmed match, or say the same as it.
    links = {(origin.name, origin.link) for _, origin in curation.fields.values()}
    says = {name: name_key(str(value)) for name, (value, _) in curation.fields.items()}
    return record.match_not_confirmed and not all(
        (origin.link and (origin.name, origin.link) in links)
        or says.get(name) == name_key(str(value))
        for name, value, origin in kept
    )


def fields_to_save(
    record: ArtworkRecord, curation: Curation, choices: Choices
) -> dict[OriginField, tuple[Value, Origin]]:
    """Return those of the new values that a work gets."""
    return {
        name: value
        for name, value in curation.fields.items()
        if why_it_stays(record, name, choices, curation.status) is None
    }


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
    fields = fields_to_save(record, curation, choices)
    tags = curation.tags if "tags" in choices.parts else {}
    collections = curation.collections if "collections" in choices.parts else {}
    status = _status(earlier or record.curation_status, curation, choices)
    kept = _without_the_curators(record, curation, choices, switched_off or {})
    description, _ = fields.get("description", ("", CURATOR))
    changed = with_new_values(
        curated(
            kept,
            fields,
            written_in(str(description), curation.language),
            curation.titles,
            asked=curation.language,
            pages=curation.pages_read,
        ),
        {name: one for name, one in fields.items() if name not in TEXT_FIELDS},
        tags,
        collections,
    )
    if "details" in choices.parts:
        changed = with_settled_titles(changed, curation.settled)
    return replace(
        with_notes(
            changed,
            curation.notes,
            written_in(curation.notes, curation.language),
            curation.language,
        ),
        curation_status=status,
        match_not_confirmed=_match_not_confirmed(record, curation, choices, fields),
        artwalls_notes=tuple(
            with_language(one, curation.language) for one in curation.artwalls_notes
        ),
        # A work that keeps its match did not consider those results.
        curator_candidates=curation.candidates
        if status == curation.status
        else record.curator_candidates,
    )
