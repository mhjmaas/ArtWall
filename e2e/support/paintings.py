"""Pictures that look like paintings, with enough strokes to recognize each by."""

from __future__ import annotations

import random
from io import BytesIO

from PIL import Image, ImageDraw


def painting(number: int, size: tuple[int, int] = (960, 720)) -> Image.Image:
    """Return a picture with strokes that differ by the number."""
    drawn = random.Random(number)
    image = Image.new("RGB", size, (170, 195, 220))
    draw = ImageDraw.Draw(image)
    for _ in range(500):
        x, y = drawn.randrange(size[0]), drawn.randrange(size[1])
        end = (x + drawn.randrange(-40, 40), y + drawn.randrange(-25, 25))
        color = tuple(drawn.randrange(20, 235) for _ in range(3))
        draw.line(((x, y), end), fill=color, width=drawn.randrange(3, 14))
    return image


def as_jpeg(image: Image.Image, quality: int = 85) -> bytes:
    """Return a picture as the content of a file."""
    content = BytesIO()
    image.save(content, "JPEG", quality=quality)
    return content.getvalue()
