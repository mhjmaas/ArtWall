"""Making the prints of the user's works in the background, one after the other."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from artwall.adding.alike.own_pictures import small_and_gray
from artwall.adding.alike.prints import NO_PICTURE, PrintStore
from artwall.adding.limits import MIN_FREE_BYTES
from artwall.adding.waiting import free_bytes
from artwall.artworks.record import make_artwork_id
from artwall.catalog.store import Catalog
from artwall.core.background_task import BackgroundTask
from artwall.lookup.by_artist.likeness import print_of_image
from artwall.thumbnails.store import READING_ERRORS, ThumbnailStore

logger = logging.getLogger(__name__)

WAIT_SECONDS = 5.0
"""How long the pictures that the wall asks for go first after a scan or a start."""
_KEPT_AT_ONCE = 20


def _print_of(file: BinaryIO) -> bytes:
    return print_of_image(small_and_gray(file))


class PrintMaker:
    """Sees to it that every work on the wall has a print, and nothing else has one.

    It goes on where it stopped, also after a restart, because it looks each time for
    what has none."""

    def __init__(
        self,
        data_dir: Path,
        prints: PrintStore,
        catalog: Catalog,
        thumbnails: ThumbnailStore,
        is_read_only: Callable[[], bool],
    ) -> None:
        """Take also what tells whether nothing can be added, so that no print is
        needed."""
        self._data_dir = data_dir
        self._prints = prints
        self._catalog = catalog
        self._thumbnails = thumbnails
        self._is_read_only = is_read_only
        self._closing = threading.Event()
        self._task = BackgroundTask("artwall-prints", self._make_missing)
        prints.on_emptied = self.request

    def start(self) -> None:
        """Start making them."""
        self._task.start()

    def request(self) -> None:
        """Follow the works that hang now, without waiting for it."""
        self._task.request()

    def close(self) -> None:
        """Stop after the picture that is looked at now."""
        self._closing.set()
        self._task.close()

    def _make_missing(self) -> None:
        if self._closing.wait(WAIT_SECONDS):
            return
        known = self._catalog.known_hashes()
        if not known:
            return  # While starting over. The same art comes back.
        self._prints.keep_only(known)
        missing = sorted(self._catalog.content_hashes() - self._prints.known())
        if not missing or self._is_read_only():
            return
        for start in range(0, len(missing), _KEPT_AT_ONCE):
            if free_bytes(self._data_dir) < MIN_FREE_BYTES:
                logger.info("There is no room for more prints")
                return
            self._prints.put(self._made(missing[start : start + _KEPT_AT_ONCE]))
            if self._closing.is_set():
                return

    def _made(self, hashes: list[str]) -> dict[str, bytes]:
        made = {}
        for sha256 in hashes:
            if self._closing.is_set():
                break
            found = self._of_thumbnail(sha256) or self._of_original(sha256)
            if found is not None:
                made[sha256] = found
        return made

    def _of_thumbnail(self, sha256: str) -> bytes | None:
        """Return the print of a stored thumbnail, which spares reading a large file
        from a slow drive."""
        content = self._thumbnails.stored(sha256)
        if content is None:
            return None
        try:
            return _print_of(BytesIO(content))
        except READING_ERRORS:
            return None  # It is damaged.

    def _of_original(self, sha256: str) -> bytes | None:
        """Return the print of a work, or that it has no picture that can be read. None
        when that is not known, because its file is gone or its drive fails. The next
        scan is another chance then."""
        work = self._catalog.get(make_artwork_id(sha256))
        if work is None:
            return None
        try:
            return self._thumbnails.read_original(work, _print_of)
        except Exception as error:  # Pillow fails in many ways, and others wait.
            if isinstance(error, OSError) and _is_of_the_disk(error):
                return None
            logger.info("%s cannot be read to compare it: %s", work.id, error)
            return NO_PICTURE


def _is_of_the_disk(error: OSError) -> bool:
    """Tell whether the system did not give a file. Pillow's errors have no number."""
    return error.errno is not None or isinstance(error, FileNotFoundError)
