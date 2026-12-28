"""Comparing the user's picture with those of many works by an artist.

Fetching the pictures takes minutes for a well-known artist, because sources only
allow so many requests a minute. So the print and the details of each picture are
kept, a comparison stops after a while, and the next one goes on where it stopped,
also after a restart. It can also stop as soon as it recognized the work.

A picture that is fetched has its details compared at once. Of those that were kept,
only the closest have: comparing details takes longer, and when there was no room to
keep them, their pictures have to be fetched again.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field

from fastapi.concurrency import run_in_threadpool

from artwall.lookup.asking.cache import Kind
from artwall.lookup.asking.client import SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.by_artist.details import (
    SAME_WORK,
    Details,
    details_from,
    details_of,
    shared_details,
)
from artwall.lookup.by_artist.likeness import closeness, is_print, print_of
from artwall.lookup.exceptions import SourceError
from artwall.lookup.results.picture import UnusablePictureError
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import Source

FAILURES_AT_FIRST = 3
"""After so many without any picture, a source is taken to refuse them to Artwall."""
CLOSEST_CHECKED = 50
"""Of how many pictures whose prints were kept the details are compared."""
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
    same: bool = False
    """Whether its details show that it is the same work."""
    checked: bool = False
    """Whether its details were compared at all. Without them, only its print was."""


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
    recognized: tuple[int, ...] = ()
    """The works for which it stopped, before it compared the rest."""


OnCompared = Callable[[int, int], None]
"""Told how many pictures are done, and of how many."""


@dataclass(frozen=True)
class _Look:
    """What is needed of a picture to compare it."""

    made: bytes
    """Its print, or that it is no picture."""
    details: Details | None = None
    """None when they were not kept, or when it is no picture."""

    @classmethod
    def at(cls, content: bytes) -> _Look:
        """Look at a picture. Raises UnusablePictureError."""
        return cls(print_of(content), details_of(content))


@dataclass
class _Comparison:
    """What is known of the pictures so far."""

    own: _Look
    addresses: dict[int, str]
    passed: Collection[str] | None
    """The pictures that do not stop it, or None when none does."""
    on_compared: OnCompared
    scores: dict[int, float] = field(default_factory=dict)
    same: set[int] = field(default_factory=set)
    checked: set[int] = field(default_factory=set)
    """Those whose details were compared."""
    failed: set[int] = field(default_factory=set)
    """What could not be had, or turned out to be no picture."""
    recognized: list[int] = field(default_factory=list)

    def score(self, look: _Look) -> tuple[float | None, bool | None]:
        """Return how close a picture is, or None when it is none, and whether its
        details are the same, or None when they are not known."""
        if look.made == _NO_PICTURE:
            return None, None
        return closeness(self.own.made, look.made), self.is_same(look.details)

    def is_same(self, details: Details | None) -> bool | None:
        """Tell whether these are the details of the same work, or return None when
        there are none to compare."""
        if details is None or self.own.details is None:
            return None
        return shared_details(self.own.details, details) >= SAME_WORK

    def add(self, number: int, score: float | None, same: bool | None = None) -> None:
        """Keep how close a work is, and note when it is the same, which is None when
        its details were not compared. One without a score failed, but stays as close
        as it was when its print had been kept."""
        if score is None:
            if number not in self.scores:
                self.failed.add(number)
            return
        self.scores[number] = score
        if same is not None:
            self.checked.add(number)
        if same:
            self.same.add(number)
            if self.passed is not None and self.addresses[number] not in self.passed:
                self.recognized.append(number)

    def tell(self) -> None:
        """Tell how far it is."""
        self.on_compared(len(self.scores) + len(self.failed), len(self.addresses))

    def closest(self) -> tuple[Close, ...]:
        """Return the works that were compared: the same work first, and then the
        closest."""
        compared = [
            Close(number, score, number in self.same, number in self.checked)
            for number, score in self.scores.items()
        ]
        return tuple(
            sorted(compared, key=lambda one: (not one.same, -one.closeness, one.number))
        )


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

    The pictures are fetched in the order of the works. With passed, it stops as soon
    as it recognized one, unless its address is among those, because whoever asks has
    looked at them already.
    """
    addresses = {
        number: result.picture
        for number, (_, result) in enumerate(works)
        if result.picture
    }
    own = await run_in_threadpool(_Look.at, picture)
    comparison = _Comparison(own, addresses, passed, on_compared)
    unchecked = await asyncio.to_thread(_compare_kept, comparison, courtesy)
    comparison.tell()
    missing: dict[str, tuple[Source, list[int]]] = {}
    known = comparison.scores.keys() | comparison.failed
    for number in [*unchecked, *(one for one in addresses if one not in known)]:
        source = works[number][0]
        missing.setdefault(source.id, (source, []))[1].append(number)
    giving = {works[number][0].id for number in known}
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
        recognized=tuple(comparison.recognized),
    )


