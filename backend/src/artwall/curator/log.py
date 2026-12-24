"""The Curator's log: when a user switches it on, the full record of the latest
tasks, so that they can find out why the Curator did something.

It is a folder of its own in the data directory, one file per task, and it is there
only while the log is on. It never holds the API key or pictures, and never leaves
Artwall.
"""

from __future__ import annotations

import os
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

# The tasks that it keeps. Older ones are removed.
KEPT_TASKS = 100


@dataclass(frozen=True)
class Entry:
    """One step of a task: who did what, how long it took, and what was said."""

    who: str
    seconds: float | None
    text: str


@dataclass(frozen=True)
class LoggedTask:
    """The record of one task."""

    id: str
    started_at: float
    # The artwork's title, or the task's name when it is about no artwork.
    title: str
    result: str
    seconds: float
    entries: tuple[Entry, ...] = ()


_FILE = TypeAdapter(LoggedTask)


class CuratorLog:
    """Keeps the record of the latest tasks, while it is on."""

    def __init__(self, data_dir: Path) -> None:
        self._folder = data_dir / "curator_log"
        self._lock = threading.Lock()

    @property
    def on(self) -> bool:
        """Whether it keeps a record. Without its folder, it is off."""
        return self._folder.is_dir()

    def switch(self, on: bool) -> None:
        """Start keeping a record, or stop and remove what it kept."""
        with self._lock:
            if on:
                self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            elif self._folder.exists():
                shutil.rmtree(self._folder)

    def clear(self) -> None:
        """Remove what it kept, and stay on or off."""
        with self._lock:
            for task in self._files():
                task.unlink(missing_ok=True)

    def keep(self, task: LoggedTask) -> None:
        """Keep the record of a task, and remove the oldest past the latest 100.

        Nothing is kept while the log is off.
        """
        with self._lock:
            if not self.on:
                return
            name = f"{int(task.started_at * 1_000_000):020d}-{task.id}.json"
            new = self._folder / f".{name}.new"
            descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(descriptor, "wb") as file:
                file.write(_FILE.dump_json(task))
            os.replace(new, self._folder / name)
            for old in self._files()[KEPT_TASKS:]:
                old.unlink(missing_ok=True)

    def tasks(self) -> list[LoggedTask]:
        """Return the kept tasks without their entries, the latest first."""
        found = (self._read(path) for path in self._files())
        return [task for task in found if task is not None]

    def task(self, task_id: str) -> LoggedTask | None:
        """Return one task in full, or None when it is not kept."""
        if not task_id.isalnum():
            return None
        for path in self._files():
            if path.name.endswith(f"-{task_id}.json"):
                return self._read(path)
        return None

    def _files(self) -> list[Path]:
        if not self.on:
            return []
        return sorted(self._folder.glob("*.json"), reverse=True)

    @staticmethod
    def _read(path: Path) -> LoggedTask | None:
        """Read a task. One that cannot be read is left out, not fatal."""
        try:
            return _FILE.validate_json(path.read_bytes())
        except (OSError, ValidationError):
            return None
