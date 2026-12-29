"""Where the Frames are kept: a file of its own in the data directory.

They are settings, so they outlive a catalog that is started over, and so does the
record of what Artwall sent, unless the user has the settings removed too. And only a file of its own can be closed to other users of
the computer, for the tokens in it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from pydantic import TypeAdapter

from artwall.core.codes import told
from artwall.core.settings_file import SettingsFile, UnreadableSettingsError
from artwall.sending.frames.exceptions import UnreadableFramesError
from artwall.sending.frames.records import StoredFrame, StoredFrames

_FORM = TypeAdapter(StoredFrames)


class FrameStore:
    """Keeps the Frames. Without a file, there are none."""

    def __init__(self, data_dir: Path) -> None:
        self.file = SettingsFile(data_dir / "frames.json", _FORM)
        self._lock = threading.Lock()
        # As the file is, because every look at the Frames asks for it.
        self._known: StoredFrames | None = None

    def get(self) -> StoredFrames:
        """Return what is stored."""
        if self._known is None:
            self._known = self._read()
        return self._known

    def change(self, change: Callable[[StoredFrames], StoredFrames]) -> StoredFrames:
        """Store the changed Frames in the place of the stored ones."""
        with self._lock:
            before = self.get()
            changed = change(before)
            if changed != before:
                self.file.write(changed)
                self._known = changed
        return changed

    def change_frame(
        self, frame_id: str, change: Callable[[StoredFrame], StoredFrame]
    ) -> StoredFrame:
        """Store one changed Frame. Raises FrameNotFoundError."""
        return self.change(lambda all_: all_.with_change(frame_id, change)).get(
            frame_id
        )

    def remove(self) -> None:
        """Forget every Frame, with the tokens, also when they cannot be read."""
        with self._lock:
            self.file.remove()
            self._known = StoredFrames()

    def _read(self) -> StoredFrames:
        try:
            return self.file.read()
        except FileNotFoundError:
            return StoredFrames()
        except UnreadableSettingsError:
            name = self.file.path.name
            raise UnreadableFramesError(
                told("frames-unreadable", file=name), f"{name} could not be read"
            ) from None
