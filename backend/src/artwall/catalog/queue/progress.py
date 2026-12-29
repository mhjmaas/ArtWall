"""How far the Curator's queue is, as counted in the catalog."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection
from dataclasses import dataclass, field
from typing import get_args

from artwall.artworks.record import CurationStatus
from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.queue.following import NOTHING, Following, read_following
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.translating.names_queue import count_names
from artwall.catalog.translating.queue import count_waiting


@dataclass(frozen=True)
class QueueProgress:
    """The works of art by curation status, and what the queue holds."""

    started: bool
    paused: bool
    # Works of art by status.
    counts: dict[CurationStatus, int] = field(default_factory=dict)
    # Art that is not curated and waits for nothing: all of it before the first
    # run, and later what the user can still add.
    more: int = 0
    # Works that wait for the Curator to translate them, or that it translates now. They
    # keep their status, so they are in no other number.
    to_translate: int = 0
    # The names of artists and lists that wait for that, or that it translates now.
    names_to_translate: int = 0
    # What is told of that beside curating.
    following: Following = NOTHING

    @property
    def waiting(self) -> int:
        return self.counts.get("waiting", 0)

    @property
    def of(self) -> int:
        """The works of art that the Curator looked at or is to look at."""
        return sum(self.counts.values()) - self.counts.get("not-curated", 0)

    @property
    def done(self) -> int:
        return self.of - self.waiting


def read_progress(
    connection: sqlite3.Connection,
    hidden: SnapshotCache[HiddenNames],
    leave_out: Collection[str] = (),
) -> QueueProgress:
    """Count the art by status, in one pass, and read how the queue runs, while some of
    the works wait for something else."""
    counts: dict[CurationStatus, int] = dict.fromkeys(get_args(CurationStatus), 0)
    for status, count in connection.execute(
        "SELECT curation_status, count(*) FROM artworks WHERE kind = 'art'"
        " GROUP BY curation_status"
    ):
        counts[status] = count
    started, paused = connection.execute(
        "SELECT started, paused FROM curator_run"
    ).fetchone()
    return QueueProgress(
        started=bool(started),
        paused=bool(paused),
        counts=counts,
        more=counts["not-curated"],
        to_translate=count_waiting(connection),
        names_to_translate=count_names(connection),
        following=read_following(connection, hidden, leave_out),
    )
