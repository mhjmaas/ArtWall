"""Telling how close two pictures are, to find the same work among many by one artist.

Each picture becomes a print: a very small gray copy without its plain border, which
is a frame, a mat, or a wall. The smaller of two prints is tried everywhere on the
other, from as large as it fits to less than half of that, so that a part that was
cut out is found wherever it was. How light a picture is, and its contrast, do not
matter.

This is quick, and good at telling which of many could be the same work. Works that
are only alike can be as close, so details.py tells whether it is the same.
"""

from __future__ import annotations

import math

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageOps

from artwall.lookup.results.picture import opened_picture

PRINT_EDGE = 64
"""The longest edge of a print. Its sizes fit in a byte each."""
_SIZES = tuple(float(size) for size in np.geomspace(1, 0.42, 10))
"""How large a part is tried, compared with the largest that fits."""
_LEAST_EDGE = 10
"""A smaller part has too few points to tell anything."""
_LEAST_CONTRAST = 3.0
"""How much the points of a part have to differ, of 255. One shade fits anywhere."""
_PLAIN = 14
"""How much the gray of a border may vary, of 255."""
_LEAST_LEFT = 0.4
"""What stays of a width or height, however plain the rest is."""

_Points = NDArray[np.uint8]


def print_of(content: bytes) -> bytes:
    """Return the print of a picture from elsewhere. Raises UnusablePictureError."""
    with opened_picture(content) as opened:
        opened.draft("L", (4 * PRINT_EDGE, 4 * PRINT_EDGE))  # A JPEG loads faster.
        return print_of_image(opened)


def print_of_image(image: Image.Image) -> bytes:
    """Return the print of a picture that is open."""
    gray = ImageOps.exif_transpose(image).convert("L")
    gray.thumbnail((PRINT_EDGE, PRINT_EDGE), Image.Resampling.LANCZOS)
    small = _without_border(gray)
    return bytes(small.size) + small.tobytes()


def closeness(one: bytes, other: bytes) -> float:
    """Return how close two prints are, up to 1 for the same picture."""
    first, second = _points(one), _points(other)
    return max(_as_part(first, second), _as_part(second, first))


def is_print(content: bytes) -> bool:
    """Tell whether this is a whole print."""
    return len(content) > 2 and len(content) == 2 + content[0] * content[1]


def _points(content: bytes) -> _Points:
    width, height = content[0], content[1]
    return np.frombuffer(content, np.uint8, offset=2).reshape(height, width)


def _without_border(image: Image.Image) -> Image.Image:
    """Cut off the rows and columns at the edges that are of one shade."""
    rows, columns = _plain_ends(image), _plain_ends(image.transpose(_TURNED))
    return image.crop((columns[0], rows[0], columns[1], rows[1]))


_TURNED = Image.Transpose.TRANSPOSE


def _plain_ends(image: Image.Image) -> tuple[int, int]:
    """Return where the rows begin and end that are not plain."""
    width, height = image.size
    content = image.tobytes()

    def plain(row: int) -> bool:
        points = content[row * width : (row + 1) * width]
        return max(points) - min(points) <= _PLAIN

    start, end = 0, height
    least = max(1, math.ceil(height * _LEAST_LEFT))
    while end - start > least and plain(start):
        start += 1
    while end - start > least and plain(end - 1):
        end -= 1
    return start, end


def _as_part(part: _Points, whole: _Points) -> float:
    """Return how close they are where the part fits best in the whole, or 0 when it
    fits nowhere."""
    height, width = whole.shape
    part_height, part_width = part.shape
    largest = min(width / part_width, height / part_height)
    best = 0.0
    for size in _SIZES:
        across = min(width, round(part_width * largest * size))
        down = min(height, round(part_height * largest * size))
        if min(across, down) < _LEAST_EDGE:
            break
        resized = cv2.resize(part, (across, down), interpolation=cv2.INTER_AREA)
        if resized.std() < _LEAST_CONTRAST:
            continue
        fits = cv2.matchTemplate(whole, resized, cv2.TM_CCOEFF_NORMED)
        # Where the whole has one shade, there is nothing to tell, and no number.
        best = max(best, float(np.nan_to_num(fits, posinf=0.0).max()))
    return min(best, 1.0)
