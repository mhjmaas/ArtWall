"""Reading the sidecars of a scan, and only those that can have changed when their artwork
is known."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import NamedTuple

from artwall.art_root.metadata import read_sidecar
from artwall.art_root.settled import is_settled
from artwall.artworks.sidecar import Sidecar


class _Read(NamedTuple):
    size: int
    modified_at: float
    read_at: float
    sidecar: Sidecar


class SidecarReader:
    """Reads sidecars, and keeps what they told for the next scan.

    That is in memory only, so after a start every sidecar is read once."""

    def __init__(self) -> None:
        self._paths: Mapping[str, Path] = {}
        self._read: dict[Path, _Read] = {}
        self._in_this_scan: set[Path] = set()
        self.reused = False
        """Whether anything was taken from before the scan began."""

    def forget(self) -> None:
        """Read everything again, also what looks the same."""
        self._read.clear()

    def begin(self, paths: Mapping[str, Path]) -> None:
        """Take where the sidecars of a scan are, by the paths of their pictures in the
        art root, and forget the others."""
        self._paths = paths
        there = set(paths.values())
        self._read = {path: one for path, one in self._read.items() if path in there}
        self._in_this_scan.clear()
        self.reused = False

    def of_new(self, pictures: Iterable[str]) -> list[Sidecar]:
        """Return the sidecars of new artwork by the paths of its files, and report what
        is wrong with them."""
        return self._sidecars_of(pictures, logging.WARNING, may_reuse=False)

    def of_known(self, pictures: Iterable[str]) -> list[Sidecar]:
        """Return the sidecars of artwork that the catalog has. What is wrong with one
        was reported when the art was new."""
        return self._sidecars_of(pictures, logging.DEBUG, may_reuse=True)

    def _sidecars_of(
        self, pictures: Iterable[str], log_level: int, *, may_reuse: bool
    ) -> list[Sidecar]:
        # Each once, because two pictures can have the same name before the ending.
        paths = dict.fromkeys(self._paths.get(picture) for picture in pictures)
        found = (self._one(path, log_level, may_reuse) for path in paths if path)
        return [one for one in found if one is not None]

    def _one(self, path: Path, log_level: int, may_reuse: bool) -> Sidecar | None:
        known = self._read.get(path) if may_reuse else None
        # Another picture with the same name before the ending has it too.
        if known is not None and path in self._in_this_scan:
            return known.sidecar
        read_at = time.time()
        try:
            # First, so that a file that changes while it is read is read again.
            stat = path.stat()
        except OSError:
            return read_sidecar(path, log_level)
        if (
            known is not None
            and (known.size, known.modified_at) == (stat.st_size, stat.st_mtime)
            and is_settled(known.modified_at, known.read_at)
        ):
            self.reused = True
            return known.sidecar
        sidecar = read_sidecar(path, log_level)
        if sidecar is None:
            self._read.pop(path, None)
        else:
            self._read[path] = _Read(stat.st_size, stat.st_mtime, read_at, sidecar)
            self._in_this_scan.add(path)
        return sidecar
