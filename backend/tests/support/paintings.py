"""Pictures that look like paintings by one artist: the same kind of landscape each
time, with other shapes in it."""

from __future__ import annotations

import random
from io import BytesIO

from PIL import Image, ImageDraw


def landscape(number: int, size: tuple[int, int] = (480, 360)) -> Image.Image:
    """Return a picture with a sky, a field, and trees that differ by the number."""
    drawn = random.Random(number)
    width, height = size
    image = Image.new("RGB", size, (170, 195, 220))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, height * 0.6, width, height), fill=(90, 120, 60))
    for _ in range(9):
        x, y = drawn.randrange(width), drawn.randrange(height)
        w, h = drawn.randrange(30, 130), drawn.randrange(30, 130)
        shade = drawn.randrange(20, 235)
        draw.ellipse((x - w, y - h, x + w, y + h), fill=(shade, shade, shade // 2))
    return image


def brushwork(number: int, size: tuple[int, int] = (960, 720)) -> Image.Image:
    """Return a landscape with the strokes of a brush, which are details to recognize
    it by."""
    drawn = random.Random(number)
    image = landscape(number, size)
    draw = ImageDraw.Draw(image)
    for _ in range(500):
        x, y = drawn.randrange(size[0]), drawn.randrange(size[1])
        end = (x + drawn.randrange(-40, 40), y + drawn.randrange(-25, 25))
        shade = drawn.randrange(20, 235)
        color = (shade, drawn.randrange(20, 235), shade // 2)
        draw.line(((x, y), end), fill=color, width=drawn.randrange(3, 14))
    return image


def as_file(image: Image.Image, kind: str = "JPEG", quality: int = 85) -> bytes:
    """Return a picture as the content of a file."""
    content = BytesIO()
    image.save(content, format=kind, quality=quality)
    return content.getvalue()
