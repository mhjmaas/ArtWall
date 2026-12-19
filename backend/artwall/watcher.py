"""Filesystem event filtering and observer lifecycle for artwork roots."""

from __future__ import annotations

import os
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

from artwall.scanner import SUPPORTED_EXTENSIONS, THUMBNAIL_DIRECTORIES

CONTENT_EVENT_TYPES = frozenset(
    {
        EVENT_TYPE_CREATED,
        EVENT_TYPE_DELETED,
        EVENT_TYPE_MODIFIED,
        EVENT_TYPE_MOVED,
    }
)
ROOT_CHANGE_EVENT_TYPES = frozenset({EVENT_TYPE_DELETED, EVENT_TYPE_MOVED})
DIRECTORY_CHANGE_EVENT_TYPES = frozenset(
    {EVENT_TYPE_CREATED, EVENT_TYPE_MOVED}
)


def _raise_walk_error(error: OSError) -> None:
    raise error


def _find_image_files(root: Path) -> set[Path]:
    """Return supported image files in root's subtree."""
    images: set[Path] = set()
    if not root.is_dir():
        return images
    for directory, dirnames, filenames in os.walk(
        root, onerror=_raise_walk_error
    ):
        current = Path(directory)
        dirnames[:] = [
            name
            for name in dirnames
            if not name.startswith(".")
            and name.casefold() not in THUMBNAIL_DIRECTORIES
            and not (current / name).is_symlink()
        ]
        for name in filenames:
            path = current / name
            if (
                not name.startswith(".")
                and path.suffix.casefold() in SUPPORTED_EXTENSIONS
                and not path.is_symlink()
            ):
                images.add(path)
    return images


class ImageChangeHandler(FileSystemEventHandler):
    """Translate relevant filesystem events into catalog-change notifications."""

    def __init__(self, art_root: Path, on_change: Callable[[], None]) -> None:
        self.art_root = art_root.resolve()
        self.on_change = on_change
        self._image_files = _find_image_files(self.art_root)

    def on_any_event(self, event: FileSystemEvent) -> None:
        """Notify only for relevant image or directory changes."""
        if event.event_type not in CONTENT_EVENT_TYPES:
            return
        if event.is_directory and event.event_type == EVENT_TYPE_MODIFIED:
            return
        paths = [event.src_path]
        destination = getattr(event, "dest_path", None)
        if destination is not None:
            paths.append(destination)
        relevant = [
            self._is_relevant(path, event.is_directory, event.event_type)
            for path in paths
        ]
        if any(relevant):
            self.on_change()

    def _is_relevant(
        self,
        raw_path: str | bytes,
        is_directory: bool,
        event_type: str,
    ) -> bool:
        if isinstance(raw_path, bytes):
            raw_path = raw_path.decode("utf-8", errors="replace")
        path = Path(raw_path)
        try:
            resolved_path = path.resolve()
            relative = resolved_path.relative_to(self.art_root)
        except (OSError, ValueError):
            return False
        if relative == Path("."):
            if is_directory and event_type in ROOT_CHANGE_EVENT_TYPES:
                self._image_files.clear()
                return True
            return False
        if any(
            part.startswith(".") or part.casefold() in THUMBNAIL_DIRECTORIES
            for part in relative.parts
        ):
            return False
        if is_directory:
            return self._directory_is_relevant(resolved_path, event_type)
        if (
            resolved_path.suffix.casefold() not in SUPPORTED_EXTENSIONS
            or resolved_path.is_symlink()
        ):
            return False
        if event_type == EVENT_TYPE_DELETED or (
            event_type == EVENT_TYPE_MOVED and not resolved_path.exists()
        ):
            self._image_files.discard(resolved_path)
        else:
            self._image_files.add(resolved_path)
        return True

    def _directory_is_relevant(self, path: Path, event_type: str) -> bool:
        if event_type in DIRECTORY_CHANGE_EVENT_TYPES:
            if event_type == EVENT_TYPE_CREATED:
                self._forget_files_under(path)
            image_files = _find_image_files(path)
            if image_files:
                self._image_files.update(image_files)
                return True
            if event_type == EVENT_TYPE_MOVED and self._files_under(path):
                self._forget_files_under(path)
                return True
            return False
        if event_type == EVENT_TYPE_DELETED and self._files_under(path):
            self._forget_files_under(path)
            return True
        return False

    def _files_under(self, directory: Path) -> set[Path]:
        return {
            path
            for path in self._image_files
            if path == directory or directory in path.parents
        }

    def _forget_files_under(self, directory: Path) -> None:
        self._image_files.difference_update(self._files_under(directory))


class ArtRootWatcher:
    """Own a recursive observer and restart it when the art root changes."""

    def __init__(self, art_root: Path, on_change: Callable[[], None]) -> None:
        self.art_root = art_root.resolve()
        self.on_change = on_change
        self.error: str | None = None
        self._observer: BaseObserver | None = None
        self._root_id: tuple[int, int] | None = None
        self._lock = threading.RLock()

    def _current_root_id(self) -> tuple[int, int] | None:
        try:
            stat = self.art_root.stat()
        except OSError:
            return None
        return stat.st_dev, stat.st_ino

    def start(self) -> bool:
        """Start observation and report whether an observer was started."""
        with self._lock:
            root_id = self._current_root_id()
            if (
                self._observer is not None
                and self._observer.is_alive()
                and self._root_id == root_id
            ):
                return False
            self.close()
            observer = Observer()
            try:
                observer.schedule(
                    ImageChangeHandler(self.art_root, self.on_change),
                    str(self.art_root),
                    recursive=True,
                )
                observer.start()
            except OSError as error:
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
        """Stop observation and release the observer thread."""
        with self._lock:
            observer = self._observer
            self._observer = None
            self._root_id = None
            if observer is not None:
                observer.stop()
                observer.join(timeout=1)
