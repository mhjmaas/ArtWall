"""Pictures that hang already in another file, and what Artwall says of them."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from support.paintings import as_file
from support.pictures_to_add import ADDRESS, sent


def prints_file(settings: Settings) -> Path:
    """Return where Artwall keeps the prints of the user's own works."""
    return settings.data_dir / "prints.sqlite3"


def prints(settings: Settings) -> dict[str, bytes]:
    """Return the prints by the hash of what they are of. An empty one is of a picture
    that cannot be read."""
    path = prints_file(settings)
    if not path.exists():
        return {}
    with closing(sqlite3.connect(path)) as connection:
        try:
            return dict(connection.execute("SELECT sha256, print FROM prints"))
        except sqlite3.DatabaseError:  # It is just being made.
            return {}


def wait_for_prints(
    settings: Settings, is_right: int | Callable[[dict[str, bytes]], bool]
) -> dict[str, bytes]:
    """Wait until there are so many prints, or until they are as asked."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        found = prints(settings)
        if len(found) == is_right if isinstance(is_right, int) else is_right(found):
            return found
        time.sleep(0.01)
    raise AssertionError(f"The prints are not right: {len(found)}")


def hang(art_root: Path, name: str, image: Image.Image, **saving: Any) -> bytes:
    """Put a picture in the art root, and return its file."""
    path = art_root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, **saving)
    return path.read_bytes()


def works_like(client: TestClient, id: str, **asked: str) -> list[dict[str, Any]]:
    """Wait for the works that a picture to add shows too."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        answer = client.get(f"{ADDRESS}/{id}/alike", params=asked)
        assert answer.status_code == 200, answer.text
        told = answer.json()
        if told["done"]:
            works: list[dict[str, Any]] = told["works"]
            return works
        assert told["works"] == []
    raise AssertionError("There was no answer")


def titles_like(client: TestClient, image: Image.Image, **saving: Any) -> list[str]:
    """Send a picture, and return the titles of the works that it shows too."""
    id = sent(client, as_file(image, **saving))["id"]
    return [work["title"] for work in works_like(client, id)]
