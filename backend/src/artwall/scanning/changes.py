"""What changed in the art root and is not in the catalog yet, and waiting until that
pauses."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

from artwall.art_root.scanner import ImageFile, find_images

logger = logging.getLogger(__name__)

# How long changes gather before they are compared with the catalog.
GATHER_SECONDS = 0.25
# How long nothing may change before an automatic scan. Copying pauses between files,
# most of all from a network share.
QUIET_SECONDS = 5.0
# After this long, a short pause will do. Otherwise a program that keeps writing to the
# art root would keep all other art off the wall.
LONGEST_WAIT_SECONDS = 600.0


def _listed(art_root: Path) -> list[ImageFile]:
    try:
        return sorted(find_images(art_root, art_root))
    except OSError as error:
        logger.warning("The art root cannot be listed: %s", error)
        return []  # The scan tells the user what is wrong.


class ArtChanges:
    """The changed paths, for callers that hold the condition they are guarded by."""

    def __init__(self, condition: threading.Condition) -> None:
        self._condition = condition
        self._paths: set[Path] = set()
        self._count = 0
        # Since when there are changes that no scan has settled.
        self.since: float | None = None
        # No event told of some of them, so none may tell when they pause either.
        self.unannounced = False

    def __bool__(self) -> bool:
        """Tell whether there are changes that nobody has taken yet."""
        return bool(self._paths)

    def note(self, path: Path, *, unannounced: bool = False) -> None:
        """Remember that the art at a path may have changed."""
        if self.since is None:
            self.since = time.monotonic()
        self._paths.add(path)
        self.unannounced = self.unannounced or unannounced
        self.note_activity()

    def note_activity(self) -> None:
        """Make whoever waits for a pause wait longer."""
        self._count += 1
        self._condition.notify_all()

    def take(self) -> set[Path]:
        """Return the changed paths, and start collecting new ones."""
        taken, self._paths = self._paths, set()
        return taken

    def settle(self) -> None:
        """Forget what was taken: the catalog has it. Newer changes begin now."""
        self.since = time.monotonic() if self._paths else None
        self.unannounced = self.unannounced and bool(self._paths)

    def waited_long(self) -> bool:
        """Tell whether changes went on for too long to wait for quiet."""
        since = self.since
        return since is not None and time.monotonic() - since > LONGEST_WAIT_SECONDS

    def wait_for_pause(
        self, interrupted: Callable[[], bool], hurried: Callable[[], bool]
    ) -> None:
        """Wait until nothing changes for a while, or only for a moment when hurried.
        It ends at once when interrupted."""
        while not interrupted() and self._goes_on(interrupted, hurried):
            pass

    def wait_until_listings_agree(
        self,
        art_root: Path,
        interrupted: Callable[[], bool],
        hurried: Callable[[], bool],
    ) -> None:
        """Wait for a pause where no event tells of it, as on a network share: until
        the art root looks the same before and after one. Takes the condition itself,
        because listing the files can take long."""
        before = None
        while (listed := _listed(art_root)) != before:
            before = listed
            with self._condition:
                self.wait_for_pause(interrupted, hurried)
                if interrupted() or self.waited_long():
                    return

    def _goes_on(
        self, interrupted: Callable[[], bool], hurried: Callable[[], bool]
    ) -> bool:
        """Wait until something happens, or return False when nothing does."""
        seen, hurry = self._count, hurried()
        return self._condition.wait_for(
            lambda: interrupted() or self._count != seen or hurried() != hurry,
            GATHER_SECONDS if hurry or self.waited_long() else QUIET_SECONDS,
        )
