"""What the Curator's queue knows only while Artwall runs: the works that it is busy
with and did last, how fast it goes, and what it waits for."""

from __future__ import annotations

from collections import deque
from typing import Literal, NamedTuple

from artwall.catalog.store import Catalog
from artwall.catalog.translating.names.queue import TranslatingNames
from artwall.catalog.translating.queue import Translating
from artwall.curator.queue.blame import Blame
from artwall.curator.queue.finished import Finished
from artwall.curator.queue.model_wait import ModelWait
from artwall.curator.queue.pace import Pace
from artwall.curator.queue.wikiart_wait import WikiArtWait
from artwall.curator.queue.works import Busy, Works
from artwall.curator.wikiart_hour import WikiArtHour

FINISHED_SHOWN = 4

WaitsFor = Literal["no-model", "no-answer", "paused"]


class TranslatingState(NamedTuple):
    """Whether the Curator goes on with an order for translations, and how fast."""

    waits_for: WaitsFor | None
    """There is no model, it does not answer, or the user paused the queue."""
    seconds_a_work: float | None
    """Without a measurement, that is None."""


class Now:
    """One from the start of Artwall, or since it started over."""

    def __init__(
        self,
        wikiart: WikiArtHour | None,
        model_wait: ModelWait,
        blame: Blame,
    ) -> None:
        self.wikiart_wait = WikiArtWait(wikiart)
        self.model_wait = model_wait
        self.works = Works()
        self.busy: dict[str, Busy] = {}
        # The works and names that it translates. None for names, which are many at once,
        # and for a work that cannot be told about.
        self.translating: dict[Translating | TranslatingNames, Busy | None] = {}
        self.finished: deque[Finished] = deque(maxlen=FINISHED_SHOWN)
        self.pace = Pace()
        # Of works alone, because names go many at once.
        self.translating_pace = Pace()
        self.blame = blame
        # The language that the titles of those above are in.
        self._language: str | None = None

    def works_running(self) -> set[str]:
        """Return the IDs, from when they began, of the works that it curates or
        translates now, also when they wait for nothing any more."""
        translated = [one for one in self.translating if isinstance(one, Translating)]
        return {*self.busy, *(one.artwork_id for one in translated)}

    def seconds_to_translate(self) -> float | None:
        """Return how long translating a work takes, by the latest ones. Until it did
        any, that is a quarter of curating one. None without a measurement."""
        own = self.translating_pace.seconds_a_work()
        if own is not None:
            return own
        curating = self.pace.seconds_a_work()
        return None if curating is None else curating / 4

    def follow_language(self, catalog: Catalog) -> None:
        """Tell of the works by the titles and names that show, once Artwall is in
        another language."""
        before, self._language = self._language, catalog.lists.language()
        if before in (None, self._language):
            return
        translated = filter(None, tuple(self.translating.values()))
        for busy in (*self.busy.values(), *translated):
            if record := catalog.find(busy.artwork_id):
                busy.title, busy.artist = record.title, record.artist
                busy.title_language = record.title_language
        for place, one in enumerate(tuple(self.finished)):
            now = one.with_texts_of(catalog.find(one.record.id))
            if place < len(self.finished) and self.finished[place] is one:
                self.finished[place] = now
