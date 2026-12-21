"""Comparing the user's picture with those of many works by an artist.

Fetching the pictures takes minutes for a well-known artist, because sources only
allow so many requests a minute. So the print of each picture is kept, a comparison
stops after a while, and the next one goes on where it stopped, also after a restart.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass

from fastapi.concurrency import run_in_threadpool

from artwall.lookup.by_artist.likeness import closeness, is_print, print_of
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
    """How many there was no time for."""


async def compare(
    picture: bytes,
    works: Sequence[tuple[Source, SourceResult]],
    courtesy: Courtesy,
    *,
    seconds: float,
) -> Compared:
    """Compare a picture with those of the works, for some seconds at most. Raises
    UnusablePictureError when the picture itself cannot be read."""
    own = await run_in_threadpool(print_of, picture)
    addresses = {
        number: result.picture
        for number, (_, result) in enumerate(works)
        if result.picture
    }
    prints = await asyncio.to_thread(_kept, courtesy, addresses)
    missing: dict[str, tuple[Source, dict[int, str]]] = {}
    for number, address in addresses.items():
        if number not in prints:
            source = works[number][0]
            missing.setdefault(source.id, (source, {}))[1][number] = address
    failed: set[int] = set()
    giving = {works[number][0].id for number in prints}
    try:
        async with asyncio.timeout(seconds):
            await asyncio.gather(
                *(
                    _fetch(
                        source,
                        wanted,
                        courtesy,
                        prints,
                        failed,
                        gives=source.id in giving,
                    )
                    for source, wanted in missing.values()
                )
            )
    except TimeoutError:
        pass  # What was fetched so far is kept, and the rest is left.
    closest = await run_in_threadpool(_closest, own, prints)
    unusable = len(failed) + sum(one == _NO_PICTURE for one in prints.values())
    return Compared(
        closest,
        without_picture=len(works) - len(addresses),
        unusable=unusable,
        left=len(addresses) - len(closest) - unusable,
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
    prints: dict[int, bytes],
    failed: set[int],
    *,
    gives: bool,
) -> None:
    """Add the prints of a source's pictures, one after the other, and what failed.

    A source that refuses its pictures is not asked for all of them. One that gave a
    picture before does not, so there some may be missing in a row.
    """
    async with SourceClient(source, courtesy, priority=_WHO) as client:
        for number, address in wanted.items():
            if not gives and len(failed & wanted.keys()) >= FAILURES_AT_FIRST:
                failed.add(number)
                continue
            try:
                prints[number] = await _print_at(client, courtesy, address)
            except SourceError:
                failed.add(number)
            else:
                gives = True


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


def _closest(own: bytes, prints: dict[int, bytes]) -> tuple[Close, ...]:
    compared = [
        Close(number, closeness(own, one))
        for number, one in prints.items()
        if one != _NO_PICTURE
    ]
    return tuple(sorted(compared, key=lambda one: (-one.closeness, one.number)))
