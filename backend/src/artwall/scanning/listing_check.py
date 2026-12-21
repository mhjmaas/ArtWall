"""Finding changes that the filesystem does not report, as on a network share."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from pathlib import Path

from artwall.art_root.known_files import KnownFiles
from artwall.art_root.scanner import ImageFile, find_images

logger = logging.getLogger(__name__)


class ListingCheck:
    """Compare the paths, sizes, and times of all images with the catalog.

    Linux reports only what is changed on the computer itself, so art that another
    one puts on a network share goes unnoticed, without any error. Listing the files
    reads none of them, so this can be done often.
    """

    def __init__(
        self,
        art_root: Path,
        known: Callable[[], KnownFiles],
        is_behind: Callable[[], bool],
        ask_for_scan: Callable[[], None],
    ) -> None:
        self._art_root = art_root
        self._known = known
        self._is_behind = is_behind
        self._ask_for_scan = ask_for_scan
        # What the last scan was asked for, until the catalog has it. A scan that
        # keeps failing would otherwise read the whole library again each time.
        self._asked_for: list[ImageFile] | None = None

    def run(self) -> None:
        """Ask for a scan when the files differ, or when the last one failed."""
        try:
            files = sorted(find_images(self._art_root, self._art_root))
        except OSError as error:
            logger.warning("The art root cannot be listed: %s", error)
            files = []  # A scan tells the user what is wrong.
        try:
            differs = not self._known().are(files)
        except sqlite3.Error:
            logger.warning("Files could not be compared", exc_info=True)
            return
        if not differs and not self._is_behind():
            self._asked_for = None
        elif files != self._asked_for:
            self._asked_for = files
            self._ask_for_scan()
