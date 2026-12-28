"""A work whose title is from the name of a file outside the art folders, which the
Curator may not know."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from support.by_artist import (
    RIGHT_TITLE,
    WRONG_TITLE,
    listing,
    looking,
    saving_listed,
)
from support.client import rescan
from support.copies import copy_to
from support.curating import curated, details
from support.files import make_image
from support.scripted_model import Script


def test_a_title_from_a_name_outside_the_art_folders_is_not_told(
    client: TestClient, scripts: list[Script], winter: str, art_root: Path
) -> None:
    """Not in the notes, nor by accepting a result with that title without a look."""
    hidden, scan = f"Downloads/{RIGHT_TITLE}.jpg", "Seascapes/IMG 5.jpg"
    copy_to(art_root, f"Seascapes/{WRONG_TITLE}.jpg", hidden, scan)
    (art_root / "Seascapes" / f"{WRONG_TITLE}.jpg").unlink()
    make_image(art_root / "Seascapes" / f"{WRONG_TITLE}.jpg", (1, 2, 3))
    rescan(client)
    # As new art, which gets its title from the first file.
    (art_root / hidden).rename(art_root / "Downloads" / "away.txt")
    (art_root / scan).rename(art_root / "Seascapes" / "away.txt")
    rescan(client)
    told = {"works": 1, "copies": 0}
    assert client.delete("/api/scan/missing", params=told).is_success
    (art_root / "Downloads" / "away.txt").rename(art_root / hidden)
    (art_root / "Seascapes" / "away.txt").rename(art_root / scan)
    rescan(client)
    assert details(client, winter)["title"] == RIGHT_TITLE
    script = Script(
        [
            listing(like=winter),
            saving_listed(),
            looking(winter),
            saving_listed(),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    assert "Look at both pictures first" in script.answers[1]["problem"]
    [about_title] = details(client, winter)["artwalls_notes"]
    assert about_title["code"] == "file-calls-it-otherwise"
    assert about_title["values"]["own"] == "IMG 5"
