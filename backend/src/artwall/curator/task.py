"""What a task of the Curator is: a goal, the tools it may use, and its limits.

A new task, such as one in the user's own words, is a goal and a choice of tools,
with at most a tool of its own, and needs no change to the engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic_ai import Tool

from artwall.curator.log import Entry
from artwall.curator.workbench import Workbench

ToolName = Literal[
    "look_through_art_folders",
    "find_art",
    "read_artwork",
    "look_at_picture",
    "read_lists",
    "search_sources",
    "search_wikiart",
    "read_wikiart",
    "list_artist_works",
    "list_artist_works_in_wikiart",
    "look_at_found_picture",
    "read_wikipedia",
    "search_wikipedia",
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
    "search_wikiart": "search WikiArt",
    "read_wikiart": "look for a description in WikiArt",
    "list_artist_works": "list an artist’s works",
    "list_artist_works_in_wikiart": "list an artist’s works in WikiArt",
    "look_at_found_picture": "look at a found picture",
    "read_wikipedia": "read about a work in Wikipedia",
    "search_wikipedia": "search Wikipedia",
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
    # Why they do not, as a step in plain words, for the user to see.
    without_pictures: str = ""


PLAIN = Ways(code=False, pictures=False)


@dataclass(frozen=True)
class TaskLimits:
    """How far a task may go before it stops. #57's test decides the final values."""

    requests: int = 40
    seconds: float = 600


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
    # The artworks it is about, which keep the steps of their latest task.
    artwork_ids: tuple[str, ...] = ()


# The limit that stopped a task, and what else did.
Limit = Literal["requests", "time"]
Problem = Literal["misused tools", "unusable answers", "unreachable"]


@dataclass(frozen=True)
class TaskOutcome:
    """What came of a task."""

    output: str | None
    limits: TaskLimits
    # What was done, in plain words.
    steps: tuple[str, ...] = ()
    # The limit that stopped it, if one did.
    stopped: Limit | None = None
    # What else stopped it.
    problem: Problem | None = None
    # When WikiArt can be asked again, if it ended because WikiArt could not.
    waits_until: float | None = None
    # The full record, for the Curator's log.
    entries: tuple[Entry, ...] = ()

    @property
    def result(self) -> str:
        """What came of it, in plain words."""
        if self.waits_until is not None:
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
        return "Done"


def _duration(seconds: float) -> str:
    """Tell a time limit as people say it."""
    if seconds >= 60 and seconds % 60 == 0:
        minutes = int(seconds // 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    return f"{seconds:g} seconds"
