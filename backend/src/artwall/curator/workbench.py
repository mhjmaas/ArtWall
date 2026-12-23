"""What the Curator's tools read from, and what one task keeps while it runs."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Collection
from dataclasses import dataclass, field

from artwall.catalog.store import Catalog
from artwall.curator.log import Entry
from artwall.curator.unanswered import Unanswered
from artwall.curator.web_task import WebTask
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.etiquette import limits_of
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.source import WIKIART_ID, WIKIPEDIA_ID
from artwall.lookup.store import SourceStore, UnreadableSourcesError
from artwall.lookup.web.search import WebSearch
from artwall.thumbnails.store import ThumbnailStore


@dataclass(frozen=True)
class Library:
    """Everything the tools read. They change nothing."""

    catalog: Catalog
    thumbnails: ThumbnailStore
    sources: SourceStore
    courtesy: Courtesy
    recent: RecentResults
    web: WebSearch

    def wikiart_per_hour(self) -> int | None:
        """Return how often WikiArt can be asked in an hour, or None when it is
        off."""
        try:
            wikiart = self.sources.get(WIKIART_ID)
        except UnreadableSourcesError:
            return None  # Searching the sources tells what is wrong.
        return limits_of(wikiart).per_hour if wikiart.enabled else None

    def uses_wikipedia(self) -> bool:
        """Tell whether Wikipedia is on."""
        try:
            return self.sources.get(WIKIPEDIA_ID).enabled
        except UnreadableSourcesError:
            return False  # Searching the sources tells what is wrong.


@dataclass(frozen=True)
class Doing:
    """What a task does right now, before it is a step that was taken."""

    # In plain words, such as "Searching Wikidata for “Die Welle”".
    text: str
    # How far it is, for what is counted, such as pictures that are compared.
    done: int | None = None
    of: int | None = None


@dataclass(frozen=True)
class Step:
    """What a task did, in plain words."""

    text: str
    # It did not work, so it is not shown as something that was done.
    failed: bool = False


OnStep = Callable[[Step], None]
OnDoing = Callable[[Doing | None], None]


@dataclass
class Workbench:
    """What the tools of one task get: the library, and the task's own record."""

    library: Library
    # Told of every step as it is taken.
    on_step: OnStep | None = None
    # Told of what it does now, and of None while the model decides what is next.
    on_doing: OnDoing | None = None
    # The steps so far, in plain words.
    steps: list[str] = field(default_factory=list)
    # The full record of the task, for the Curator's log.
    entries: list[Entry] = field(default_factory=list)
    # The works of art that the task is about, by ID, if it is about any.
    artwork_ids: tuple[str, ...] = ()
    # The references of the results that this task found.
    references: set[str] = field(default_factory=set)
    # The works of art that the task has seen, by ID, with their folders.
    seen: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # Whether pictures go to the model.
    sees_pictures: bool = False
    # The pictures that tools gave for the model, by the ID of the work of art or
    # the reference of the result, and those of them that it has seen.
    showing: dict[str, bytes] = field(default_factory=dict)
    looked_at: set[str] = field(default_factory=set)
    # When the task has to be done, by the monotonic clock.
    ends_at: float = math.inf
    # How many requests to the model it may take.
    most_requests: float = math.inf
    # The articles of Wikipedia and the descriptions of WikiArt that it read, by their
    # references, with the reference of the result that each is about.
    articles: dict[str, str] = field(default_factory=dict)
    # Those of WikiArt that may be about another work, until it saw their pictures.
    to_compare: set[str] = field(default_factory=set)
    # The sources other than WikiArt and Wikipedia were searched, or there are none.
    searched_others: bool = False
    # What they were searched for to compare with a work, by its ID, with the words as
    # title_search.words_key has them, and the works whose title Artwall searched itself.
    compared_words: set[tuple[str, str]] = field(default_factory=set)
    searched_titles: set[str] = field(default_factory=set)
    # The names that the sources were searched for, as artworks.search_text.name_key has
    # them, so that a spelling in another case is not searched again.
    searched_names: set[str] = field(default_factory=set)
    # Those among the words for which the search is over, in the same form.
    done_comparing: set[tuple[str, str]] = field(default_factory=set)
    # The works whose title it searched without its ending as well, and how many seconds
    # both searches took for each work.
    searched_shorter: set[str] = field(default_factory=set)
    title_seconds: dict[str, float] = field(default_factory=dict)
    # What sources did not answer for now.
    unanswered: Unanswered = field(default_factory=Unanswered)
    # WikiArt was searched as well.
    searched_wikiart: bool = False
    # The artists, by key, whose works those sources were asked for.
    listed_others: set[str] = field(default_factory=set)
    # When WikiArt can be asked again, once this task could not ask it. The task
    # ends then, because it is to start over.
    waits_until: float | None = None
    # The results in whose pictures Artwall recognized a work of the user, by the ID of
    # that work and the address of the picture. A comparison stops at one for the model
    # to look, and goes on past it when it is asked again.
    recognized: set[tuple[str, str]] = field(default_factory=set)
    # Those whose details it compared with the work, recognized or not, in the same form.
    compared: set[tuple[str, str]] = field(default_factory=set)
    # What it found and read on the web.
    web: WebTask = field(default_factory=WebTask)
    _tools_running: int = 0

    def pictures_arrive(self, pictures: Collection[bytes]) -> None:
        """Note which pictures the model gets with its next request. Until then it
        cannot have compared them, and those of a program that failed never come."""
        self.looked_at |= {
            shown for shown, picture in self.showing.items() if picture in pictures
        }
        self.showing.clear()

    def seconds_left(self) -> float:
        """Return how long the task still has."""
        return self.ends_at - time.monotonic()

    def tool_starts(self) -> None:
        """Note that a tool runs. A program can run several at the same time."""
        self._tools_running += 1

    def tool_ends(self) -> None:
        """Note that a tool is done. After the last one, the model goes on."""
        self._tools_running -= 1
        if not self._tools_running and self.on_doing is not None:
            self.on_doing(None)

    def doing(self, text: str, done: int | None = None, of: int | None = None) -> None:
        """Tell what a tool does now. Of several at once, the latest is shown."""
        if self.on_doing is not None:
            self.on_doing(Doing(text, done, of))

    def report(
        self, step: Step, seconds: float | None = None, answer: str = ""
    ) -> None:
        """Keep a step with what it answered, and tell whoever follows the task."""
        self.steps.append(step.text)
        self.entries.append(Entry(step.text, seconds, answer))
        if self.on_step is not None:
            self.on_step(step)
