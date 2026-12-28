"""Whether the Curator can ask WikiArt now, which answers only so often in an hour: for
a task before it starts, and for the works in the queue that wait."""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool

from artwall.curator.workbench import Library
from artwall.lookup.asking.etiquette import limits_of
from artwall.lookup.sources.source import Source
from artwall.lookup.sources.store import UnreadableSourcesError
from artwall.lookup.wikiart.client import WikiArtClient


class WikiArtHour:
    """What the Curator needs to know and do about the hour of WikiArt."""

    def __init__(self, library: Library) -> None:
        self._library = library

    def _wikiart(self) -> Source | None:
        try:
            return self._library.in_use().wikiart
        except UnreadableSourcesError:
            return None  # Searching the sources tells what is wrong.

    def per_hour(self) -> int | None:
        """Return how often WikiArt can be asked in an hour, or None when it is off."""
        wikiart = self._wikiart()
        return limits_of(wikiart).per_hour if wikiart else None

    def spent_until(self) -> float | None:
        """Return when WikiArt can be asked again, in seconds since 1970, or None when
        it can be asked now or is off."""
        per_hour = self.per_hour()
        if per_hour is None:
            return None
        courtesy = self._library.courtesy
        signed_in = courtesy.sessions.signed_in
        return courtesy.hours.spent_until(per_hour, signed_in=signed_in)

    async def try_again(self) -> bool:
        """Ask WikiArt whether it answers again, when it said that its limit is reached
        and nobody knows yet. Return whether it was asked."""
        courtesy = self._library.courtesy
        if not courtesy.hours.is_to_be_tried:
            return False
        wikiart = await run_in_threadpool(self._wikiart)
        if wikiart is None:
            return False
        async with WikiArtClient(wikiart, courtesy) as client:
            await client.try_again()
        return True
