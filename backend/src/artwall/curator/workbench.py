"""What the Curator's tools read from, and what one task keeps while it runs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from artwall.catalog.store import Catalog
from artwall.curator.log import Entry
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.etiquette import limits_of
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.source import WIKIART_ID
from artwall.lookup.store import SourceStore, UnreadableSourcesError
from artwall.thumbnails.store import ThumbnailStore


@dataclass(frozen=True)
class Library:
    """Everything the tools read. They change nothing."""

    catalog: Catalog
    thumbnails: ThumbnailStore
    sources: SourceStore
    courtesy: Courtesy
    recent: RecentResults

    def wikiart_per_hour(self) -> int | None:
        """Return how often WikiArt can be asked in an hour, or None when it is
        off."""
        try:
            wikiart = self.sources.get(WIKIART_ID)
        except UnreadableSourcesError:
            return None  # Searching the sources tells what is wrong.
        return limits_of(wikiart).per_hour if wikiart.enabled else None


@dataclass
class Workbench:
    """What the tools of one task get: the library, and the task's own record."""

    library: Library
    # Told of every step as it is taken.
    on_step: Callable[[str], None] | None = None
    # The steps so far, in plain words.
    steps: list[str] = field(default_factory=list)
    # The full record of the task, for the Curator's log.
    entries: list[Entry] = field(default_factory=list)
    # The references of the results that this task found.
    references: set[str] = field(default_factory=set)
    # The works of art that the task has seen, by ID, with their folders.
    seen: dict[str, str] = field(default_factory=dict)
    # The sources other than WikiArt were searched, or there are none.
    searched_others: bool = False
    # When WikiArt can be asked again, once this task could not ask it. The task
    # ends then, because it is to start over.
    waits_until: float | None = None

    def report(self, step: str, seconds: float | None = None, answer: str = "") -> None:
        """Keep a step with what it answered, and tell whoever follows the task."""
        self.steps.append(step)
        self.entries.append(Entry(step, seconds, answer))
        if self.on_step is not None:
            self.on_step(step)
