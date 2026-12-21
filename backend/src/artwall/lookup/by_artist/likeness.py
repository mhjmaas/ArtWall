"""Telling how alike two pictures are, to find the same work among many by one artist.

Each picture becomes a print: a very small gray copy without its plain border, which
is a frame, a mat, or a wall. Two prints are compared as wholes, and with either one
as a part that was cut out of the other. How light a picture is, and its contrast, do
not matter.

Tried on 240 pictures of works by Alfred Sisley from WikiArt, with 30 of them
changed: the right work came first each time after making it smaller, compressing it,
changing its colors, cutting it to 16:9 at the top, the middle, or between, cutting
off up to a fifth of each side, and with a frame or a mat around it.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from operator import mul

from PIL import Image, ImageOps

from artwall.lookup.picture import opened_picture

PRINT_EDGE = 64
"""The longest edge of a print. Its sizes fit in a byte each."""
VERY_CLOSE = 0.95
"""From here on, two pictures are most likely of the same work. Of 5,050 pairs of
different works in a collection, the closest were 0.90 alike, while smaller and
recolored copies were at least 0.97. Copies that were cut off are often less close."""
_SIDE = 10
"""Prints are compared as squares of this many points on a side."""
_PLACES = 7
"""How many places of a cut are tried, from one end to the other."""
_PLAIN = 14
"""How much the gray of a border may vary, of 255."""
_LEAST_LEFT = 0.4
"""What stays of a width or height, however plain the rest is."""

Box = tuple[float, float, float, float]


def print_of(content: bytes) -> bytes:
    """Return the print of a picture. Raises UnusablePictureError."""
    with opened_picture(content) as opened:
        opened.draft("L", (4 * PRINT_EDGE, 4 * PRINT_EDGE))  # A JPEG loads faster.
        gray = ImageOps.exif_transpose(opened).convert("L")
        gray.thumbnail((PRINT_EDGE, PRINT_EDGE), Image.Resampling.LANCZOS)
    small = _without_border(gray)
    return bytes(small.size) + small.tobytes()


def closeness(one: bytes, other: bytes) -> float:
    """Return how alike two prints are, up to 1 for the same picture."""
    first, second = _image(one), _image(other)
    return max(
        _alike(_points(first), _points(second)),
        _alike_as_part(first, second),
        _alike_as_part(second, first),
    )


def is_print(content: bytes) -> bool:
    """Tell whether this is a whole print."""
    return len(content) > 2 and len(content) == 2 + content[0] * content[1]


def _image(content: bytes) -> Image.Image:
    return Image.frombytes("L", (content[0], content[1]), content[2:])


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


def _points(image: Image.Image, box: Box | None = None) -> list[float]:
    """Return a picture, or a part of it, as points that can be compared: their
    average is 0, and so is every point of a picture of one shade."""
    small = image.resize((_SIDE, _SIDE), Image.Resampling.BILINEAR, box=box)
    points = small.tobytes()
    average = sum(points) / len(points)
    differences = [point - average for point in points]
    size = math.sqrt(_alike(differences, differences))
    return [one / size for one in differences] if size else differences


def _alike(one: list[float], other: list[float]) -> float:
    return float(sum(map(mul, one, other)))


def _alike_as_part(part: Image.Image, whole: Image.Image) -> float:
    """Return how alike they are where the part fits best in the whole."""
    points = _points(part)
    return max(
        _alike(points, _points(whole, box))
        for box in _places(whole.size, part.width / part.height)
    )


def _places(size: tuple[int, int], shape: float) -> Iterator[Box]:
    """Return the largest parts of a picture with a shape, its width by its height,
    from one end to the other."""
    width, height = size
    part_width = min(float(width), height * shape)
    part_height = min(float(height), width / shape)
    across, down = width - part_width, height - part_height
    for number in range(_PLACES):
        left = across * number / (_PLACES - 1)
        top = down * number / (_PLACES - 1)
        yield (left, top, min(width, left + part_width), min(height, top + part_height))