def _compare_kept(comparison: _Comparison, courtesy: Courtesy) -> list[int]:
    """Add the pictures whose prints were kept. Return those that are so close that
    their details should be compared, but were not kept, the closest first."""
    for number, address in comparison.addresses.items():
        made = _kept(courtesy, address, "print")
        if made is not None and _is_known(made):
            score, _ = comparison.score(_Look(made))
            comparison.add(number, score)
    unchecked = []
    for close in comparison.closest()[:CLOSEST_CHECKED]:
        details = _kept_details(courtesy, comparison.addresses[close.number])
        if details is None:
            unchecked.append(close.number)
        else:
            same = comparison.is_same(details)
            comparison.add(close.number, close.closeness, same)
    return unchecked


def _kept(courtesy: Courtesy, address: str, kind: Kind) -> bytes | None:
    try:
        return courtesy.answers.get(address, kind)
    except OSError as error:
        _log.warning("What was kept of a picture could not be read: %s", error.strerror)
        return None  # It is fetched again.


def _kept_details(courtesy: Courtesy, address: str) -> Details | None:
    kept = _kept(courtesy, address, "details")
    return None if kept is None else details_from(kept)


async def _fetch(
    source: Source,
    wanted: list[int],
    courtesy: Courtesy,
    comparison: _Comparison,
    gives: bool,
) -> None:
    """Add the pictures of a source, one after the other, and what failed, until the
    work is recognized in any source.

    A source that refuses its pictures is not asked for all of them. One that gave a
    picture before does not, so there some may be missing in a row.
    """
    failed = comparison.failed
    async with SourceClient(source, courtesy, priority=_WHO) as client:
        for number in wanted:
            if comparison.recognized:
                return
            if not gives and len(failed.intersection(wanted)) >= FAILURES_AT_FIRST:
                failed.add(number)
                continue
            try:
                look = await _look_at(client, courtesy, comparison.addresses[number])
            except SourceError:
                comparison.add(number, None)
            else:
                score, same = await run_in_threadpool(comparison.score, look)
                comparison.add(number, score, same)
                gives = True
            comparison.tell()


async def _look_at(client: SourceClient, courtesy: Courtesy, address: str) -> _Look:
    """Return what is needed of the picture at an address, and keep it. Another task
    may have fetched it meanwhile. Raises SourceError."""
    async with courtesy.one_at_a_time(address):
        made = await client.kept(address, "print")
        if made == _NO_PICTURE:
            return _Look(made)
        if made is not None and is_print(made):
            details = await asyncio.to_thread(_kept_details, courtesy, address)
            if details is not None:
                return _Look(made, details)
        content = await client.fetch_picture(address)
        try:
            look = await run_in_threadpool(_Look.at, content)
        except UnusablePictureError:
            look = _Look(_NO_PICTURE)
        await client.keep(address, "print", look.made)
        if look.details is not None:
            await client.keep(address, "details", look.details.to_bytes())
    return look


def _is_known(kept: bytes) -> bool:
    return kept == _NO_PICTURE or is_print(kept)
