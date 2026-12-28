"""Telling how far the Curator's queue is: its state, the counts, the time left, and
the works that it curates now and did last."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import date
from typing import Any, Literal

from artwall.artworks.reasons import as_told
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import shown_of, texts_of
from artwall.catalog.queue.progress import QueueProgress
from artwall.core.codes import ToldCode, told
from artwall.curator.curating.work import Failure
from artwall.curator.queue.works import Busy
from artwall.curator.steps import as_shown

# Why the Curator gave up on a work, below its notes.
GAVE_UP: dict[Failure, ToldCode] = {
    "time": told("gave-up-after-time"),
    "requests": told("gave-up-after-requests"),
    "answers": told("gave-up-after-answers"),
    "error": told("gave-up-after-errors"),
}

State = Literal[
    "no-model", "not-started", "working", "pausing", "paused", "lost", "done"
]
SHOWN_STATUSES = ("curated", "unable-to-match", "checked-by-you", "waiting")


def _state(
    progress: QueueProgress, *, has_model: bool, lost: bool, busy: bool
) -> State:
    if not has_model:
        return "no-model"
    if lost:
        return "lost"
    if progress.paused:
        return "pausing" if busy else "paused"
    if busy or progress.waiting:
        return "working"
    return "done" if progress.started else "not-started"


@dataclass(frozen=True)
class Finished:
    """A work that the Curator finished, as it was then."""

    record: ArtworkRecord
    # Why it gave up on it, if it did.
    gave_up: ToldCode | None

    def with_texts_of(self, now: ArtworkRecord | None) -> Finished:
        """Return the same with the title, names, and notes that it has now, as after a
        switch to another language. Nothing else that became of it since counts."""
        if now is None:
            return self
        return replace(
            self, record=replace(now, curation_status=self.record.curation_status)
        )


def _finished_work(
    finished: Finished,
) -> dict[str, Any]:
    """Tell about a work that the Curator finished. Of one that it gave up on, that is
    why, and not the notes that stay from an earlier run."""
    record, gave_up = finished.record, finished.gave_up
    notes = shown_of("notes", texts_of(record, "notes"), record.shown_in)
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
    }


def queue_status(
    progress: QueueProgress,
    *,
    has_model: bool,
    lost: bool,
    busy: list[Busy],
    finished: list[Finished],
    seconds_a_work: float | None,
    retry_in: float | None,
    wikiart: dict[str, Any] | None,
    web_spent_until: date | None,
) -> dict[str, Any]:
    """Tell how far the queue is, and what the Curator does now."""
    state = _state(progress, has_model=has_model, lost=lost, busy=bool(busy))
    left = None
    if state == "working" and seconds_a_work is not None:
        left = round(seconds_a_work * progress.waiting)
    return {
        "state": state,
        "started": progress.started,
        "done": progress.done,
        "of": progress.of,
        "counts": {status: progress.counts.get(status, 0) for status in SHOWN_STATUSES},
        "more": progress.more,
        "seconds_a_work": None if seconds_a_work is None else round(seconds_a_work, 1),
        "seconds_left": left,
        "retry_in": round(retry_in)
        if state == "lost" and retry_in is not None
        else None,
        # The works that need WikiArt, until it can be asked again.
        "wikiart": wikiart,
        # When the web can be searched again, while the month's searches are used up.
        "web_spent_until": web_spent_until and web_spent_until.isoformat(),
        "busy": [
            {
                "id": work.artwork_id,
                "title": work.title,
                "title_language": work.title_language,
                "artist": work.artist,
                "steps": [as_shown(step) for step in work.steps],
                "doing": None if work.doing is None else asdict(work.doing),
                "minutes": work.minutes(),
            }
            for work in busy
        ],
        "finished": [_finished_work(one) for one in finished],
    }
