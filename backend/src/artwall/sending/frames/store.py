"""Where the Frames are kept: a file of its own in the data directory.

They are settings, so they outlive a catalog that is started over, and so does the
record of what Artwall sent. And only a file of its own can be closed to other users of
the computer, for the tokens in it.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from artwall.sending.frames.exceptions import UnreadableFramesError
from artwall.sending.frames.records import StoredFrame, StoredFrames

_FILE = TypeAdapter(StoredFrames)


class FrameStore:
    """Keeps the Frames. Without a file, there are none."""

    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "frames.json"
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
                self._write(changed)
                self._known = changed
        return changed

    def change_frame(
        self, frame_id: str, change: Callable[[StoredFrame], StoredFrame]
    ) -> StoredFrame:
        """Store one changed Frame. Raises FrameNotFoundError."""
        return self.change(lambda all_: all_.with_change(frame_id, change)).get(
            frame_id
        )

    def _read(self) -> StoredFrames:
        try:
            return _FILE.validate_json(self._path.read_bytes())
        except FileNotFoundError:
            return StoredFrames()
        except (OSError, ValidationError):
            # Not from the error, which may show the contents of the file.
            raise UnreadableFramesError(
                f"Your Frames in {self._path.name} could not be read."
            ) from None

    def _write(self, stored: StoredFrames) -> None:
        """Replace the file as a whole, readable for this user only."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        new.unlink(missing_ok=True)
        descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as file:
            file.write(_FILE.dump_json(stored, indent=2))
            file.flush()
            os.fsync(file.fileno())
        os.replace(new, self._path)
