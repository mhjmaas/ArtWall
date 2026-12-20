"""The results of recent searches, by references that a browser can hand back.

With one, Artwall knows that a picture's address and the origin of a value came from
a source, and not from whoever sends the request.
"""

from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass, replace

from artwall.artworks.origins import Origin
from artwall.lookup.search import SourceResult
from artwall.lookup.source import Source

# For as long as somebody may have the form open, and about 50 searches.
KEPT_SECONDS = 24 * 60 * 60
MAX_KEPT = 1_000


@dataclass(frozen=True)
class FoundResult:
    """A result with the source as it was then, without its key."""

    source: Source
    result: SourceResult
    found_at: float

    @property
    def origin(self) -> Origin:
        """The origin of a value that was taken from this result."""
        return Origin("source", self.source.name, self.result.link)


class RecentResults:
    """Remembers results for a while, in memory only."""

    def __init__(self) -> None:
        self._results: OrderedDict[str, FoundResult] = OrderedDict()
        self._lock = threading.Lock()

    def remember(self, source: Source, results: Iterable[SourceResult]) -> list[str]:
        """Return a new reference for each result, which nobody can guess."""
        without_key = replace(source, key=None)
        now = time.monotonic()
        found = {
            secrets.token_urlsafe(16): FoundResult(without_key, result, now)
            for result in results
        }
        with self._lock:
            self._results.update(found)
            while len(self._results) > MAX_KEPT:
                self._results.popitem(last=False)
        return list(found)

    def get(self, reference: str) -> FoundResult | None:
        """Return a result, unless it was never found or too long ago."""
        with self._lock:
            found = self._results.get(reference)
        if found is None or time.monotonic() - found.found_at > KEPT_SECONDS:
            return None
        return found
