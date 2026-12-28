"""Answers of sources and small copies of their pictures, kept so that the same
question is not asked twice.

They are kept by address, in files of their own in the data directory, for 30 days
and up to 200 MB in all. The oldest go first, and before them the details of pictures,
which take the most room and only save fetching a picture again. An address never has
an API key here: the client puts {key} in its place.
"""

from __future__ import annotations

import hashlib
import os
import threading
import time
from pathlib import Path
from typing import Literal, get_args

KEPT_SECONDS = 30 * 24 * 60 * 60
MAX_BYTES = 200_000_000
_CLEARED_SHARE = 0.9
"""How much stays when there is too much, so that not every answer that is kept from
then on has to make room."""

Kind = Literal["json", "webp", "print", "details"]
"""An answer, a small picture, or one of the two that are needed to compare a
picture."""


class AnswerCache:
    """Keeps what sources answered. Safe to use from several threads."""

    def __init__(self, data_dir: Path) -> None:
        self._dir = data_dir / "source-answers"
        self._lock = threading.Lock()
        self._size: int | None = None
        """What the files take together, once it is known."""

    def get(self, address: str, kind: Kind) -> bytes | None:
        """Return what was kept for the address, unless it is too old."""
        path = self._path(address, kind)
        with self._lock:
            try:
                if time.time() - path.stat().st_mtime < KEPT_SECONDS:
                    return path.read_bytes()
                self._remove(path)
            except FileNotFoundError:
                pass
        return None

    def put(self, address: str, kind: Kind, content: bytes) -> None:
        """Keep what a source answered, and make room for it."""
        path = self._path(address, kind)
        new = path.with_name(f"{path.name}.new")
        with self._lock:
            self._dir.mkdir(parents=True, exist_ok=True)
            # One that replaces another counts twice until the next clearing out.
            size = self._measured()
            new.write_bytes(content)
            os.replace(new, path)
            self._size = size + len(content)
            if self._size > MAX_BYTES:
                self._clear_out()

    def _path(self, address: str, kind: Kind) -> Path:
        name = hashlib.sha256(address.encode()).hexdigest()
        return self._dir / f"{name}.{kind}"

    def _files(self) -> list[tuple[float, int, Path]]:
        """Return when each file was kept, its size, and where it is."""
        files = []
        paths = [
            path for kind in get_args(Kind) for path in self._dir.glob(f"*.{kind}")
        ]
        for path in paths:
            try:
                status = path.stat()
            except FileNotFoundError:
                continue
            files.append((status.st_mtime, status.st_size, path))
        return files

    def _measured(self) -> int:
        """Return the size of every file, and remove those that are too old."""
        if self._size is None:
            oldest = time.time() - KEPT_SECONDS
            self._size = 0
            for kept_at, size, path in self._files():
                if kept_at < oldest:
                    path.unlink(missing_ok=True)
                else:
                    self._size += size
        return self._size

    def _clear_out(self) -> None:
        """Remove the oldest until the rest fit easily, those with details first."""
        files = sorted(
            self._files(), key=lambda file: (file[2].suffix != ".details", file[0])
        )
        size = sum(file[1] for file in files)
        for _, file_size, path in files:
            if size <= MAX_BYTES * _CLEARED_SHARE:
                break
            path.unlink(missing_ok=True)
            size -= file_size
        self._size = size

    def _remove(self, path: Path) -> None:
        size = path.stat().st_size
        path.unlink(missing_ok=True)
        if self._size is not None:
            self._size -= size
