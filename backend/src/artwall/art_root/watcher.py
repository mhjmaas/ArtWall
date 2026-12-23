"""Filesystem event filtering and observer lifecycle for artwork roots."""

from __future__ import annotations

import fcntl
import logging
import os
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from watchdog.events import (
    EVENT_TYPE_CREATED,
    EVENT_TYPE_DELETED,
    EVENT_TYPE_MODIFIED,
    EVENT_TYPE_MOVED,
    FileSystemEvent,
    FileSystemEventHandler,
)
from watchdog.observers import Observer
from watchdog.observers.api import BaseObserver

from artwall.art_root.scanner import has_image_name, is_skipped_directory

logger = logging.getLogger(__name__)

CONTENT_EVENT_TYPES = frozenset(
    {
        EVENT_TYPE_CREATED,
        EVENT_TYPE_DELETED,
        EVENT_TYPE_MODIFIED,
        EVENT_TYPE_MOVED,
    }
)


def _path_as_spelled(path: Path) -> Path:
    """Return a folder's path with the letters as the disk has them.

    macOS finds folders whatever the letter case or the form of accents, but its
    events have the path as it is on the disk.
    """
    if sys.platform != "darwin" or not path.exists():
        return path
    folder = os.open(path, os.O_RDONLY)
    try:
        spelled = fcntl.fcntl(folder, fcntl.F_GETPATH, bytes(1024))
    finally:
        os.close(folder)
    return Path(os.fsdecode(spelled.rstrip(b"\0")))


class ImageChangeHandler(FileSystemEventHandler):
    """Report the paths where supported images may have changed.

    A folder is reported without looking at what it holds or held. That a sidecar
    changed is reported apart, because it is no reason to scan.
    """

    def __init__(
        self,
        art_root: Path,
        on_change: Callable[[Path], None],
        on_sidecar: Callable[[], None],
    ) -> None:
        self.art_root = art_root
        self._spelled_root = _path_as_spelled(art_root)
        self.on_change = on_change
        self.on_sidecar = on_sidecar

    def on_any_event(self, event: FileSystemEvent) -> None:
        """Report the paths of an event that can matter to the catalog."""
        if event.event_type not in CONTENT_EVENT_TYPES:
            return
        # What changed in a folder has an event of its own.
        if event.is_directory and event.event_type == EVENT_TYPE_MODIFIED:
            return
        for raw_path in (event.src_path, event.dest_path):
            path = Path(os.fsdecode(raw_path))
            if not raw_path or not path.is_relative_to(self._spelled_root):
                continue
            relative = path.relative_to(self._spelled_root)
            folders = relative.parts if event.is_directory else relative.parts[:-1]
            if any(is_skipped_directory(name) for name in folders):
                continue
            if event.is_directory or has_image_name(relative):
                self.on_change(self.art_root / relative)
            elif relative.suffix == ".json" and not relative.name.startswith("."):
                self.on_sidecar()


class ArtRootWatcher:
    """Own a recursive observer and restart it when the art root changes."""

    def __init__(
        self,
        art_root: Path,
        on_change: Callable[[Path], None],
        on_sidecar: Callable[[], None],
    ) -> None:
        self.art_root = art_root.resolve()
        self.on_change = on_change
        self.on_sidecar = on_sidecar
        self.error: str | None = None
        self._observer: BaseObserver | None = None
        self._root_id: tuple[int, int] | None = None
        self._closed = False
        self._lock = threading.RLock()

    def _current_root_id(self) -> tuple[int, int] | None:
        try:
            stat = self.art_root.stat()
        except OSError:
            return None
        return stat.st_dev, stat.st_ino

    def _is_watching(self, root_id: tuple[int, int] | None) -> bool:
        observer = self._observer
        return (
            observer is not None
            and observer.is_alive()
            # They stop by themselves when the root is moved, even for a moment.
            and all(emitter.is_alive() for emitter in observer.emitters)
            and self._root_id == root_id
        )

    def start(self) -> bool:
        """Start observation unless it runs, and report whether it was started.

        Where every folder is watched by itself, as on Linux, this takes a while.
        """
        with self._lock:
            root_id = self._current_root_id()
            if self._closed or self._is_watching(root_id):
                return False
            self._stop_observer()
            observer = Observer()
            try:
                observer.schedule(
                    ImageChangeHandler(self.art_root, self.on_change, self.on_sidecar),
                    str(self.art_root),
                    recursive=True,
                )
                observer.start()
            except OSError as error:
                if self.error is None:
                    logger.warning("Cannot watch %s: %s", self.art_root, error)
                self.error = str(error)
                if observer.is_alive():
                    observer.stop()
                    observer.join(timeout=1)
                return False
            self._observer = observer
            self._root_id = root_id
            self.error = None
            return True

    def close(self) -> None:
        """Stop observation for good and release the observer thread."""
        with self._lock:
            self._closed = True
            self._stop_observer()

    def _stop_observer(self) -> None:
        observer = self._observer
        self._observer = None
        self._root_id = None
        if observer is not None:
            observer.stop()
            observer.join(timeout=1)
