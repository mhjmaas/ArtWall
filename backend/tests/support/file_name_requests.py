"""Art that is named as many people name it, and the switch for reading such names."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from support.files import make_image


def hang_named(art_root: Path, *names: str) -> None:
    """Add pictures that all differ, with these file names, to the Named folder."""
    folder = art_root / "Named"
    taken = len(list(folder.glob("*"))) if folder.exists() else 0
    for index, name in enumerate(names, taken):
        make_image(folder / name, (index % 250, 200, index // 250))


def hang_paintings(art_root: Path, count: int = 20) -> None:
    """Add as many pictures by one artist, named as in "Artist - Title (1901).png"."""
    hang_named(
        art_root,
        *(f"Paul Klee - Garden {index:03} (1901).png" for index in range(count)),
    )


def file_names(client: TestClient) -> dict[str, Any]:
    """Return whether names are read, and how many pictures are named so."""
    response = client.get("/api/file-names")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def switch(client: TestClient, on: bool) -> dict[str, Any]:
    """Switch the reading of names on or off, and return what the API answers."""
    response = client.put("/api/file-names", json={"read": on})
    assert response.status_code == 200, response.text
    switched: dict[str, Any] = response.json()
    assert switched == file_names(client)
    return switched


def named(client: TestClient, name: str) -> tuple[str, str | None, int | None]:
    """Return the title, artist, and year of a picture in the Named folder."""
    page = client.get("/api/art", params={"limit": 100}).json()
    [work] = [one for one in page["items"] if one["relative_path"] == f"Named/{name}"]
    return work["title"], work["artist"], work["year"]
