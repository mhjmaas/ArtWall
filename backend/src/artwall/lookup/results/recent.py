"""The results of recent searches, by references that a browser can hand back.

With one, Artwall knows that a picture's address and the origin of a value came from
a source, and not from whoever sends the request.
"""

from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace

from artwall.artworks.origins import Origin, OriginField
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import Source

# For as long as somebody may have the form open, and for the lists of an artist's
# works, of up to 2,000 each, of several tasks at the same time.
KEPT_SECONDS = 24 * 60 * 60
MAX_KEPT = 10_000


@dataclass(frozen=True)
class FoundResult:
    """A result with the source as it was then, without its keys."""

    reference: str
    source: Source
    result: SourceResult
    found_at: float
    origins: Mapping[OriginField, Origin] = field(default_factory=dict)
    """The origins of the values that did not come from the source itself, such as a
    year that another website told."""
    picture_from: str = ""
    """The name of whoever has the picture, when that is not the source."""

    @property
    def origin(self) -> Origin:
        """The origin of a value that was taken from this result."""
        return Origin("source", self.source.name, self.result.link)

    def origin_of(self, name: OriginField) -> Origin:
        """The origin of one of its values."""
        return self.origins.get(name, self.origin)

    @property
    def picture_source(self) -> str:
        """The name of whoever has the picture."""
        return self.picture_from or self.source.name


class RecentResults:
    """Remembers results for a while, in memory only."""

    def __init__(self) -> None:
        self._results: OrderedDict[str, FoundResult] = OrderedDict()
        self._lock = threading.Lock()

    def remember(
        self,
        source: Source,
        results: Iterable[SourceResult],
        *,
        origins: Mapping[OriginField, Origin] | None = None,
        picture_from: str = "",
    ) -> list[str]:
        """Return a new reference for each result, as found does."""
        found = self.found(source, results, origins=origins, picture_from=picture_from)
        return [one.reference for one in found]

    def found(
        self,
        source: Source,
        results: Iterable[SourceResult],
        *,
        origins: Mapping[OriginField, Origin] | None = None,
        picture_from: str = "",
    ) -> list[FoundResult]:
        """Return the results, each with a new reference, which nobody can guess."""
        without_key = replace(source, key=None, codes=None)
        now = time.monotonic()
        references = [(secrets.token_urlsafe(16), result) for result in results]
        found = {
            reference: FoundResult(
                reference, without_key, result, now, origins or {}, picture_from
            )
            for reference, result in references
        }
        with self._lock:
            self._results.update(found)
            while len(self._results) > MAX_KEPT:
                self._results.popitem(last=False)
        return list(found.values())

    def complete(self, reference: str, result: SourceResult) -> None:
        """Put a result with more details in the place of the one that was found."""
        with self._lock:
            found = self._results.get(reference)
            if found is not None:
                self._results[reference] = replace(found, result=result)

    def get(self, reference: str) -> FoundResult | None:
        """Return a result, unless it was never found or too long ago."""
        with self._lock:
            found = self._results.get(reference)
        if found is None or time.monotonic() - found.found_at > KEPT_SECONDS:
            return None
        return found
