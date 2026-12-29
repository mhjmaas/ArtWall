"""Proposing the lists in the background, one proposal at a time, while users
follow how far it is."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Callable
from contextlib import suppress
from typing import Any, Literal, TypedDict

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.wall.sections import FolderSection
from artwall.core.codes import ToldCode, told
from artwall.core.status_feed import Status, StatusFeed
from artwall.curator.curator import Curator
from artwall.curator.exceptions import NoModelError
from artwall.curator.lists.coverage import coverage_of
from artwall.curator.lists.task import LIMITS, proposing_task
from artwall.curator.lists.tool import Accepted
from artwall.curator.steps import Step, as_shown
from artwall.curator.task import TaskLimits, TaskOutcome

logger = logging.getLogger(__name__)

# The latest steps that users see.
STEPS_SHOWN = 4

# How a proposal ended: with lists for the user to look through, with suggestions
# of what the lists lack, stopped by the user, or with nothing to show.
Result = Literal["proposal", "suggestions", "stopped", "nothing"]


class AlreadyProposingError(Exception):
    """The Curator is proposing the lists already."""


class Ended(TypedDict):
    """How a proposal ended, for the user."""

    result: Result
    message: ToldCode


def _without_lists(outcome: TaskOutcome) -> ToldCode:
    """Tell why a task has no lists to show. It is told in one code with that the lists
    of the user stay."""
    match outcome.stopped, outcome.problem:
        case "requests", _:
            return told("lists-stopped-by-requests", requests=outcome.limits.requests)
        case "time", _:
            return told("lists-stopped-by-time", seconds=outcome.limits.seconds)
        case _, "misused tools":
            return told("lists-tools-misused")
        case _, "unusable answers":
            return told("lists-answers-unusable")
        case _, "unreachable":
            return told("lists-model-unreachable")
        case _, "hidden too often":
            return told("lists-art-kept-changing")
        case None, None:
            return told("lists-none")
        case stopped:
            raise ValueError(f"Nothing is told about lists after {stopped}")


class ListProposing:
    """The Curator's proposal of the lists, while it is made and how it ended."""

    def __init__(self, curator: Curator, limits: TaskLimits = LIMITS) -> None:
        self._curator = curator
        self._lists = curator.library.catalog.lists
        # Of the coming proposals.
        self.limits = limits
        self._feed = StatusFeed()
        self._running: asyncio.Task[None] | None = None
        self._art: list[FolderSection] = []
        self._seen: dict[str, tuple[str, ...]] = {}
        self._steps: deque[Step] = deque(maxlen=STEPS_SHOWN)
        self._ended: Ended | None = None

    def status(self) -> dict[str, Any]:
        """Return how far it is: the folders and works of art that it looked at,
        its latest steps, and how the last proposal ended."""
        coverage = coverage_of(self._art, self._seen)
        return {
            "running": self._running is not None,
            "folders_seen": coverage.folders_seen,
            "folders": coverage.folders,
            "works_seen": coverage.works_seen,
            "percent": coverage.percent,
            "steps": [as_shown(step) for step in self._steps],
            "ended": self._ended,
        }

    def subscribe(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow the status from now on, until the callback is called."""
        return self._feed.subscribe(self.status())

    async def start(self) -> dict[str, Any]:
        """Start proposing in the background, unless it goes on already."""
        if not await run_in_threadpool(self._curator.connected):
            raise NoModelError
        if self._running is not None:
            raise AlreadyProposingError
        self._clear()
        self._running = asyncio.create_task(self._propose())
        self._send()
        return self.status()

    async def stop(self) -> dict[str, Any]:
        """Stop proposing. Nothing that it found so far is kept."""
        running = self._running
        if running is not None:
            running.cancel()
            with suppress(asyncio.CancelledError):
                await running
        return self.status()

    async def forget(self) -> None:
        """Stop proposing, and forget how the last proposal ended."""
        await self.stop()
        self._clear()
        self._send()

    def _clear(self) -> None:
        self._art, self._seen, self._ended = [], {}, None
        self._steps.clear()

    async def _propose(self) -> None:
        accepted = Accepted()
        try:
            self._art = await run_in_threadpool(
                self._curator.library.catalog.curators_art.folders
            )
            language = await run_in_threadpool(self._lists.language)
            before = await run_in_threadpool(self._lists.suggested_before, language)
            outcome = await self._curator.run(
                proposing_task(accepted, self.limits, language, before),
                on_step=self._stepped,
                seen=self._seen,
            )
            self._ended = await run_in_threadpool(self._hand_on, accepted, outcome)
        except asyncio.CancelledError:
            self._ended = Ended(result="stopped", message=told("lists-stopped"))
            raise
        except NoModelError:
            self._ended = Ended(result="nothing", message=told("lists-without-model"))
        except Exception:  # It runs for long, and fails in many ways.
            logger.exception("Proposing the lists failed")
            self._ended = Ended(result="nothing", message=told("lists-went-wrong"))
        finally:
            self._running = None
            self._send()

    def _hand_on(self, accepted: Accepted, outcome: TaskOutcome) -> Ended:
        """Keep what the Curator proposed for the user, and say how it ended."""
        if accepted.proposal is None:
            return Ended(result="nothing", message=_without_lists(outcome))
        suggested = self._lists.keep_proposal(accepted.proposal)
        if suggested is None:
            return Ended(result="proposal", message=told("lists-ready"))
        if not suggested:
            return Ended(result="suggestions", message=told("lists-nothing-new"))
        return Ended(
            result="suggestions", message=told("lists-additions", entries=suggested)
        )

    def _stepped(self, step: Step) -> None:
        self._steps.append(step)
        self._send()

    def _send(self) -> None:
        self._feed.send(self.status())

    async def close(self) -> None:
        """Stop proposing, and end the feed, as Artwall stops."""
        await self.stop()
        self._feed.send(None)
