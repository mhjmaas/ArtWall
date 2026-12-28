"""Telling why the disk or the catalog did not take a picture."""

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
    known_otherwise,
    own_disk_full,
)
from artwall.adding.limits import DISK_FULL, NOT_ALLOWED
from artwall.catalog.files.exceptions import (
    HoldsNotChosenError,
    KindNotChosenError,
    KnownOtherwiseError,
)
from artwall.catalog.lists.artists.same_artist import SameArtistChangedError
from artwall.editing.details import same_artist_changed

logger = logging.getLogger(__name__)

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
    for the disk of the catalog when that is the one that is full; and HTTPException
    when the art changed since the user said something about the artist."""
    try:
        yield
    except KindNotChosenError as error:
        raise kind_missing() from error
    except HoldsNotChosenError as error:
        raise holds_missing() from error
    except KnownOtherwiseError as error:
        raise known_otherwise() from error
    except SameArtistChangedError as error:
        raise same_artist_changed() from error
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
        if error.errno not in NOT_ALLOWED:
            logger.warning("A picture could not be written", exc_info=True)
        raise folder_shut(folder) from error
