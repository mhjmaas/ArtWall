"""What the Curator does with each work: the busy works for its page, and each
work that a user follows, for the label of an artwork."""

from __future__ import annotations

import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from typing import Any, TypedDict

from artwall.core.codes import ToldCode
from artwall.curator.steps import Step
from artwall.curator.workbench import Doing

# The latest steps that users see.
STEPS_SHOWN = 4
# How many works that are done are still told about.
ENDED_KEPT = 50


@dataclass
class Busy:
    """A work that the Curator curates now."""

    artwork_id: str
    title: str
    title_language: str
    artist: str | None
    started: float = field(default_factory=time.monotonic)
    steps: deque[Step] = field(default_factory=lambda: deque(maxlen=STEPS_SHOWN))
    # None while the model decides what is next.
    doing: Doing | None = None
    is_curated: bool = False
    """What it found is kept, and only a text of the work is still translated, so it
    waits in the queue no more."""

    def minutes(self) -> int:
        """Return for how many whole minutes it is busy with the work."""
        return int((time.monotonic() - self.started) // 60)


class Ended(TypedDict):
    """How the Curator ended with a work, for its label."""

    result: str
    message: ToldCode


class Work:
    """How the Curator does with one artwork."""

    def __init__(self, waiting: bool) -> None:
        self.waiting = waiting
        self.running = not waiting
        self.steps: deque[ToldCode] = deque(maxlen=STEPS_SHOWN)
        self.ended: Ended | None = None

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "waiting": self.waiting,
            "steps": list(self.steps),
            "ended": self.ended,
        }


class Works:
    """The works that wait because a user asked, that run, or that ended lately."""

    def __init__(self) -> None:
        self._works: OrderedDict[str, Work] = OrderedDict()

    def new(self, artwork_id: str, *, waiting: bool) -> Work:
        """Follow a work from now on, in place of what it did before."""
        self._works.pop(artwork_id, None)
        work = self._works[artwork_id] = Work(waiting)
        while len(self._works) > ENDED_KEPT:
            self._works.popitem(last=False)
        return work

    def status(self) -> dict[str, Any]:
        """Return how it does with each work, by Artwork ID."""
        return {"works": {key: work.status() for key, work in self._works.items()}}
