"""Comparing the user's picture with those of many works by an artist.

Fetching the pictures takes minutes for a well-known artist, because sources only
allow so many requests a minute. So the print of each picture is kept, a comparison
stops after a while, and the next one goes on where it stopped, also after a restart.
It can also stop as soon as one is so close that it is most likely the same work.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field

from fastapi.concurrency import run_in_threadpool

from artwall.lookup.by_artist.likeness import (
    VERY_CLOSE,
    closeness,
    is_print,
    print_of,
)
from artwall.lookup.client import SourceClient, SourceError
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.pace import Priority
from artwall.lookup.picture import UnusablePictureError
from artwall.lookup.search import SourceResult
from artwall.lookup.source import Source

FAILURES_AT_FIRST = 3
"""After so many without any picture, a source is taken to refuse them to Artwall."""
_WHO = Priority.CURATOR
_log = logging.getLogger(__name__)
_NO_PICTURE = b"no picture"
"""Kept in place of a print, for what turned out to be none."""


@dataclass(frozen=True)
class Close:
    """A work that was compared."""

    number: int
    """Its place among the works, from 0."""
    closeness: float
    """Up to 1, for the same picture."""


@dataclass(frozen=True)
class Compared:
    """What came of comparing."""

    closest: tuple[Close, ...]
    """All the works that were compared, the closest first."""
    without_picture: int
    unusable: int
    """How many pictures could not be had, or could not be read."""
    left: int
    """How many there was no time for, or that were not needed any more."""
    very_close: tuple[int, ...] = ()
    """The works for which it stopped, before it compared the rest."""


OnCompared = Callable[[int, int], None]
"""Told how many pictures are done, and of how many."""


@dataclass
class _Comparison:
    """What is known of the pictures so far."""

    own: bytes
    addresses: dict[int, str]
    passed: Collection[str] | None
    """The pictures that do not stop it, or None when none does."""
    on_compared: OnCompared
    scores: dict[int, float] = field(default_factory=dict)
    failed: set[int] = field(default_factory=set)
    """What could not be had, or turned out to be no picture."""
    very_close: list[int] = field(default_factory=list)

    def score(self, made: bytes) -> float | None:
        """Return how close a print is, or None when it is none."""
        return None if made == _NO_PICTURE else closeness(self.own, made)

    def add(self, number: int, score: float | None) -> None:
        """Keep how close a work is, and note when it is most likely the same."""
        if score is None:
            self.failed.add(number)
            return
        self.scores[number] = score
        if (
            self.passed is not None
            and score >= VERY_CLOSE
            and self.addresses[number] not in self.passed
        ):
            self.very_close.append(number)

    def tell(self) -> None:
        """Tell how far it is."""
        self.on_compared(len(self.scores) + len(self.failed), len(self.addresses))

    def closest(self) -> tuple[Close, ...]:
        """Return the works that were compared, the closest first."""
        compared = [Close(number, score) for number, score in self.scores.items()]
        return tuple(sorted(compared, key=lambda one: (-one.closeness, one.number)))


async def compare(
    picture: bytes,
    works: Sequence[tuple[Source, SourceResult]],
    courtesy: Courtesy,
    *,
    seconds: float,
    passed: Collection[str] | None = None,
    on_compared: OnCompared = lambda done, of: None,
) -> Compared:
    """Compare a picture with those of the works, for some seconds at most. Raises
    UnusablePictureError when the picture itself cannot be read.

    With passed, it stops as soon as a picture is very close, unless its address is
    among those, because whoever asks has looked at them already.
    """
    addresses = {
        number: result.picture
        for number, (_, result) in enumerate(works)
        if result.picture
    }
    own = await run_in_threadpool(print_of, picture)
    comparison = _Comparison(own, addresses, passed, on_compared)
    kept = await asyncio.to_thread(_kept, courtesy, addresses)
    scores = await asyncio.to_thread(lambda: list(map(comparison.score, kept.values())))
    for number, score in zip(kept, scores, strict=True):
        comparison.add(number, score)
    comparison.tell()
    missing: dict[str, tuple[Source, dict[int, str]]] = {}
    for number, address in addresses.items():
        if number not in kept:
            source = works[number][0]
            missing.setdefault(source.id, (source, {}))[1][number] = address
    giving = {works[number][0].id for number in kept}
    try:
        async with asyncio.timeout(seconds):
            await asyncio.gather(
                *(
                    _fetch(source, wanted, courtesy, comparison, source.id in giving)
                    for source, wanted in missing.values()
                )
            )
    except TimeoutError:
        pass  # What was fetched so far is kept, and the rest is left.
    unusable = len(comparison.failed)
    return Compared(
        comparison.closest(),
        without_picture=len(works) - len(addresses),
        unusable=unusable,
        left=len(addresses) - len(comparison.scores) - unusable,
        very_close=tuple(comparison.very_close),
    )


def _kept(courtesy: Courtesy, addresses: dict[int, str]) -> dict[int, bytes]:
    """Return the prints that were kept, by the number of the work."""
    found = {}
    for number, address in addresses.items():
        try:
            kept = courtesy.answers.get(address, "print")
        except OSError as error:
            _log.warning("A kept print could not be read: %s", error.strerror)
            continue  # It is fetched again.
        if kept is not None and _is_known(kept):
            found[number] = kept
    return found


async def _fetch(
    source: Source,
    wanted: dict[int, str],
    courtesy: Courtesy,
    comparison: _Comparison,
    gives: bool,
) -> None:
    """Add the prints of a source's pictures, one after the other, and what failed,
    until one of any source is very close.

    A source that refuses its pictures is not asked for all of them. One that gave a
    picture before does not, so there some may be missing in a row.
    """
    failed = comparison.failed
    async with SourceClient(source, courtesy, priority=_WHO) as client:
        for number, address in wanted.items():
            if comparison.very_close:
                return
            if not gives and len(failed & wanted.keys()) >= FAILURES_AT_FIRST:
                failed.add(number)
                continue
            try:
                made = await _print_at(client, courtesy, address)
            except SourceError:
                failed.add(number)
            else:
                score = await run_in_threadpool(comparison.score, made)
                comparison.add(number, score)
                gives = True
            comparison.tell()


async def _print_at(client: SourceClient, courtesy: Courtesy, address: str) -> bytes:
    """Return the print of the picture at an address, and keep it. Another task may
    have fetched it meanwhile. Raises SourceError."""
    async with courtesy.one_at_a_time(address):
        kept = await client.kept(address, "print")
        if kept is not None and _is_known(kept):
            return kept
        content = await client.fetch_picture(address)
        try:
            made = await run_in_threadpool(print_of, content)
        except UnusablePictureError:
            made = _NO_PICTURE
        await client.keep(address, "print", made)
    return made


def _is_known(kept: bytes) -> bool:
    return kept == _NO_PICTURE or is_print(kept)
