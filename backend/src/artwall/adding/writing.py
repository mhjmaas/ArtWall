"""Writing a new file in the art root, so that all of it is there or nothing, with the
folder that is made for it.

It is written under a hidden name, which scans skip, and gets its real name at the last
moment, in a way that never replaces another file. What is being written is noted in the
data directory, so that Artwall can take it away after a power cut without looking
through the art root.
"""

from __future__ import annotations

import errno
import json
import logging
import os
import secrets
import shutil
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from artwall.adding.exceptions import NoteNotKeptError
from artwall.art_root.scanner import ImageFile, normalized_relative_path

logger = logging.getLogger(__name__)

_NOTES = "files-being-added"
_HIDDEN = ".artwall-adding-"
_COPIED_AT_ONCE = 1024 * 1024
_NOT_EMPTY = (errno.ENOTEMPTY, errno.EEXIST)


class FileBeingAdded:
    """One file on its way into a folder of the art root, which can be a new one."""

    def __init__(
        self, art_root: Path, folder: Path, data_dir: Path, *, is_new: bool = False
    ) -> None:
        self._art_root = art_root
        self._folder = folder
        self._folder_is_new = is_new
        self._made_folder = False
        id_ = secrets.token_hex(16)
        self._hidden = folder / f"{_HIDDEN}{id_}"
        self._note = data_dir / _NOTES / f"{id_}.json"
        # Once it has its real name.
        self._named: tuple[Path, ImageFile | None] | None = None

    def note(self) -> None:
        """Keep what is about to be written. It has to be known before that."""
        self._keep_note()

    def make_folder(self) -> None:
        """Make the folder if it is a new one. Raises FileExistsError when somebody else
        just made it."""
        if self._folder_is_new:
            self._folder.mkdir()
            self._made_folder = True
            _sync_folder(self._folder.parent)

    def write(self, original: Path) -> None:
        """Copy a file under the hidden name, until it is on the disk."""
        with original.open("rb") as source:
            copy = create(self._hidden)
            with os.fdopen(copy, "wb") as target:
                shutil.copyfileobj(source, target, _COPIED_AT_ONCE)
                target.flush()
                os.fsync(target.fileno())

    def write_nothing(self) -> None:
        """Make the hidden file without anything in it, to find out whether that is
        allowed."""
        os.close(create(self._hidden))

    def as_found(self, name: str) -> ImageFile:
        """Return the file as a scan would find it under a name."""
        path = self._folder / name
        there = path if self._named else self._hidden
        stat = there.stat()
        relative_path = normalized_relative_path(path, self._art_root)
        return ImageFile(relative_path, stat.st_size, stat.st_mtime)

    def give_name(self, name: str) -> ImageFile:
        """Give the file its real name, and return it as it is then. Raises
        FileExistsError when anything has that name."""
        path = self._folder / name
        self._keep_note(linked=path)
        try:
            link(self._hidden, path)
        except FileExistsError:
            # A network share can answer this after it did what was asked.
            if not _are_one(self._hidden, path):
                raise
        except OSError:
            # Not every drive has links.
            self._take_reserved(path)
        self._named = path, None
        self._hidden.unlink(missing_ok=True)
        found = self.as_found(name)
        self._named = path, found
        _sync_folder(self._folder)
        return found

    def finish(self) -> None:
        """Forget the note, because the catalog has the file."""
        self._forget_note()

    def undo(self) -> None:
        """Take the file away again, whichever name it has, and the folder that was made
        for it."""
        # When the drive dropped out, nothing can be taken away before it is back.
        never_made = self._folder_is_new and not self._made_folder
        reachable = never_made or self._folder.is_dir()
        # First, because the next start knows it by the hidden one.
        gone = self._named is None or _remove(self._named[0], self._is_ours)
        gone = _remove(self._hidden) and gone
        if self._made_folder:
            gone = _remove_empty(self._folder) and gone
        if gone and reachable:
            self._forget_note()

    def _is_ours(self, path: Path) -> bool:
        """Tell whether the file with the real name is still the one that got it."""
        found = self._named and self._named[1]
        return found is None or self.as_found(path.name) == found

    def _take_reserved(self, path: Path) -> None:
        self._keep_note(reserved=path)
        try:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666))
        except OSError:
            self._keep_note()
            raise
        try:
            rename(self._hidden, path)
        except OSError:
            path.unlink(missing_ok=True)
            raise

    def _keep_note(
        self, *, linked: Path | None = None, reserved: Path | None = None
    ) -> None:
        """Keep the names that it has or is about to get in the art root, and the folder
        that is made for it."""
        paths = {
            "hidden": self._hidden,
            "linked": linked,
            "reserved": reserved,
            "new_folder": self._folder if self._folder_is_new else None,
        }
        told = {
            name: path and str(path.relative_to(self._art_root))
            for name, path in paths.items()
        }
        try:
            write_note(self._note, json.dumps(told))
        except OSError as error:
            raise NoteNotKeptError(error.errno, error.strerror) from error

    def _forget_note(self) -> None:
        try:
            self._note.unlink(missing_ok=True)
        except OSError:
            logger.warning("A note could not be removed", exc_info=True)


