"""Opening the user's own pictures to compare them.

They can be of any format that hangs, and as large as Pillow opens. Pictures from
elsewhere cannot, so those go through lookup/results/picture.py. That one takes the content of
a picture, and this one only an open file, so neither works in the place of the other.
"""

from __future__ import annotations

from typing import BinaryIO

from PIL import Image, ImageOps

from artwall.thumbnails.store import MAX_EDGES, ThumbnailSize

_FORMATS = ("BMP", "GIF", "JPEG", "PNG", "TIFF", "WEBP")
_EDGE = MAX_EDGES[ThumbnailSize.SMALL]
"""More than a print and the details of a picture are made from."""


def small_and_gray(file: BinaryIO) -> Image.Image:
    """Return one of the user's own pictures, or a thumbnail of it, as it is needed to
    compare it: upright, small, and in gray. Raises what Pillow raises for a picture
    that cannot be read.

    It can take 500 MB of memory, so nothing opens several at a time."""
    with Image.open(file, formats=_FORMATS) as opened:
        opened.draft("L", (_EDGE, _EDGE))  # A JPEG loads faster.
        gray = ImageOps.exif_transpose(opened).convert("L")
    gray.thumbnail((_EDGE, _EDGE), Image.Resampling.LANCZOS)
    return gray
