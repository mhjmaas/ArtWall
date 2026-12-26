"""Where the first-time setup is kept: a file of its own in the data directory.

It starts from its first step again with a catalog that is started over.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter

from artwall.core.settings_file import SettingsFile

Step = Literal["folders", "frame", "model", "sources", "lists", "ready", "tried"]


@dataclass(frozen=True)
class SetupProgress:
    """How far the first-time setup is. Without a step, it was never opened."""

    finished: bool = False
    step: Step | None = None
    # The works that the Curator tried first, in their order.
    tried: tuple[str, ...] = field(default_factory=tuple)
    # The works that were added in Artwall before the setup was finished.
    added: tuple[str, ...] = field(default_factory=tuple)


_FORM = TypeAdapter(SetupProgress)


class SetupStore:
    """Keeps how far the first-time setup is. Without a file, it never started."""

    def __init__(self, data_dir: Path) -> None:
        self.file = SettingsFile(data_dir / "first_setup.json", _FORM)
        self._lock = threading.Lock()

    def get(self) -> SetupProgress:
        """Return what is stored."""
        try:
            return self.file.read()
        except FileNotFoundError:
            return SetupProgress()

    def is_at_start(self) -> bool:
        """Tell whether the user is still at the first step, which tells what art was
        found. Its address opens it without keeping a step."""
        progress = self.get()
        return not progress.finished and progress.step in (None, "folders")

    def go_to(self, step: Step) -> SetupProgress:
        """Keep the step that the user is at, to go on there later."""
        return self._change(lambda progress: replace(progress, step=step))

    def tried(self, works: list[str]) -> SetupProgress:
        """Keep the works that the Curator tries first, and show them."""
        return self._change(
            lambda progress: replace(progress, step="tried", tried=tuple(works))
        )

    def note_added(self, work: str) -> None:
        """Keep that a work was added in Artwall, until the setup is finished."""
        with self._lock:
            progress = self.get()
            if not progress.finished:
                self.file.write(replace(progress, added=(*progress.added, work)))

    def finish(self) -> SetupProgress:
        """Keep that the setup is finished, so that it is not offered again."""
        return self._change(lambda progress: replace(progress, finished=True))

    def forget(self) -> None:
        """Be as before the setup was ever opened."""
        with self._lock:
            self.file.remove()

    def _change(
        self, change: Callable[[SetupProgress], SetupProgress]
    ) -> SetupProgress:
        with self._lock:
            changed = change(self.get())
            self.file.write(changed)
        return changed
