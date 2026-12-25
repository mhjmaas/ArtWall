"""Works of a chosen shape, and asking what they start with on a Frame."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from support.frame_requests import wait_until, works

SHADOWBOX_POLAR = {"type": "shadowbox", "color": "polar"}
WIDE_NAVY = {"type": "modernwide", "color": "navy"}


def add_works(
    client: TestClient,
    settings: Settings,
    specs: list[tuple[str, int, int, int | None]],
) -> dict[str, str]:
    """Add works, each a file name, a width, a height, and an orientation mark, and
    return their IDs by title."""
    for index, (name, width, height, orientation) in enumerate(specs):
        # A color of its own, because identical files are one artwork.
        image = Image.new("RGB", (width, height), (200 + index, 60, 40))
        exif = Image.Exif()
        if orientation is not None:
            exif[0x0112] = orientation
        image.save(settings.art_root / name, exif=exif)
    client.post("/api/rescan")
    titles = {name.rsplit(".", 1)[0] for name, *_ in specs}

    def ids() -> dict[str, str]:
        return {one["title"]: one["id"] for one in works(client)}

    wait_until(lambda: titles <= ids().keys(), "the new works", timeout=10)
    return ids()


def add_work(
    client: TestClient,
    settings: Settings,
    name: str,
    width: int,
    height: int,
    orientation: int | None = None,
) -> str:
    """Add one work, and return its ID."""
    ids = add_works(client, settings, [(name, width, height, orientation)])
    return ids[name.rsplit(".", 1)[0]]


def sender_of(
    client: TestClient, frame_id: str | None = None, artwork_id: str | None = None
) -> dict[str, Any]:
    """Return what the API tells of the mats of a Frame, for a work or without one."""
    asked = {"frame": frame_id, "artwork": artwork_id}
    params = {name: value for name, value in asked.items() if value}
    response = client.get("/api/sender", params=params)
    assert response.status_code == 200, response.text
    told: dict[str, Any] = response.json()
    return told
