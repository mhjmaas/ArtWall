"""What a task of the Curator is: a goal, the tools it may use, and its limits.

A new task, such as one in the user's own words, is a goal and a choice of tools,
with at most a tool of its own, and needs no change to the engine. What Artwall can find
out for it by itself, it gathers before the model is asked.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from pydantic_ai import Tool

from artwall.curator.log import Entry
from artwall.curator.situations import Advice
from artwall.curator.steps import Step
from artwall.curator.workbench import Workbench
from artwall.languages.offered import ENGLISH

ToolName = Literal[
    "look_through_art_folders",
    "find_art",
    "read_artwork",
    "look_at_picture",
    "read_lists",
    "search_sources",
    "list_artist_works",
    "find_description",
    "search_web",
    "read_web_page",
]

# What each tool is called in the log, as the Curator's tickets call it.
PLAIN_NAMES: dict[str, str] = {
    "look_through_art_folders": "look through the art folders",
    "find_art": "find art",
    "read_artwork": "read an artwork",
    "look_at_picture": "look at a picture",
    "read_lists": "read the lists",
    "search_sources": "search the sources",
    "list_artist_works": "list an artist’s works",
    "find_description": "find a description",
    "search_web": "search the web",
    "read_web_page": "read a page of the web",
    "name_web_work": "tell what a work from the web is",
}


@dataclass(frozen=True)
class Ways:
    """How the Curator works with its model, as its test found."""

    # The model writes one small program that calls several tools.
    code: bool
    # Pictures go to the model.
    pictures: bool
    # Why they do not, as a step for the user to see.
    without_pictures: Step | None = None


PLAIN = Ways(code=False, pictures=False)


@dataclass(frozen=True)
class TaskLimits:
    """How far a task may go before it stops. #57's test decides the final values."""

    requests: int = 40
    seconds: float = 600


@dataclass(frozen=True)
class Shown:
    """A picture that goes to the model with the request."""

    # Of what it is, in words for the model.
    of: str
    # A small JPEG copy, which is in the workbench's showing as well.
    picture: bytes


@dataclass(frozen=True)
class Evidence:
    """What Artwall gathered for a task, which the model gets after the request."""

    text: str
    pictures: tuple[Shown, ...] = ()


# Raises NoArtworkError when the work that the task is about is not there any more.
Gather = Callable[[Workbench], Awaitable[Evidence]]


@dataclass(frozen=True)
class Task:
    """A goal, the tools that the model may use for it, and its limits."""

    # What it is called in the log, when it is about no artwork.
    name: str
    # What the model is to reach, in the words of the task.
    goal: str
    # What it is asked this time.
    request: str
    tools: tuple[ToolName, ...]
    # A tool of the task's own, such as one that saves what it found. Made with
    # tools.answers.reported, so that it reports its steps as the others do.
    extra: tuple[Tool[Workbench], ...] = ()
    limits: TaskLimits = TaskLimits()
    # The language in which the Curator writes, as the goal says. A task keeps it to its
    # end, also when somebody switches Artwall meanwhile.
    language: str = ENGLISH
    # What gathers its evidence before the model is asked, within its time.
    gather: Gather | None = None
    # What it tells the model to do in the situations that tools name. Without it, the
    # tools answer with facts only.
    advice: Advice | None = None
    # WikiArt's hour is spent already, so that it goes on without it from the start.
    without_wikiart: bool = False
    # Tells whether it needs WikiArt after all, once it is done without it. Then it
    # waits until WikiArt can be asked, and starts over.
    needs_wikiart: Callable[[], bool] = lambda: False
    # Forgets what its own tools kept, for when the task has to start again.
    forget: Callable[[], None] = lambda: None
    # The artwork it is about, if it is about one, which keeps the steps of its latest
    # task.
    artwork_id: str | None = None


# The limit that stopped a task, and what else did.
Limit = Literal["requests", "time"]
Problem = Literal[
    "misused tools", "unusable answers", "unreachable", "gone", "hidden too often"
]


@dataclass(frozen=True)
class TaskOutcome:
    """What came of a task."""

    output: str | None
    limits: TaskLimits
    # What was done.
    steps: tuple[Step, ...] = ()
    # The limit that stopped it, if one did.
    stopped: Limit | None = None
    # What else stopped it.
    problem: Problem | None = None
    # It needs WikiArt, whose hour is spent, so nothing of it counts.
    waits: bool = False
    # The full record, for the Curator's log.
    entries: tuple[Entry, ...] = ()
    # The problem is that its server refused this very request, such as one that is too
    # long for the model. It answers others then.
    was_refused: bool = False

    @property
    def done(self) -> bool:
        """Whether the task came to its end, and nothing stopped it."""
        return not self.waits and self.stopped is None and self.problem is None

    @property
    def result(self) -> str:
        """What came of it, in plain words."""
        if self.waits:
            return "Waits until WikiArt can be asked again"
        if self.stopped == "requests":
            return f"Stopped after {self.limits.requests} requests to the model"
        if self.stopped == "time":
            return f"Stopped after {_duration(self.limits.seconds)}"
        if self.problem == "misused tools":
            return "Stopped: the model kept asking for what its tools cannot do"
        if self.problem == "unusable answers":
            return "Stopped: the model’s answers could not be used"
        if self.problem == "unreachable":
            return "Stopped: the model could not be reached"
        if self.problem == "gone":
            return "Stopped: the work is no longer among your art"
        if self.problem == "hidden too often":
            return "Stopped: your art or its folders changed again and again"
        return "Done"


def _duration(seconds: float) -> str:
    """Tell a time limit as people say it."""
    if seconds >= 60 and seconds % 60 == 0:
        minutes = int(seconds // 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    return f"{seconds:g} seconds"
