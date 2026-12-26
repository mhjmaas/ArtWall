"""The pictures to add, which wait in the data directory until they are saved.

Each has a folder of its own, called by its ID, with the file as it was sent and what
is known about it. A folder gets that name once both are there. Until then its name
starts with a dot, so that what arrived only in part is known as that after a crash.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import shutil
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TypeVar

from fastapi.concurrency import run_in_threadpool
from pydantic import TypeAdapter, ValidationError

from artwall.adding.cropping import Crop, write_crop
from artwall.adding.exceptions import (
    PictureGoneError,
    PictureRefusedError,
    disk_full,
    own_disk_full,
    refused_while_art_is_away,
    too_large,
)
from artwall.adding.limits import DISK_FULL, MAX_BYTES, MIN_FREE_BYTES
from artwall.adding.names import name_on_device
from artwall.adding.reading import PictureFacts, make_preview, read_picture
from artwall.art_root.new_picture import ToldDetails
from artwall.art_root.scanner import file_sha256

logger = logging.getLogger(__name__)

KEPT_SECONDS = 24 * 60 * 60
"""How long a picture waits after it was last used."""
LOOK_EVERY_SECONDS = 60 * 60
_FOLDER = "pictures-to-add"
_ORIGINAL = "original"
_CROP = "crop"
_ABOUT = "about.json"
_ID = re.compile(r"[0-9a-f]{32}")
# Requests come in small parts. Each write takes a turn on another thread.
_WRITTEN_AT_ONCE = 1024 * 1024

Looked = TypeVar("Looked")


@dataclass(frozen=True)
class StoredPicture:
    """What is kept beside the file."""

    name: str
    """What the file was called on the user's device."""
    facts: PictureFacts
    sha256: str
    """Its Artwork ID, if it is kept whole, comes from this."""
    told: ToldDetails = field(default_factory=ToldDetails)
    """What the form starts with. It stays the same, because what the user changed is
    compared with it."""
    saved_as: str | None = None
    """The Artwork ID that it got. Its file is in the art root then, and this answer is
    kept for as long as the picture would have been, for who did not hear it."""


@dataclass(frozen=True)
class PictureToAdd:
    """A picture that waits."""

    id: str
    stored: StoredPicture


_STORED = TypeAdapter(StoredPicture)


def now() -> float:
    """Return the time. Tests change it."""
    return time.time()


def free_bytes(folder: Path) -> int:
    """Return how much fits on the disk of a folder. Tests change it."""
    return shutil.disk_usage(folder).free


