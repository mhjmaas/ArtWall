"""Whether the art root still has the art that the catalog knows, and whether Artwall can
write there."""

from __future__ import annotations

import logging
from pathlib import Path

from artwall.adding.exceptions import NoteNotKeptError
from artwall.adding.limits import NOT_ALLOWED
from artwall.adding.writing import FileBeingAdded
from artwall.art_root.scanner import find_images
from artwall.catalog.files.adding import ArtAdder

logger = logging.getLogger(__name__)


def is_art_away(art_root: Path, adder: ArtAdder) -> bool:
    """Tell whether all art is gone: its drive is probably away. The next scan would
    find a new picture alone, and make every other work missing."""
    if not adder.has_art():
        return False
    try:
        return next(find_images(art_root, art_root), None) is None
    except OSError:
        return True


def is_read_only(art_root: Path, data_dir: Path, adder: ArtAdder) -> bool:
    """Tell whether Artwall can only read the art root, by writing a hidden file in it and
    taking that away. The permissions alone tell too little on a network share.

    Anything else that goes wrong has words of its own when a picture is added, and so
    has a drive that is away: the empty folder in its place is often read-only."""
    if not art_root.is_dir():
        # Trying would keep a note until the drive is back.
        return False
    file = FileBeingAdded(art_root, art_root, data_dir)
    try:
        # Noted first, so that a crash leaves nothing for good.
        file.note()
        file.write_nothing()
    except NoteNotKeptError:
        logger.warning("Whether art can be added is not known", exc_info=True)
        return False
    except OSError as error:
        return error.errno in NOT_ALLOWED and not is_art_away(art_root, adder)
    finally:
        file.undo()
    return False
