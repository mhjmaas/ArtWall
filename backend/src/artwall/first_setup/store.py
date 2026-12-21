"""Where the first-time setup is kept: a file of its own in the data directory.

It is a setting, so it outlives a catalog that is started over.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter

Step = Literal["folders", "frame", "model", "sources", "lists", "ready", "tried"]


@dataclass(frozen=True)
class SetupProgress:
    """How far the first-time setup is. Without a step, it was never opened."""

    finished: bool = False
    step: Step | None = None
    # The works that the Curator tried first, in their order.
    tried: tuple[str, ...] = field(default_factory=tuple)


_FILE = TypeAdapter(SetupProgress)


class SetupStore:
    """Keeps how far the first-time setup is. Without a file, it never started."""

    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "first_setup.json"
        self._lock = threading.Lock()

    def get(self) -> SetupProgress:
        """Return what is stored."""
        try:
            return _FILE.validate_json(self._path.read_bytes())
        except FileNotFoundError:
            return SetupProgress()

    def go_to(self, step: Step) -> SetupProgress:
        """Keep the step that the user is at, to go on there later."""
        return self._change(lambda progress: replace(progress, step=step))

    def tried(self, works: list[str]) -> SetupProgress:
        """Keep the works that the Curator tries first, and show them."""
        return self._change(
            lambda progress: replace(progress, step="tried", tried=tuple(works))
        )

    def finish(self) -> SetupProgress:
        """Keep that the setup is finished, so that it is not offered again."""
        return self._change(lambda progress: replace(progress, finished=True))

    def _change(
        self, change: Callable[[SetupProgress], SetupProgress]
    ) -> SetupProgress:
        with self._lock:
            changed = change(self.get())
            self._write(changed)
        return changed

    def _write(self, progress: SetupProgress) -> None:
        """Replace the file as a whole."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        new.write_bytes(_FILE.dump_json(progress, indent=2))
        os.replace(new, self._path)
