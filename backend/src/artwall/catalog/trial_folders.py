"""The folders in which trials keep their copies of the catalog, and removing those that
a trial left behind when it was killed.

A trial holds a lock on its folder. The system releases that when the process ends, in
whatever way, so a folder that nobody holds is of no use any more. A folder on a drive
that has no locks is left alone, because nobody can tell."""

from __future__ import annotations

import fcntl
import logging
import os
import re
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import mkdtemp

logger = logging.getLogger(__name__)

FOLDER = "curator_trials"
"""In the data directory, with the reports beside the copies."""
PREFIX = "catalog-copy-"
# As mkdtemp calls them, so that nothing else is ever removed.
_NAME = re.compile(rf"{PREFIX}[a-z0-9_]{{8}}")


@contextmanager
def own_folder(around: Path) -> Iterator[Path]:
    """Make a folder for the copies of one trial, and remove it afterwards. Those that
    earlier trials left behind go first."""
    around.mkdir(parents=True, exist_ok=True)
    # Nobody else looks for folders that are left while this one is not locked yet.
    with _held(around, wait=True) as is_held:
        if is_held:
            _remove_left(around)
        folder = Path(mkdtemp(prefix=PREFIX, dir=around))
        lock = os.open(folder, os.O_RDONLY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            logger.warning("The folder %s cannot be locked", folder)
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        os.close(lock)


def remove_left_copies(around: Path) -> None:
    """Remove the copies that no trial uses any more. What cannot be removed stays for
    the next time."""
    if around.is_dir():
        with _held(around, wait=True) as is_held:
            if is_held:
                _remove_left(around)


def _remove_left(around: Path) -> None:
    for folder in around.iterdir():
        if not _NAME.fullmatch(folder.name) or folder.is_symlink():
            continue
        with _held(folder, wait=False) as is_free:
            if not is_free:
                continue
            try:
                shutil.rmtree(folder)
            except OSError as error:
                logger.warning("The copy at %s could not be removed: %s", folder, error)


@contextmanager
def _held(folder: Path, *, wait: bool) -> Iterator[bool]:
    """Hold the lock of a folder, and tell whether that worked."""
    try:
        lock = os.open(folder, os.O_RDONLY)
    except OSError:
        yield False
        return
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except OSError:
            held = False
        else:
            held = True
        yield held
    finally:
        os.close(lock)