class PicturesToAdd:
    """Receives pictures, and keeps each until a day after it was last used."""

    def __init__(
        self,
        data_dir: Path,
        told_by: Callable[[Path, str], ToldDetails],
        is_art_away: Callable[[], bool],
    ) -> None:
        """Take also what reads the details that a picture and its name tell, and what
        tells whether no picture could be saved now, because all art is gone."""
        self._root = data_dir / _FOLDER
        self._told_by = told_by
        self._is_art_away = is_art_away
        # Reading one can take 500 MB of memory.
        self._reading = threading.Lock()
        # Keeps one that is being used from being removed as too old.
        self._using = threading.Lock()
        self._saving = threading.Lock()
        # Keeps one that is being saved from being dropped.
        self._dropping = threading.Lock()
        self._being_saved: str | None = None
        self._closing = threading.Event()
        self._cleaner = threading.Thread(
            target=self._clean_now_and_then, name="artwall-pictures-to-add", daemon=True
        )

    def start(self) -> None:
        """Remove what arrived only in part before Artwall ended, and what is too old
        now and then from now on."""
        for folder in self._folders():
            if folder.name.startswith("."):
                self._remove(folder)
        self._cleaner.start()

    def close(self) -> None:
        """Stop cleaning."""
        self._closing.set()
        self._cleaner.join(timeout=1)

    async def receive(
        self, parts: AsyncIterator[bytes], name: str, told_size: int | None
    ) -> PictureToAdd:
        """Write a file to the disk as it arrives, and read it.

        Raises PictureRefusedError, and then nothing of it stays. The size is None
        when the request does not tell it.
        """
        if told_size is not None and told_size > MAX_BYTES:
            raise too_large(told_size)
        id_ = secrets.token_hex(16)
        folder = self._root / f".{id_}"
        try:
            await self._write(parts, folder, told_size or 0)
            return await run_in_threadpool(self._keep, folder, id_, name)
        finally:
            # It has another name by now, if all went well.
            await run_in_threadpool(self._remove, folder)

    def preview(self, id_: str) -> bytes:
        """Return a picture that every browser shows. Raises PictureGoneError."""
        folder = self._use(id_)
        try:
            with self._reading:
                return make_preview(folder / _ORIGINAL)
        except FileNotFoundError as error:  # Dropped meanwhile.
            raise PictureGoneError(id_) from error

    def look_at(self, id_: str, look: Callable[[Path], Looked]) -> Looked:
        """Return what looking at the file of a picture gives, one at a time. It does
        not count as using it. Raises PictureGoneError."""
        try:
            with self._reading:
                return look(self._root / id_ / _ORIGINAL)
        except FileNotFoundError as error:
            raise PictureGoneError(id_) from error

    def is_waiting(self, id_: str) -> bool:
        """Tell whether a picture is still there, and did not become a work."""
        return (self._root / id_ / _ORIGINAL).exists()

    def about(self, id_: str) -> StoredPicture:
        """Return what is known about a picture. Raises PictureGoneError."""
        return self._read(self._use(id_))

    def waiting(self, id_: str) -> PictureToAdd:
        """Return a picture that can still be saved, for a page that lost what it knew
        of it. Raises PictureGoneError, also when it became a work."""
        if self._being_saved == id_:
            # What becomes of it is only known then.
            with self._saving:
                pass
        stored = self.about(id_)
        if stored.saved_as is not None:
            raise PictureGoneError(id_)
        return PictureToAdd(id_, stored)

    @contextmanager
    def being_saved(self, id_: str) -> Iterator[tuple[Path, StoredPicture]]:
        """Hand out the file of a picture and what is known about it, one at a time.
        It is not dropped meanwhile. Raises PictureGoneError."""
        with self._saving:
            with self._dropping:
                self._being_saved = id_
            try:
                folder = self._use(id_)
                yield folder / _ORIGINAL, self._read(folder)
            finally:
                with self._dropping:
                    self._being_saved = None

    @contextmanager
    def cropped(self, id_: str, crop: Crop) -> Iterator[Path]:
        """Hand out a file with only a part of a picture, which goes afterwards. Only
        the one who saves it calls this. Raises PictureGoneError, and
        SavingProblemError for a part that cannot be or a disk without room."""
        folder = self._root / id_
        if free_bytes(self._root) < MIN_FREE_BYTES:
            raise own_disk_full()
        try:
            try:
                with self._reading:
                    write_crop(folder / _ORIGINAL, crop, folder / _CROP)
            except FileNotFoundError as error:
                raise PictureGoneError(id_) from error
            except OSError as error:
                if error.errno in DISK_FULL:
                    raise own_disk_full() from error
                raise
            yield folder / _CROP
        finally:
            (folder / _CROP).unlink(missing_ok=True)

    def keep_answer(self, id_: str, artwork_id: str) -> None:
        """Keep which work a picture became, in place of its file. Only the one who
        saves it calls this."""
        folder = self._root / id_
        try:
            answer = replace(self._read(folder), saved_as=artwork_id)
            new = folder / f"{_ABOUT}.new"
            new.write_bytes(_STORED.dump_json(answer))
            _mark_used(new)
            new.replace(folder / _ABOUT)
            (folder / _ORIGINAL).unlink()
        except (OSError, PictureGoneError):
            # The work hangs. Saving again finds it by its content.
            logger.warning("The answer about a picture is not kept", exc_info=True)

    def drop(self, id_: str) -> None:
        """Remove a picture, if it is still there and does not become a work."""
        if not _ID.fullmatch(id_):
            return
        folder = self._root / id_
        with self._dropping:
            if self._being_saved == id_:
                return
            with suppress(PictureGoneError):
                if self._read(folder).saved_as is not None:
                    return
            self._remove(folder)

    def drop_all(self) -> None:
        """Remove every picture and the answers about saved ones, for an empty catalog.
        One that arrives or is saved right now stays, because a page waits for it.
        Raises OSError when one could not be removed."""
        for folder in self._folders():
            if folder.name.startswith("."):
                continue
            with self._dropping:
                if self._being_saved != folder.name:
                    with suppress(FileNotFoundError):
                        shutil.rmtree(folder)

    @staticmethod
    def _read(folder: Path) -> StoredPicture:
        try:
            return _STORED.validate_json((folder / _ABOUT).read_bytes())
        except (OSError, ValidationError) as error:
            raise PictureGoneError(folder.name) from error

    async def _write(
        self, parts: AsyncIterator[bytes], folder: Path, told_size: int
    ) -> None:
        size = 0
        held = bytearray()
        try:
            await run_in_threadpool(self._begin, folder, told_size)
            async for part in parts:
                size += len(part)
                if size > MAX_BYTES:
                    raise too_large(None)
                held += part
                if len(held) >= _WRITTEN_AT_ONCE:
                    await run_in_threadpool(self._add, folder, held)
                    held = bytearray()
            await run_in_threadpool(self._add, folder, held)
        except PictureRefusedError:
            if size <= MAX_BYTES:
                # A browser may miss an answer that comes while it still sends.
                await _pass_over(parts, MAX_BYTES - size)
            raise

    def _begin(self, folder: Path, told_size: int) -> None:
        if self._is_art_away():
            raise refused_while_art_is_away()
        with _room_for_it():
            # Only for the user who runs Artwall, because a photo can be private.
            self._root.mkdir(mode=0o700, parents=True, exist_ok=True)
            self._check_room(told_size)
            folder.mkdir(mode=0o700)

    def _add(self, folder: Path, part: bytearray) -> None:
        with _room_for_it():
            with (folder / _ORIGINAL).open("ab") as file:
                file.write(part)
            self._check_room(0)

    def _check_room(self, coming: int) -> None:
        if free_bytes(self._root) - coming < MIN_FREE_BYTES:
            raise disk_full()

    def _keep(self, folder: Path, id_: str, name: str) -> PictureToAdd:
        with self._reading:
            facts = read_picture(folder / _ORIGINAL)
        told = self._told_by(folder / _ORIGINAL, name_on_device(name, facts.format))
        stored = StoredPicture(name, facts, file_sha256(folder / _ORIGINAL), told)
        about = folder / _ABOUT
        with _room_for_it():
            about.write_bytes(_STORED.dump_json(stored))
        _mark_used(about)
        folder.rename(self._root / id_)
        return PictureToAdd(id_, stored)

    def _use(self, id_: str) -> Path:
        """Return the folder of a picture, which counts as used now."""
        folder = self._root / id_
        # First, because the ID comes from a request and becomes a path.
        if not _ID.fullmatch(id_):
            raise PictureGoneError(id_)
        with self._using:
            if self._is_over(folder):
                self._remove(folder)
                raise PictureGoneError(id_)
            try:
                _mark_used(folder / _ABOUT)
            except FileNotFoundError as error:  # Dropped just now.
                raise PictureGoneError(id_) from error
        return folder

    @staticmethod
    def _is_over(folder: Path) -> bool:
        """Tell whether a picture was not used for a day, or cannot be read."""
        about = folder / _ABOUT
        try:
            _STORED.validate_json(about.read_bytes())
            return now() - about.stat().st_mtime >= KEPT_SECONDS
        except (OSError, ValidationError):
            return True

    def _clean_now_and_then(self) -> None:
        while True:
            for folder in self._folders():
                # What starts with a dot is arriving now.
                if not folder.name.startswith("."):
                    with self._using:
                        if self._is_over(folder):
                            self._remove(folder)
            if self._closing.wait(LOOK_EVERY_SECONDS):
                return

    def _folders(self) -> list[Path]:
        try:
            return list(self._root.iterdir())
        except FileNotFoundError:
            return []
        except OSError:
            logger.warning("Pictures to add cannot be listed", exc_info=True)
            return []

    @staticmethod
    def _remove(folder: Path) -> None:
        try:
            shutil.rmtree(folder)
        except FileNotFoundError:
            pass  # Saved under its own name, or removed already.
        except OSError:
            logger.warning("A picture to add could not be removed", exc_info=True)


def _mark_used(about: Path) -> None:
    os.utime(about, (now(), now()))


async def _pass_over(parts: AsyncIterator[bytes], most: int) -> None:
    async for part in parts:
        most -= len(part)
        if most < 0:
            return


@contextmanager
def _room_for_it() -> Iterator[None]:
    """Tell of a full disk as of one that is almost full."""
    try:
        yield
    except OSError as error:
        if error.errno in DISK_FULL:
            raise disk_full() from error
        raise
