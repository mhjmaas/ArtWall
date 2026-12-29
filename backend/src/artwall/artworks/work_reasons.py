"""The short reasons of the Curator that a work keeps: those in what Artwall tells below
the notes, and why each result that it considered is another work."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Literal, NamedTuple

from artwall.artworks.reasons import Reason, reason_in, with_reason
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import texts_of


class Where(NamedTuple):
    """Where a work keeps a reason."""

    kept_in: Literal["notes", "candidates"]
    number: int


def reasons_of(record: ArtworkRecord) -> dict[Where, Reason]:
    """Return the reasons that a user can read about a work, by where they are. The
    results that it considered only show without a match."""
    found = {
        Where("notes", number): reason
        for number, one in enumerate(record.artwalls_notes)
        if (reason := reason_in(one))
    }
    if record.curation_status == "unable-to-match":
        for number, one in enumerate(record.curator_candidates):
            if one.why:
                found[Where("candidates", number)] = one.why
    return found


def with_reason_at(
    record: ArtworkRecord, where: Where, reason: Reason
) -> ArtworkRecord:
    """Return a work with another reason in place of the one that it has there."""
    if where.kept_in == "notes":
        notes = list(record.artwalls_notes)
        notes[where.number] = with_reason(notes[where.number], reason)
        return replace(record, artwalls_notes=tuple(notes))
    candidates = list(record.curator_candidates)
    candidates[where.number] = replace(candidates[where.number], why=reason)
    return replace(record, curator_candidates=tuple(candidates))


def without_reasons(
    record: ArtworkRecord, is_left_out: Callable[[str], bool]
) -> ArtworkRecord:
    """Return a work without the reasons of which any words are left out."""
    for where, reason in reasons_of(record).items():
        if any(map(is_left_out, reason.values())):
            record = with_reason_at(record, where, {})
    return record


def curators_words(record: ArtworkRecord) -> set[str]:
    """Return all that the Curator told the user about a work, in every language: its
    notes and its reasons."""
    notes = {one.text for one in texts_of(record, "notes").values() if one.text}
    return notes.union(*(reason.values() for reason in reasons_of(record).values()))
