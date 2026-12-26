"""The bounded store of rendered thumbnails on disk."""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

# Enough for both sizes of 100,000 works.
MAX_ENTRIES = 200_000
MAX_BYTES = 36_000_000_000
# A full store is emptied to this share of its caps, so that the next cleanup, which
# looks at every file, is thousands of new thumbnails away.
CLEANED_SHARE = 0.95
SUFFIX = ".webp"


@dataclass
class _KeyLock:
    lock: threading.Lock = field(default_factory=threading.Lock)
    users: int = 0


@dataclass(frozen=True)
class _StoredFile:
    name: str
    size: int
    last_used: int


class ThumbnailFiles:
    """Keep thumbnails on disk, each under a key that names the content it shows.

    The files themselves are the only record: cleanup counts them anew, so a crash
    or files deleted by hand correct themselves. Between cleanups two running totals
    guard the caps. A thumbnail that does not fit is not stored; cleanup then makes
    room in the background, and nothing that the wall asks for waits for it.
    """

    def __init__(self, directory: Path, live_keys: Callable[[], set[str]]) -> None:
        """Take what tells which keys belong to an artwork. Cleanup removes the rest."""
        self._directory = directory
        self._live_keys = live_keys
        # Guards the totals, the keys in use, and every change to the files. It is
        # held for one file at a time.
        self._guard = threading.Lock()
        self._keys_in_use: dict[str, _KeyLock] = {}
        self._counted = False
        self._entries = 0
        self._bytes = 0
        # The size of the largest thumbnail that did not fit since the last cleanup.
        self._room_wanted = 0
        # Whether the last thumbnail to store was refused, as by a read-only drive.
        self._refused = False
        self._cleanup_wanted = threading.Event()
        self._stopping = False
        self._cleaner = threading.Thread(
            target=self._clean_when_wanted,
            name="artwall-thumbnail-cleanup",
            daemon=True,
        )

    def start(self) -> None:
        """Start cleaning in the background, first of all now."""
        self.request_cleanup()
        self._cleaner.start()

    def close(self) -> None:
        """Stop cleaning; an interrupted cleanup starts over the next time."""
        self._stopping = True
        self._cleanup_wanted.set()
        self._cleaner.join(timeout=1)

    def request_cleanup(self) -> None:
        """Ask for a cleanup without waiting for it."""
        self._cleanup_wanted.set()

    @contextmanager
    def using(self, key: str) -> Iterator[None]:
        """Let one caller at a time work on a key, and keep cleanup away from it."""
        name = self._name(key)
        with self._guard:
            key_lock = self._keys_in_use.setdefault(name, _KeyLock())
            key_lock.users += 1
        try:
            with key_lock.lock:
                yield
        finally:
            with self._guard:
                key_lock.users -= 1
                if key_lock.users == 0:
                    del self._keys_in_use[name]

    def read(self, key: str) -> bytes | None:
        """Return a stored thumbnail and mark it as just used."""
        path = self._directory / self._name(key)
        try:
            content = path.read_bytes()
        except FileNotFoundError:
            return None
        except OSError:
            logger.warning("A thumbnail could not be read", exc_info=True)
            return None
        try:
            # Cleanup orders files by access time, which the system may not keep.
            os.utime(path, ns=(time.time_ns(), path.stat().st_mtime_ns))
        except OSError:
            logger.warning("A thumbnail could not be marked as used", exc_info=True)
        return content

    def peek(self, key: str) -> bytes | None:
        """Return a stored thumbnail without marking it as used, for work that goes
        through all of them."""
        try:
            return (self._directory / self._name(key)).read_bytes()
        except OSError:
            return None

    def save(self, key: str, content: bytes) -> None:
        """Store a thumbnail, unless it does not fit or the disk refuses it."""
        path = self._directory / self._name(key)
        unfinished = path.with_name(f".{path.name}")
        size = len(content)
        with self._guard:
            if not self._counted:
                # Right after startup nothing tells yet whether it fits.
                return
            if self._entries >= MAX_ENTRIES or self._bytes + size > MAX_BYTES:
                self._room_wanted = max(self._room_wanted, size)
                self.request_cleanup()
                return
            try:
                # Never the art root around them, which may be a drive that is gone.
                self._directory.parent.mkdir(exist_ok=True)
                self._directory.mkdir(exist_ok=True)
                unfinished.write_bytes(content)
                os.replace(unfinished, path)
            except OSError:
                if not self._refused:  # The wall asks for hundreds of them.
                    logger.warning("Thumbnails cannot be stored", exc_info=True)
                self._refused = True
                with suppress(OSError):  # Cleanup removes what stays behind.
                    unfinished.unlink()
                return
            self._refused = False
            # Replacing a damaged file counts it twice, until the next cleanup.
            self._entries += 1
            self._bytes += size

    @staticmethod
    def _name(key: str) -> str:
        return f"{key}{SUFFIX}"

    def _clean_when_wanted(self) -> None:
        while True:
            self._cleanup_wanted.wait()
            self._cleanup_wanted.clear()
            if self._stopping:
                return
            try:
                self._clean()
            except (OSError, sqlite3.Error):
                logger.exception("Thumbnail cleanup failed")

    def _clean(self) -> None:
        with self._guard:
            entries, stored_bytes = self._entries, self._bytes
            room, self._room_wanted = self._room_wanted, 0
        files = self._stored_files()
        with self._guard:
            self._counted = True
            # Thumbnails stored while counting may count twice. That errs on the safe
            # side, until the next cleanup.
            self._entries += len(files) - entries
            self._bytes += sum(file.size for file in files) - stored_bytes

        live = {self._name(key) for key in self._live_keys()}
        kept: list[_StoredFile] = []
        for file in files:
            # No artwork at all more likely means that the art root is not mounted
            # than that every thumbnail is obsolete.
            if file.name in live or (not live and not file.name.startswith(".")):
                kept.append(file)
            else:
                self._remove(file)

        if not room and self._within(MAX_ENTRIES, MAX_BYTES):
            return
        max_entries = min(int(MAX_ENTRIES * CLEANED_SHARE), MAX_ENTRIES - 1)
        max_bytes = min(int(MAX_BYTES * CLEANED_SHARE), MAX_BYTES - room)
        for file in sorted(kept, key=lambda file: file.last_used):
            if self._within(max_entries, max_bytes):
                return
            self._remove(file)

    def _within(self, max_entries: int, max_bytes: int) -> bool:
        with self._guard:
            return self._entries <= max_entries and self._bytes <= max_bytes

    def _remove(self, file: _StoredFile) -> None:
        """Remove a file, unless its key is in use or the app is closing."""
        with self._guard:
            if self._stopping or file.name in self._keys_in_use:
                return
            try:
                (self._directory / file.name).unlink(missing_ok=True)
            except OSError:
                logger.warning("A thumbnail could not be removed", exc_info=True)
                return
            self._entries -= 1
            self._bytes -= file.size

    def _stored_files(self) -> list[_StoredFile]:
        files: list[_StoredFile] = []
        if not self._directory.is_dir():
            return files
        with os.scandir(self._directory) as found:
            for entry in found:
                if not entry.name.endswith(SUFFIX) or entry.is_dir():
                    continue
                try:
                    status = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                files.append(
                    _StoredFile(entry.name, status.st_size, status.st_atime_ns)
                )
        return files
