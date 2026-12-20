"""Pictures that the fake museum has for its results."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from PIL import Image

from support.fake_source import Answer, Museum

PICTURE_PATH = "/pictures/6644/829f.jpg"


def settings_with_pictures(museum: Museum, **changes: object) -> dict[str, Any]:
    """Return the settings of a source whose pictures the museum has as well."""
    settings = museum.settings(**changes)
    settings["fields"]["picture"] = f"{museum.base}/pictures/{{image_id}}.jpg"
    return settings


def picture(size: tuple[int, int] = (800, 600), kind: str = "JPEG") -> Answer:
    """Return an answer with a picture."""
    content = BytesIO()
    Image.new("RGB", size, (40, 90, 160)).save(content, format=kind)
    return Answer(content.getvalue(), headers={"Content-Type": "image/jpeg"})
