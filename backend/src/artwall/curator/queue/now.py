"""What the Curator's queue knows only while Artwall runs: the works that it is busy
with and did last, how fast it goes, and what it waits for."""

from __future__ import annotations

from collections import deque

from artwall.catalog.store import Catalog
from artwall.catalog.translating.queue import Translating
from artwall.curator.queue.model_wait import ModelWait
from artwall.curator.queue.pace import Pace
from artwall.curator.queue.status import Finished
from artwall.curator.queue.wikiart_wait import WikiArtWait
from artwall.curator.queue.works import Busy, Works
from artwall.curator.wikiart_hour import WikiArtHour

FINISHED_SHOWN = 4


class Now:
    """One from the start of Artwall, or since it started over."""

    def __init__(self, wikiart: WikiArtHour | None, retry_seconds: float) -> None:
        self.wikiart_wait = WikiArtWait(wikiart)
        self.model_wait = ModelWait(retry_seconds)
        self.works = Works()
        self.busy: dict[str, Busy] = {}
        # The works that it translates, which its page does not tell of yet.
        self.translating: set[Translating] = set()
        self.finished: deque[Finished] = deque(maxlen=FINISHED_SHOWN)
        self.pace = Pace()
        # The language that the titles of those above are in.
        self._language: str | None = None

    def follow_language(self, catalog: Catalog) -> None:
        """Tell of the works by the titles and names that show, once Artwall is in
        another language."""
        before, self._language = self._language, catalog.lists.language()
        if before in (None, self._language):
            return
        for busy in tuple(self.busy.values()):
            if record := catalog.find(busy.artwork_id):
                busy.title, busy.artist = record.title, record.artist
                busy.title_language = record.title_language
        for place, one in enumerate(tuple(self.finished)):
            now = one.with_texts_of(catalog.find(one.record.id))
            if place < len(self.finished) and self.finished[place] is one:
                self.finished[place] = now
