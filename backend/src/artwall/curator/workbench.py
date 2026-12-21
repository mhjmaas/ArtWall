"""What the Curator's tools read from, and what one task keeps while it runs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from artwall.catalog.store import Catalog
from artwall.curator.log import Entry
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.recent_results import RecentResults
from artwall.lookup.store import SourceStore
from artwall.thumbnails.store import ThumbnailStore


@dataclass(frozen=True)
class Library:
    """Everything the tools read. They change nothing."""

    catalog: Catalog
    thumbnails: ThumbnailStore
    sources: SourceStore
    courtesy: Courtesy
    recent: RecentResults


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

    def report(self, step: str, seconds: float | None = None, answer: str = "") -> None:
        """Keep a step with what it answered, and tell whoever follows the task."""
        self.steps.append(step)
        self.entries.append(Entry(step, seconds, answer))
        if self.on_step is not None:
            self.on_step(step)
