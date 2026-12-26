"""Telling why the disk or the catalog did not take a picture, in words for the user."""

from __future__ import annotations

import errno
import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from artwall.adding.exceptions import (
    NoteNotKeptError,
    folder_full,
    folder_gone,
    folder_shut,
    holds_missing,
    kind_missing,
    known_as_missing,
    own_disk_full,
)
from artwall.adding.limits import DISK_FULL
from artwall.catalog.files.adding import (
    HoldsNotChosenError,
    KindNotChosenError,
    KnownAsMissingError,
)

logger = logging.getLogger(__name__)

_SHUT = (errno.EACCES, errno.EPERM, errno.EROFS)
# Drives and network shares that are not reachable tell so in many ways. Not every
# system has all of these.
_GONE = {
    getattr(errno, name)
    for name in (
        "ENOENT",
        "ENOTDIR",
        "EIO",
        "ENXIO",
        "ENODEV",
        "ENOTCONN",
        "ESTALE",
        "ETIMEDOUT",
        "EHOSTDOWN",
        "EHOSTUNREACH",
        "ENETDOWN",
        "ENETUNREACH",
        "ECONNREFUSED",
        "ECONNRESET",
        "ECONNABORTED",
        "EREMOTEIO",
        "ENOMEDIUM",
    )
    if hasattr(errno, name)
}


@contextmanager
def problems_with(folder: str) -> Iterator[None]:
    """Raise SavingProblemError for what goes wrong with a folder of the art root, and
    for the disk of the catalog when that is the one that is full."""
    try:
        yield
    except KindNotChosenError as error:
        raise kind_missing() from error
    except HoldsNotChosenError as error:
        raise holds_missing() from error
    except KnownAsMissingError as error:
        raise known_as_missing() from error
    except sqlite3.OperationalError as error:
        if error.sqlite_errorcode == sqlite3.SQLITE_FULL:
            raise own_disk_full() from error
        raise
    except NoteNotKeptError as error:
        if error.errno in DISK_FULL:
            raise own_disk_full() from error
        raise
    except OSError as error:
        if error.errno in DISK_FULL:
            raise folder_full(folder) from error
        if error.errno in _GONE:
            raise folder_gone(folder) from error
        if error.errno not in _SHUT:
            logger.warning("A picture could not be written", exc_info=True)
        raise folder_shut(folder) from error
