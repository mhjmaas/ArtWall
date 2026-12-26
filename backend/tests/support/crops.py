"""Crops of pictures to add, and the colors that they were saved with."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image, ImageCms

from artwall.core.config import Settings
from support.pictures_to_add import cropped, saved, sent

WHOLE = {"left": 0, "top": 0, "width": 1, "height": 1}
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def as_file(image: Image.Image, format: str = "PNG", **saving: Any) -> bytes:
    """Return a file with this picture."""
    content = BytesIO()
    image.save(content, format, **saving)
    return content.getvalue()


def color_at(image: Image.Image, x: float, y: float) -> tuple[int, ...]:
    """Return the color at a place, from 0 to 1 both ways."""
    place = (int(x * image.width), int(y * image.height))
    color = image.convert("RGB").getpixel(place)
    assert isinstance(color, tuple)
    return color


def crop_of(
    client: TestClient, settings: Settings, content: bytes, **part: float
) -> Any:
    """Save a part of a picture, and return that as a picture."""
    id = sent(client, content)["id"]
    return cropped(settings, saved(client, id, crop=part)["artwork"])