def write_note(note: Path, content: str) -> None:
    """Write a note whole, until it is on the disk. Tests let it fail."""
    note.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    new = note.with_suffix(".new")
    with new.open("w", encoding="ascii") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    new.replace(note)


def create(hidden: Path) -> int:
    """Make a file and open it, with the rights that any new file has there. Tests let it
    fail."""
    return os.open(hidden, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)


def link(hidden: Path, path: Path) -> None:
    """Give a file a second name. Tests let it fail."""
    os.link(hidden, path)


def rename(hidden: Path, path: Path) -> None:
    """Give a file the name of an empty one. Tests let it fail."""
    os.replace(hidden, path)


def _remove(path: Path, may_go: Callable[[Path], bool] = lambda path: True) -> bool:
    """Remove a file if it is there and may go. Return False when the disk refuses."""
    try:
        if may_go(path):
            path.unlink(missing_ok=True)
    except FileNotFoundError:
        pass
    except OSError:
        if _is_missing(path):
            return True
        logger.warning("A file could not be taken away again", exc_info=True)
        return False
    return True


def _is_missing(path: Path) -> bool:
    """Tell whether a file is not there for sure. On a read-only drive, Linux refuses to
    remove even that."""
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def _remove_empty(folder: Path) -> bool:
    """Remove a folder, unless something was put in it meanwhile. Return False when the
    disk refuses."""
    try:
        folder.rmdir()
    except FileNotFoundError:
        pass
    except OSError as error:
        if error.errno not in _NOT_EMPTY:
            logger.warning("A folder could not be taken away again", exc_info=True)
            return False
    return True


def _are_one(hidden: Path, path: Path) -> bool:
    try:
        return path.samefile(hidden)
    except OSError:
        return False


def _sync_folder(folder: Path) -> None:
    """Have the new name on the disk too, where the drive can."""
    with suppress(OSError):
        opened = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(opened)
        finally:
            os.close(opened)


def take_away_unfinished(art_root: Path, data_dir: Path) -> None:
    """Remove the files that were being added when Artwall ended, and the folders that
    were made for them."""
    for note in (data_dir / _NOTES).glob("*"):
        try:
            if note.suffix == ".json" and not _take_away(art_root, note):
                continue
            note.unlink(missing_ok=True)
        except OSError:
            logger.warning("An unfinished file could not be removed", exc_info=True)


def _take_away(art_root: Path, note: Path) -> bool:
    """Remove what a note tells of, or return False while its folder is not there."""
    try:
        told = json.loads(note.read_text(encoding="ascii"))
        hidden = art_root / told["hidden"]
        linked = told["linked"] and art_root / told["linked"]
        reserved = told["reserved"] and art_root / told["reserved"]
        # An older Artwall made no folders.
        new = told.get("new_folder") and art_root / told["new_folder"]
    except (ValueError, KeyError, TypeError):
        return True  # Damaged, and it is written whole, so this is no note of ours.
    if not hidden.parent.is_dir():
        # Its drive is away. But where something else is around a new one, that was not
        # made yet, or somebody removed it, and may make another one by that name.
        return bool(new) and new.parent.is_dir() and any(new.parent.iterdir())
    # The hidden name goes before the catalog has the work, so with both names it is
    # a file that was never added.
    if linked and _are_one(hidden, linked):
        linked.unlink()
    if hidden.name.startswith(_HIDDEN):
        hidden.unlink(missing_ok=True)
    # With anything in it, it is the picture, or somebody else's file.
    if reserved and reserved.is_file() and reserved.stat().st_size == 0:
        reserved.unlink()
    return not new or _remove_empty(new)
