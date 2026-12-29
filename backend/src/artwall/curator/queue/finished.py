"""The works that the Curator finished last, for its page."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from artwall.artworks.reasons import as_told
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import shown_of, texts_of
from artwall.core.codes import ToldCode, told
from artwall.curator.curating.work import Failure

# Why the Curator gave up on a work, below its notes.
GAVE_UP: dict[Failure, ToldCode] = {
    "time": told("gave-up-after-time"),
    "requests": told("gave-up-after-requests"),
    "answers": told("gave-up-after-answers"),
    "error": told("gave-up-after-errors"),
}


@dataclass(frozen=True)
class Finished:
    """A work that the Curator finished, as it was then."""

    record: ArtworkRecord
    # Why it gave up on curating it, if it did.
    gave_up: ToldCode | None = None
    is_translated: bool | None = None
    """Whether translating it worked, or None when it was curated."""

    def with_texts_of(self, now: ArtworkRecord | None) -> Finished:
        """Return the same with the title, names, and notes that it has now, as after a
        switch to another language. Nothing else that became of it since counts."""
        if now is None:
            return self
        return replace(
            self, record=replace(now, curation_status=self.record.curation_status)
        )


def finished_work(finished: Finished) -> dict[str, Any]:
    """Tell about a work that the Curator finished. Of one that it gave up on, that is
    why, and not the notes that stay from an earlier run."""
    record, gave_up = finished.record, finished.gave_up
    notes = shown_of("notes", texts_of(record, "notes"), record.shown_in)
    translated = {"is_translated": finished.is_translated}
    return {
        "id": record.id,
        "title": record.title,
        "title_language": record.title_language,
        "artist": record.artist,
        "style": record.style,
        "status": record.curation_status,
        "notes": None if gave_up else record.curators_notes,
        "notes_language": None if gave_up or notes is None else notes.language,
        "artwalls_notes": [gave_up]
        if gave_up
        else [as_told(one, record.shown_in) for one in record.artwalls_notes],
        **({} if finished.is_translated is None else translated),
    }
