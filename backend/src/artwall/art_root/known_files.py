"""Telling whether changed files differ from what a scan read of them."""

from __future__ import annotations

import sqlite3
from bisect import bisect_left
from collections.abc import Callable, Iterable
from pathlib import Path

from artwall.art_root.scanner import (
    ImageFile,
    file_sha256,
    find_images,
    normalized_relative_path,
)
from artwall.artworks.record import ArtworkRecord


class KnownFiles:
    """The image files that a scan read, or that the catalog was made from.

    Watchers also report changes that a scan has seen already: macOS delivers what
    was written just before the watcher started, and one copy gives several events.
    A scan takes minutes, so only what really differs is worth another one.
    """

    def __init__(self, files: Iterable[tuple[ImageFile, str]]) -> None:
        """Take every file with the hash of its content."""
        self._files = sorted(files)

    @classmethod
    def of_records(cls, records: Iterable[ArtworkRecord]) -> KnownFiles:
        """Take the files that a scan read."""
        return cls((ImageFile.of_record(record), record.sha256) for record in records)

    def with_read(self, files: Iterable[tuple[ImageFile, str]]) -> KnownFiles:
        """Return these files with others, with their hashes, in place of any at the
        same paths."""
        read = {file.relative_path: (file, sha256) for file, sha256 in files}
        others = (known for known in self._files if known[0].relative_path not in read)
        return KnownFiles([*others, *read.values()])

    def are(self, files: list[ImageFile]) -> bool:
        """Tell whether these sorted files are the known ones, without reading any."""
        return files == [file for file, _ in self._files]

    def still_match(self, changed: Iterable[Path], art_root: Path) -> bool:
        """Check the files and folders at these paths, and everything in them."""
        return all(self._still_matches(path, art_root) for path in changed)

    def _still_matches(self, path: Path, art_root: Path) -> bool:
        known = self._files_at(path, art_root)
        if sorted(find_images(path, art_root)) != [file for file, _ in known]:
            return False
        # A file that was written to may look the same from the outside.
        return not path.is_file() or all(
            file_sha256(path) == sha256 for _, sha256 in known
        )

    def _files_at(self, path: Path, art_root: Path) -> list[tuple[ImageFile, str]]:
        if path == art_root:
            return self._files
        relative_path = normalized_relative_path(path, art_root)
        return [
            *self._between(relative_path, f"{relative_path}\0"),
            # "0" comes right after "/".
            *self._between(f"{relative_path}/", f"{relative_path}0"),
        ]

    def _between(self, first: str, end: str) -> list[tuple[ImageFile, str]]:
        return self._files[
            bisect_left(self._files, ((first,),)) : bisect_left(self._files, ((end,),))
        ]


def files_differ(
    known: Callable[[], KnownFiles], changed: set[Path], art_root: Path
) -> bool:
    """Tell whether anything at the changed paths is not as it was known."""
    if not changed:
        return False
    try:
        return not known().still_match(changed, art_root)
    except (OSError, sqlite3.Error):  # Then a scan tells what is wrong.
        return True
