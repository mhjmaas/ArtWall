"""Finding the works on the wall that a picture to add shows too, in another file.

The prints tell which works are the closest, and the details of those whether they are
the same. Closeness alone is never enough, because works that are only alike can be as
close.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections import OrderedDict
from collections.abc import Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from heapq import nlargest
from io import BytesIO
from pathlib import Path

from fastapi.concurrency import run_in_threadpool
from PIL import Image

from artwall.adding.alike.own_pictures import small_and_gray
from artwall.adding.alike.prints import PrintStore
from artwall.adding.exceptions import PictureGoneError
from artwall.adding.waiting import PicturesToAdd
from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.catalog.store import Catalog
from artwall.lookup.by_artist.comparing import CLOSEST_CHECKED
from artwall.lookup.by_artist.details import (
    SAME_WORK,
    Details,
    details_of_image,
    shared_details,
)
from artwall.lookup.by_artist.likeness import closeness, print_of_image
from artwall.thumbnails.store import READING_ERRORS, ThumbnailSize, ThumbnailStore

logger = logging.getLogger(__name__)

MOST_WORKS = 3
ANSWER_SECONDS = 5.0
"""How long one request waits for the answer. The page asks again after that, because
something in between may give up on a longer one."""
_AT_ONCE = 2
"""For how many pictures works are looked for at a time."""
_ANSWERS_KEPT = 100


class _NoLongerWantedError(Exception):
    """The picture was saved or cancelled, or Artwall ends."""


class Recognizer:
    """Looks for the works that pictures to add show, each as soon as it arrived."""

    def __init__(
        self,
        prints: PrintStore,
        catalog: Catalog,
        thumbnails: ThumbnailStore,
        pictures: PicturesToAdd,
    ) -> None:
        self._prints = prints
        self._catalog = catalog
        self._thumbnails = thumbnails
        self._pictures = pictures
        self._pool = ThreadPoolExecutor(_AT_ONCE, "artwall-alike")
        self._answers: OrderedDict[str, Future[tuple[str, ...]]] = OrderedDict()
        self._lock = threading.Lock()
        self._closing = False

    def close(self) -> None:
        """Stop looking."""
        self._closing = True
        self._pool.shutdown(wait=False, cancel_futures=True)

    def begin(self, id_: str) -> Future[tuple[str, ...]]:
        """Look for the works that a picture shows, unless that was begun before."""
        with self._lock:
            answer = self._answers.get(id_)
            if answer is None:
                answer = self._answers[id_] = self._pool.submit(self._look, id_)
                while len(self._answers) > _ANSWERS_KEPT:
                    self._answers.popitem(last=False)
            return answer

    async def works_like(
        self, id_: str, language: str | None = None
    ) -> list[ArtworkRecord] | None:
        """Return the works on the wall that a picture shows, the closest first, as they
        show in the chosen language or in another one. None when that is not known yet
        after a while."""
        answer = asyncio.wrap_future(self.begin(id_))
        done, _ = await asyncio.wait({answer}, timeout=ANSWER_SECONDS)
        if not done:
            return None
        return await run_in_threadpool(self._still_hanging, answer.result(), language)

    def _still_hanging(
        self, hashes: Sequence[str], language: str | None
    ) -> list[ArtworkRecord]:
        works = (
            self._catalog.get(make_artwork_id(sha256), language) for sha256 in hashes
        )
        return [work for work in works if work is not None]

    def _look(self, id_: str) -> tuple[str, ...]:
        try:
            return self._recognized(id_)
        except (_NoLongerWantedError, PictureGoneError):
            return ()
        except Exception:  # Adding goes on without it.
            logger.exception("A picture to add could not be compared")
            with self._lock:
                self._answers.pop(id_, None)  # Asking again is another chance.
            return ()

    def _recognized(self, id_: str) -> tuple[str, ...]:
        self._check_wanted(id_)
        own_hash = self._pictures.about(id_).sha256
        own = self._pictures.look_at(id_, _open)
        own_print, own_details = print_of_image(own), details_of_image(own)
        same = []
        for sha256 in self._closest(id_, own_hash, own_print):
            self._check_wanted(id_)
            details = self._details_of(sha256)
            if details and shared_details(own_details, details) >= SAME_WORK:
                same.append(sha256)
                if len(same) == MOST_WORKS:
                    break
        return tuple(same)

    def _closest(self, id_: str, own_hash: str, own_print: bytes) -> list[str]:
        """Return the works whose details are worth comparing, the closest first. The
        very same file is none of them."""
        hanging = self._catalog.content_hashes() - {own_hash}
        closest: list[tuple[float, str]] = []
        for some in self._prints.batches():
            self._check_wanted(id_)
            compared = [
                (closeness(own_print, made), sha256)
                for sha256, made in some
                if sha256 in hanging
            ]
            closest = nlargest(CLOSEST_CHECKED, closest + compared)
        return [sha256 for _, sha256 in closest]

    def _details_of(self, sha256: str) -> Details | None:
        """Return the details of a work, or None when it has no picture now."""
        work = self._catalog.get(make_artwork_id(sha256))
        if work is None:
            return None
        try:
            content = self._thumbnails.get(work, ThumbnailSize.SMALL)
            return details_of_image(small_and_gray(BytesIO(content)))
        except READING_ERRORS:
            return None

    def _check_wanted(self, id_: str) -> None:
        if self._closing or not self._pictures.is_waiting(id_):
            raise _NoLongerWantedError


def _open(path: Path) -> Image.Image:
    with path.open("rb") as file:
        return small_and_gray(file)
