"""New files that are not all there yet, such as while they are copied."""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Collection
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from artwall.art_root.scanner import ImageFile
from artwall.art_root.stored_records import is_settled
from artwall.artworks.record import ArtworkRecord

logger = logging.getLogger(__name__)

# A copy can stall, but a file that stays the same for this long is just damaged.
GIVE_UP_AFTER_SECONDS = 600.0
# Some programs first make a file as long as it will be, full of zeros. Decoding takes
# these for a picture, but a finished file of such a format never ends in so many.
_COMPRESSED = frozenset({"GIF", "JPEG", "PNG", "WEBP"})
_ZEROS = bytes(1024)


def _file_at(path: Path, relative_path: str) -> ImageFile | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return ImageFile(relative_path, stat.st_size, stat.st_mtime)


def _can_be_opened(path: Path) -> bool:
    try:
        with path.open("rb"):
            return True
    except OSError:
        return False


def _changed_lately(path: Path) -> bool:
    stat = path.stat()
    # Copying can keep the modified time of the original, but not this other one.
    return not is_settled(max(stat.st_mtime, stat.st_ctime), time.time())


def has_whole_picture(path: Path) -> bool:
    """Tell whether a picture can be read to its end, or is too large to try."""
    try:
        with Image.open(path) as image:
            # Reads all of a JPEG, but at an eighth of its size, which is faster.
            image.draft(None, (1, 1))
            image.load()
            compressed = image.format in _COMPRESSED
        return not (compressed and _ends_in_zeros(path))
    except Image.DecompressionBombError:
        return True  # Too large to look at, which copying longer does not change.
    except (OSError, EOFError, ValueError, SyntaxError, IndexError, KeyError):
        return False


def _ends_in_zeros(path: Path) -> bool:
    with path.open("rb") as file:
        file.seek(-min(len(_ZEROS), path.stat().st_size), os.SEEK_END)
        return file.read() == _ZEROS


@dataclass
class _Held:
    """An unfinished file as a scan found it, and as it was seen last."""

    path: Path
    file: ImageFile
    # Of what was read, or None when it could not be opened.
    sha256: str | None
    seen: ImageFile
    seen_since: float = field(default_factory=time.monotonic)
    # Whether it was told that the file, as it was seen last, needs a scan.
    told: bool = False
    given_up: bool = False


class UnfinishedFiles:
    """The files that scans leave out until they are finished, or given up on.

    Scans and the look at what became of the files run at the same time. Nothing reads
    the disk while it holds the lock, because a network share can hang, and the status
    of scans needs the lock too.
    """

    def __init__(self) -> None:
        self._held: dict[str, _Held] = {}
        self._lock = threading.Lock()

    def hold_if_unfinished(self, path: Path, record: ArtworkRecord) -> bool:
        """Hold a file that was just read if it is not finished, and tell whether it
        is held."""
        file = ImageFile.of_record(record)
        finished = _file_at(path, file.relative_path) == file and (
            not _changed_lately(path) or has_whole_picture(path)
        )
        if finished:
            self.forget(file.relative_path)
            return False
        return self._hold(path, file, record.sha256)

    def hold_unreadable(self, path: Path, file: ImageFile) -> None:
        """Hold a file that cannot be opened, such as while a program copies it."""
        self._hold(path, file, None)

    def _hold(self, path: Path, file: ImageFile, sha256: str | None) -> bool:
        with self._lock:
            held = self._held.get(file.relative_path)
            if held is not None and (held.file, held.sha256) == (file, sha256):
                return not held.given_up
            self._held[file.relative_path] = _Held(path, file, sha256, seen=file)
        logger.info("Leaving out %s until all of it is there", path)
        return True

    def forget(self, relative_path: str) -> None:
        """Stop holding a file that is finished, or as the catalog knows it."""
        with self._lock:
            self._held.pop(relative_path, None)

    def keep_only(self, relative_paths: Collection[str]) -> None:
        """Forget the files that a scan of all art did not come across."""
        with self._lock:
            for gone in self._held.keys() - relative_paths:
                del self._held[gone]

    def files(self) -> list[tuple[ImageFile, str]]:
        """Return the files that are left out as scans found them, with the hash of
        what was read."""
        with self._lock:
            return [
                (one.file, one.sha256 or "")
                for one in self._held.values()
                if not one.given_up
            ]

    def are_arriving(self, quiet_seconds: float) -> bool:
        """Tell whether any file changed since it was read, or was found just now."""
        now = time.monotonic()
        with self._lock:
            return any(
                one.seen != one.file or now - one.seen_since < quiet_seconds
                for one in self._held.values()
                if not one.given_up
            )

    def take_due(self, quiet_seconds: float) -> list[Path]:
        """Return the files that need a scan now, each once: those that changed and
        then stayed the same for a while, that can be opened again, that are gone, or
        that it gives up on."""
        with self._lock:
            held = [one for one in self._held.values() if not one.given_up]
        due = []
        for one in held:
            file = _file_at(one.path, one.file.relative_path)
            opens = one.sha256 is None and _can_be_opened(one.path)
            with self._lock:
                # A scan may have come to another conclusion meanwhile.
                if self._held.get(one.file.relative_path) is not one:
                    continue
                if self._is_due(one, file, opens, quiet_seconds):
                    due.append(one.path)
        return due

    def _is_due(
        self, held: _Held, file: ImageFile | None, opens: bool, quiet_seconds: float
    ) -> bool:
        if file is None:
            del self._held[held.file.relative_path]
            return True
        now = time.monotonic()
        if file != held.seen:
            held.seen, held.seen_since, held.told = file, now, False
            return False
        waited = now - held.seen_since
        if file == held.file and not opens:
            if waited < GIVE_UP_AFTER_SECONDS:
                return False
            logger.warning("%s seems to be damaged: it stays unfinished", held.path)
            held.given_up = True
            return True
        if held.told or waited < quiet_seconds:
            return False
        held.told = True
        return True
