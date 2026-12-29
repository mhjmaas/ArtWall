"""Telling how far the Curator's queue is: its state, the counts, the time left, and
the works that it curates or translates now and did last."""

from __future__ import annotations

from dataclasses import asdict, replace
from datetime import date
from typing import Any, Literal

from artwall.catalog.queue.following import Following, OrderNow, Task
from artwall.catalog.queue.progress import QueueProgress
from artwall.catalog.translating.untranslated import Untranslated
from artwall.curator.queue.finished import finished_work
from artwall.curator.queue.now import Now
from artwall.curator.queue.works import Busy
from artwall.curator.steps import as_shown

State = Literal[
    "no-model", "not-started", "working", "pausing", "paused", "lost", "done"
]
SHOWN_STATUSES = ("curated", "unable-to-match", "checked-by-you", "waiting")


def _is_over(progress: QueueProgress, now: Now) -> bool:
    """Tell whether the order of all that it translates is done: the last of it is kept
    then, and only not let go of yet."""
    ended = progress.following.ended
    return ended is not None and {one.language for one in now.translating} == {
        ended.language
    }


def _state(progress: QueueProgress, now: Now, *, has_model: bool) -> State:
    busy = bool(now.busy or (now.translating and not _is_over(progress, now)))
    if not has_model:
        return "no-model"
    if now.model_wait.lost:
        return "lost"
    if progress.paused:
        return "pausing" if busy else "paused"
    if busy or progress.waiting or progress.following.now:
        return "working"
    return "done" if progress.started else "not-started"


def _leading(progress: QueueProgress, now: Now, state: State) -> Following:
    """Return what is told of translating, as the page, the ledge, and the menu say
    it."""
    following = progress.following
    if following.now is not None:
        return following
    if now.translating and not progress.waiting and not _is_over(progress, now):
        [language, *_] = [one.language for one in now.translating]
        # Stopped, or taken out in another way, while it was busy with this.
        return replace(
            following, leads="translating", now=OrderNow(language, None, 0), ended=None
        )
    if state in ("done", "not-started"):
        return following
    # That it is paused, or has no answer, matters more than what it did last.
    return replace(following, leads="curating", ended=None)


def _busy_work(work: Busy) -> dict[str, Any]:
    return {
        "id": work.artwork_id,
        "title": work.title,
        "title_language": work.title_language,
        "artist": work.artist,
        "steps": [as_shown(step) for step in work.steps],
        "doing": None if work.doing is None else asdict(work.doing),
        "minutes": work.minutes(),
    }


def _busy_works(now: Now, leads: Task) -> list[dict[str, Any]]:
    """Return what it is busy with, first the works of what the page tells of first."""
    curated = [_busy_work(one) for one in now.busy.values()]
    translated = [
        {**_busy_work(one), "is_translation": True}
        for one in now.translating.values()
        if one is not None
    ]
    if leads == "translating":
        return translated + curated
    return curated + translated


def _translating(
    following: Following, seconds_a_work: float | None
) -> dict[str, Any] | None:
    """Tell how far translating is, or None while nothing waits for that."""
    now = following.now
    if now is None:
        return None
    order = now.order
    # Before its works have their turn, that time says too little.
    is_at_works = order is None or order.step == "works"
    return {
        "language": now.language,
        "step": "works" if order is None else order.step,
        # Without an order, only works wait for which a user asked on their pages, or
        # that got another match. Or nothing does, while it finishes what it was at when
        # all of it was stopped.
        "is_order": order is not None,
        "works": 0 if order is None else order.works,
        "done": 0 if order is None else order.done,
        "to_do": now.to_do,
        "failed": now.failed,
        "without_title": now.without_title,
        "names": 0 if order is None else order.names,
        "names_done": 0 if order is None else order.names_done,
        "seconds_left": round(seconds_a_work * now.to_do)
        if is_at_works and seconds_a_work is not None
        else None,
        "after_that": list(following.after_that),
    }


def _translated(following: Following) -> dict[str, Any] | None:
    """Tell of the order that the Curator did last, if that was no curating."""
    ended = following.ended
    if ended is None:
        return None
    seconds = None if ended.seconds is None else round(ended.seconds)
    return {**asdict(ended), "seconds": seconds}


def _untranslated(one: Untranslated) -> dict[str, Any]:
    """Tell how much did not work in a language."""
    return {
        "language": one.language,
        "works": len(one.works),
        "names": one.names,
        "unanswered": [
            {
                "source": silent.source,
                "works": len(silent.works),
                "titles": len(silent.titles),
            }
            for silent in one.unanswered
        ],
    }


def queue_status(
    progress: QueueProgress,
    *,
    has_model: bool,
    now: Now,
    web_spent_until: date | None,
) -> dict[str, Any]:
    """Tell how far the queue is, and what the Curator does now."""
    state = _state(progress, now, has_model=has_model)
    following = _leading(progress, now, state)
    each, retry_in = now.pace.seconds_a_work(), now.model_wait.seconds_left()
    left = None
    if state == "working" and each is not None:
        left = round(each * progress.waiting)
    return {
        "state": state,
        "leads": following.leads,
        "started": progress.started,
        "done": progress.done,
        "of": progress.of,
        "counts": {status: progress.counts.get(status, 0) for status in SHOWN_STATUSES},
        "more": progress.more,
        "seconds_a_work": None if each is None else round(each, 1),
        "seconds_left": left,
        "retry_in": round(retry_in)
        if state == "lost" and retry_in is not None
        else None,
        # The works that need WikiArt, until it can be asked again.
        "wikiart": now.wikiart_wait.status(),
        # When the web can be searched again, while the month's searches are used up.
        "web_spent_until": web_spent_until and web_spent_until.isoformat(),
        "translating": _translating(following, now.seconds_to_translate()),
        "translated": _translated(following),
        "untranslated": [_untranslated(one) for one in following.untranslated],
        "busy": _busy_works(now, following.leads),
        "finished": [finished_work(one) for one in now.finished],
    }
