from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from watchdog.events import (
    EVENT_TYPE_MODIFIED,
    FileSystemEvent,
    FileSystemEventHandler,
)
from watchdog.observers import Observer
from watchdog.observers.api import BaseObserver

from artwall.scanner import SUPPORTED_EXTENSIONS, THUMBNAIL_DIRECTORIES


class ImageChangeHandler(FileSystemEventHandler):
    """Translate relevant filesystem events into catalog-change notifications."""

    def __init__(self, art_root: Path, on_change: Callable[[], None]) -> None:
        self.art_root = art_root.resolve()
        self.on_change = on_change

    def on_any_event(self, event: FileSystemEvent) -> None:
        """Notify only for relevant image or directory changes."""
        if event.is_directory and event.event_type == EVENT_TYPE_MODIFIED:
            return
        paths = [event.src_path]
        destination = getattr(event, "dest_path", None)
        if destination is not None:
            paths.append(destination)
        if any(self._is_relevant(path, event.is_directory) for path in paths):
            self.on_change()

    def _is_relevant(self, raw_path: str | bytes, is_directory: bool) -> bool:
        if isinstance(raw_path, bytes):
            raw_path = raw_path.decode("utf-8", errors="replace")
        path = Path(raw_path)
        try:
            relative = path.resolve().relative_to(self.art_root)
        except (OSError, ValueError):
            return False
        if relative == Path("."):
            return False
        if any(
            part.startswith(".") or part.casefold() in THUMBNAIL_DIRECTORIES
            for part in relative.parts
        ):
            return False
        if is_directory:
            return True
        return path.suffix.casefold() in SUPPORTED_EXTENSIONS and not path.is_symlink()


class ArtRootWatcher:
    """Own a recursive watchdog observer for one art root."""

    def __init__(self, art_root: Path, on_change: Callable[[], None]) -> None:
        self.art_root = art_root
        self.on_change = on_change
        self._observer: BaseObserver | None = None

    def start(self) -> None:
        """Start recursive observation without blocking the caller."""
        if self._observer is not None:
            return
        observer = Observer()
        observer.schedule(
            ImageChangeHandler(self.art_root, self.on_change),
            str(self.art_root),
            recursive=True,
        )
        observer.start()
        self._observer = observer

    def close(self) -> None:
        """Stop observation and release the observer thread."""
        observer = self._observer
        self._observer = None
        if observer is not None:
            observer.stop()
            observer.join(timeout=1)
