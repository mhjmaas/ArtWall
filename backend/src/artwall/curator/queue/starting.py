"""Starting what the Curator's queue took: each work and each task with names."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from functools import partial

from artwall.catalog.queue.entries import Queued
from artwall.catalog.queue.taking import Taken
from artwall.catalog.store import Catalog
from artwall.catalog.translating.names_queue import TranslatingNames
from artwall.catalog.translating.queue import Translating
from artwall.core.busy_database import once_free
from artwall.curator.queue.curating import CuratingWorks
from artwall.curator.queue.now import Now
from artwall.curator.queue.translating import TranslatingWorks
from artwall.curator.queue.works import Busy


class StartingWorks:
    """Starts what was taken, all at the same time."""

    def __init__(
        self,
        catalog: Catalog,
        curating: CuratingWorks,
        translating: TranslatingWorks,
        spawn: Callable[[Awaitable[None]], None],
    ) -> None:
        self._catalog = catalog
        self._queue = catalog.queue
        self._curating = curating
        self._translating = translating
        self._spawn = spawn

    async def start(self, now: Now, taken: Sequence[Taken]) -> None:
        """Start each of these, or let all wait again when they cannot be read."""
        to_curate = [work for work in taken if isinstance(work, Queued)]
        # They are busy in the catalog from now on, so whatever happens, each is started
        # or let go.
        try:
            records = await once_free(
                lambda: [self._catalog.find(work.artwork_id) for work in to_curate]
            )
        except Exception:
            await once_free(lambda: self._queue.release_these(taken))
            raise
        # All at once, so that none starts after another found the model gone.
        for one in taken:
            if isinstance(one, Translating):
                now.translating.add(one)
                self._spawn(self._translating.translate(now, one))
            elif isinstance(one, TranslatingNames):
                now.translating.add(one)
                self._spawn(self._translating.translate_names(now, one))
        for work, record in zip(to_curate, records, strict=True):
            if record is None:
                self._spawn(once_free(partial(self._queue.leave, work.artwork_id)))
                continue
            busy = now.busy[work.artwork_id] = Busy(
                work.artwork_id, record.title, record.title_language, record.artist
            )
            now.pace.start(work.artwork_id)
            self._spawn(self._curating.curate(now, work, busy))
