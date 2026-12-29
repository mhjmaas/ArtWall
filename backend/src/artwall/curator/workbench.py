"""What the Curator's tools read from, and what one task keeps while it runs."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_reasons import curators_words
from artwall.catalog.for_curator.known_details import files_told_by
from artwall.catalog.store import Catalog
from artwall.catalog.translating.names.named import ProposedKey
from artwall.core.codes import ToldCode
from artwall.curator.log import Entry
from artwall.curator.situations import Advice, Situation
from artwall.curator.source_order import SourceOrder, SwitchedOn
from artwall.curator.steps import Step
from artwall.curator.unanswered import Unanswered
from artwall.curator.web_task import WebTask
from artwall.languages.offered import ENGLISH
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.results.recent import RecentResults
from artwall.lookup.sources.source import WIKIART_ID, WIKIPEDIA_ID
from artwall.lookup.sources.store import SourceStore
from artwall.lookup.web.search import WebSearch
from artwall.thumbnails.store import ThumbnailStore

SECONDS_TO_DECIDE = 150.0
"""What is left of a task for the model, to look at the closest and to save."""
REQUESTS_TO_DECIDE = 6
"""How many requests to the model are left for that. A task that runs out of them saves
nothing, not even what it saved before."""


@dataclass(frozen=True)
class Library:
    """Everything the tools read. They change nothing."""

    open_catalog: Callable[[], Catalog]
    """Returns the catalog as it is now. A trial reads a copy, which is another one
    after the user changed something."""
    thumbnails: ThumbnailStore
    sources: SourceStore
    courtesy: Courtesy
    recent: RecentResults
    web: WebSearch

    @property
    def catalog(self) -> Catalog:
        """The catalog to read from. Ask the library for it each time, and keep none:
        so nothing that the user hides meanwhile is told, also not in a trial."""
        return self.open_catalog()

    def in_use(self, *, without_wikiart: bool = False) -> SwitchedOn:
        """Return the sources that are on, with WikiArt and Wikipedia by themselves, or
        without WikiArt while its hour is spent. Raises UnreadableSourcesError."""
        on = {source.id: source for source in self.sources.list() if source.enabled}
        wikiart, wikipedia = on.pop(WIKIART_ID, None), on.pop(WIKIPEDIA_ID, None)
        if without_wikiart:
            wikiart = None
        return SwitchedOn(list(on.values()), wikiart, wikipedia)


@dataclass(frozen=True)
class Doing:
    """What a task does right now, before it is a step that was taken."""

    # A code, such as searching-source with the source and the words.
    told: ToldCode
    # How far it is, for what is counted, such as pictures that are compared.
    done: int | None = None
    of: int | None = None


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
    # The steps so far.
    steps: list[Step] = field(default_factory=list)
    # The full record of the task, for the Curator's log.
    entries: list[Entry] = field(default_factory=list)
    # The language in which the Curator writes in this task.
    language: str = ENGLISH
    # The work of art that the task is about, by ID, if it is about one.
    artwork_id: str | None = None
    # What the task tells its model to do in the situations that tools name.
    advice: Advice | None = None
    # The references of the results that this task found.
    references: set[str] = field(default_factory=set)
    # The works of art that the task has seen, by ID, with their folders.
    seen: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # What it told the model of the art: works, by ID with the files that their details
    # came from, and folders.
    told_works: dict[str, set[str]] = field(default_factory=dict)
    told_folders: set[str] = field(default_factory=set)
    # The names of artists that it told as those of the art, by the work without which
    # they were looked for.
    told_artists: dict[str, set[str]] = field(default_factory=dict)
    # The artists, styles, tags, and collections that it told by themselves, by the IDs
    # of their entries.
    told_entries: set[int] = field(default_factory=set)
    # What it proposed for the lists and nobody added yet, with the words that tell it.
    told_proposed: dict[ProposedKey, frozenset[str]] = field(default_factory=dict)
    # Its own words from before that it told, about each work.
    told_words: dict[str, set[str]] = field(default_factory=dict)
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
    # The articles of Wikipedia that it read, by their references, with the reference of
    # the result that each is about.
    articles: dict[str, str] = field(default_factory=dict)
    # Which sources it asked, as far as that decides which it may ask next.
    order: SourceOrder = field(default_factory=SourceOrder)
    # What sources did not answer for now.
    unanswered: Unanswered = field(default_factory=Unanswered)
    # Its hour is spent, so the task goes on as if WikiArt were off.
    without_wikiart: bool = False
    # Nothing more can come of it, so the model is not asked again.
    is_over: bool = False
    # The pictures in which Artwall recognized a work of the user, by the ID of that
    # work and the address of the picture, with how close they are. A comparison stops
    # at one for the model to look, and goes on past it when it is asked again.
    recognized: dict[tuple[str, str], float] = field(default_factory=dict)
    # Those whose details it compared with the work, recognized or not, in that form.
    compared: set[tuple[str, str]] = field(default_factory=set)
    # What it found and read on the web.
    web: WebTask = field(default_factory=WebTask)
    _tools_running: int = 0

    def tells_of(self, records: Iterable[ArtworkRecord], *, with_notes: bool) -> None:
        """Note that the model is to hear of these works, as the Curator knows them, and
        whether also of what the Curator wrote about them: its notes and reasons."""
        for record in records:
            files = self.told_works.setdefault(record.id, set())
            files |= files_told_by(record)
            if with_notes and (words := curators_words(record)):
                self.told_words[record.id] = words

    def tells_of_entries(self, entry_ids: Iterable[int]) -> None:
        """Note that the model is to hear of these artists, styles, tags, or
        collections by themselves, whatever works have them."""
        self.told_entries.update(entry_ids)

    def tells_of_proposed(self, told: Mapping[ProposedKey, frozenset[str]]) -> None:
        """Note that the model is to hear of what the Curator proposed for the lists,
        with the words that it hears of each."""
        for key, words in told.items():
            self.told_proposed[key] = self.told_proposed.get(key, frozenset()) | words

    def tells_of_folders(self, folders: Iterable[str]) -> None:
        """Note that the model is to hear of these folders."""
        self.told_folders.update(folders)

    def in_use(self) -> SwitchedOn:
        """Return the sources that the task can ask. Raises UnreadableSourcesError."""
        return self.library.in_use(without_wikiart=self.without_wikiart)

    def pictures_arrive(self, pictures: Collection[bytes]) -> None:
        """Note which pictures the model gets with its next request. Until then it
        cannot have compared them, and those of a program that failed never come."""
        self.looked_at |= {
            shown for shown, picture in self.showing.items() if picture in pictures
        }
        self.showing.clear()

    def next_in(self, situations: Sequence[Situation]) -> dict[str, str]:
        """Return the task's advice for some situations, as an answer carries it, or
        nothing without any."""
        if self.advice is None or not situations:
            return {}
        return {"next": " ".join(self.advice[one] for one in situations)}

    def seconds_left(self) -> float:
        """Return how long the task still has."""
        return self.ends_at - time.monotonic()

    def seconds_to_spare(self) -> float:
        """Return how long the task still has beside what the model needs to decide."""
        return max(0.0, self.seconds_left() - SECONDS_TO_DECIDE)

    def seconds_for(self, most: float, to_ask: int = 1) -> float:
        """Return how long the next of some requests to sources may take: at most its
        share of the time to spare, so that a slow source leaves time for the others."""
        return min(most, self.seconds_to_spare() / to_ask)

    def can_decide(self, requests: int) -> bool:
        """Tell whether the model, which was asked so many times, has room to look at
        what it is told and to save again."""
        has_requests = self.most_requests - requests >= REQUESTS_TO_DECIDE
        return has_requests and self.seconds_to_spare() > 0

    def tool_starts(self) -> None:
        """Note that a tool runs, or the gathering of a task, which does what several
        tools do. A program can run several at the same time."""
        self._tools_running += 1

    def tool_ends(self) -> None:
        """Note that a tool is done. After the last one, the model goes on."""
        self._tools_running -= 1
        if not self._tools_running and self.on_doing is not None:
            self.on_doing(None)

    def doing(
        self, told: ToldCode, done: int | None = None, of: int | None = None
    ) -> None:
        """Tell what a tool does now. Of several at once, the latest is shown."""
        if self.on_doing is not None:
            self.on_doing(Doing(told, done, of))

    def report(
        self, step: Step, seconds: float | None = None, answer: str = ""
    ) -> None:
        """Keep a step with what it answered, and tell whoever follows the task."""
        self.steps.append(step)
        self.entries.append(Entry(step.text, seconds, answer))
        if self.on_step is not None:
            self.on_step(step)
