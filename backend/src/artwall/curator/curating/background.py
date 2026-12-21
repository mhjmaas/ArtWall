"""Curating one artwork now, in the background, while users follow how it goes.

Only one task runs for an artwork at a time. #58's queue runs the same task for the
whole collection.
"""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict, deque
from collections.abc import Callable
from typing import Any, Literal

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.curation import NotArtError
from artwall.core.status_feed import Status, StatusFeed
from artwall.curator.curating.task import curating_task
from artwall.curator.curating.tool import Saved
from artwall.curator.curator import Curator
from artwall.curator.exceptions import NoModelError
from artwall.curator.task import TaskOutcome

logger = logging.getLogger(__name__)

# The latest steps that users see.
STEPS_SHOWN = 4
# How many works that are done are still told about.
ENDED_KEPT = 50
NOTHING_CHANGED = "Nothing about this work changed."

Result = Literal["curated", "unable-to-match", "failed"]


class NoArtworkError(LookupError):
    """There is no such artwork."""


class AlreadyCuratingError(Exception):
    """The Curator is curating this artwork already."""


def _ended(result: Result, message: str) -> dict[str, str]:
    return {"result": result, "message": message}


class _Work:
    """How the Curator does with one artwork."""

    def __init__(self) -> None:
        self.running = True
        self.steps: deque[str] = deque(maxlen=STEPS_SHOWN)
        self.ended: dict[str, str] | None = None

    def status(self) -> dict[str, Any]:
        return {"running": self.running, "steps": list(self.steps), "ended": self.ended}


class Curating:
    """The works that the Curator curates now, and how those before it ended."""

    def __init__(self, curator: Curator, on_saved: Callable[[], None]) -> None:
        self._curator = curator
        self._catalog = curator.library.catalog
        self._on_saved = on_saved
        self._feed = StatusFeed()
        self._works: OrderedDict[str, _Work] = OrderedDict()
        self._running: set[asyncio.Task[None]] = set()

    def status(self) -> dict[str, Any]:
        """Return how it does with each work, by Artwork ID."""
        return {"works": {key: work.status() for key, work in self._works.items()}}

    def subscribe(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow the status from now on, until the callback is called."""
        return self._feed.subscribe(self.status())

    async def start(self, artwork_id: str) -> dict[str, Any]:
        """Start curating a work of art in the background."""
        record = await run_in_threadpool(self._catalog.find, artwork_id)
        if record is None:
            raise NoArtworkError(artwork_id)
        if record.kind != "art":
            raise NotArtError(artwork_id)
        if not await run_in_threadpool(self._curator.connected):
            raise NoModelError
        known = self._works.get(record.id)
        if known is not None and known.running:
            raise AlreadyCuratingError(record.id)
        self._works.pop(record.id, None)
        work = self._works[record.id] = _Work()
        while len(self._works) > ENDED_KEPT:
            self._works.popitem(last=False)
        running = asyncio.create_task(self._curate(record.id, work))
        self._running.add(running)
        running.add_done_callback(self._running.discard)
        self._send()
        return work.status()

    async def _curate(self, artwork_id: str, work: _Work) -> None:
        saved: Saved = {}

        def stepped(step: str) -> None:
            work.steps.append(step)
            self._send()

        try:
            outcome = await self._curator.run(
                curating_task((artwork_id,), saved), on_step=stepped
            )
            work.ended = await run_in_threadpool(self._save, artwork_id, saved, outcome)
        except asyncio.CancelledError:
            work.ended = _ended("failed", f"Stopped. {NOTHING_CHANGED}")
            raise
        except NoModelError:
            work.ended = _ended(
                "failed", f"The Curator has no model. {NOTHING_CHANGED}"
            )
        except Exception:  # It talks to a model and sources, which fail in many ways.
            logger.exception("Curating an artwork failed")
            work.ended = _ended("failed", f"Something went wrong. {NOTHING_CHANGED}")
        finally:
            work.running = False
            self._send()

    def _save(
        self, artwork_id: str, saved: Saved, outcome: TaskOutcome
    ) -> dict[str, str]:
        """Save what the Curator found, if the task ended well, and say how it did."""
        if outcome.result != "Done":
            return _ended("failed", f"{outcome.result}. {NOTHING_CHANGED}")
        curation = saved.get(artwork_id)
        if curation is None:
            return _ended(
                "failed", f"The Curator ended without saving details. {NOTHING_CHANGED}"
            )
        try:
            record = self._catalog.save_curation(artwork_id, curation)
        except NotArtError:
            return _ended("failed", f"This work is no longer art. {NOTHING_CHANGED}")
        if record is None:
            return _ended("failed", "This work is no longer in your art folder.")
        self._on_saved()
        if record.curation_status == "curated":
            return _ended("curated", "Curated.")
        return _ended("unable-to-match", "Unable to match. The notes say why.")

    def _send(self) -> None:
        self._feed.send(self.status())

    async def close(self) -> None:
        """Stop curating, and end the feed, as Artwall stops."""
        for running in tuple(self._running):
            running.cancel()
        await asyncio.gather(*self._running, return_exceptions=True)
        self._feed.send(None)
