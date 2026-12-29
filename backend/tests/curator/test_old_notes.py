"""What the Curator wrote before something was hidden from it, and may not tell its
model again."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Text
from artwall.curator.curator import Curator
from support.client import rescan
from support.curator_runs import artwork_id, mark_folders
from support.edit_requests import detail, save
from support.files import make_image
from support.tool_answers import answers
from support.work_texts import give_texts

SIGNAC = "By Artist/Signac/Paul Signac - La Rochelle.jpg"


def noted(client: TestClient, notes: str) -> str | None:
    """Give a work these notes, and return those that the Curator may know."""
    give_texts(client, "notes", SIGNAC, en=Text(notes, CURATOR))
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    known: ArtworkRecord = catalog.curators_art.find(detail(client, SIGNAC)["id"])
    return known.curators_notes


TEXTS = json.loads(
    (Path(__file__).parent / "texts" / "old_notes.json").read_text(encoding="utf-8")
)
HIDDEN = {
    "Neon Dreams/One.png": {"title": "Neon Cat", "artist": "Zoé Vector"},
    "Robots/2024/IMG_2041.png": {"artist": "Jan van der Pixel"},
    "AI images/Signac/neon cat.png": {},
    "AI images/Van Gogh/Two.png": {},
    "Family photos/Grandma dancing at the wedding.png": {},
    "New/Beach.png": {"artist": "Jan Boat"},
    "Other/2024/Sunset.png": {},
}
"""The pictures that a user hid, with what the user filled in."""
ART = {
    "Seascapes/Boat.png": {"artist": "Jan Boat"},
    "Seascapes/Harvest.png": {"artist": "Vincent van Gogh"},
}


@pytest.fixture
def hanging(client: TestClient, art_root: Path) -> TestClient:
    """An Artwall with all of those, of which nothing is hidden yet."""
    works = {**HIDDEN, **ART}
    for number, path in enumerate(works):
        make_image(art_root / path, (9 * number, 60, 90))
    rescan(client)
    mark_folders(client, {path.partition("/")[0]: "art" for path in works})
    for path, details in works.items():
        if details:
            save(client, details, path)
    return client


def hide(client: TestClient) -> None:
    folders = {path.partition("/")[0] for path in HIDDEN}
    mark_folders(client, dict.fromkeys(folders, "ai-image"))


@pytest.mark.parametrize("notes", TEXTS["held back"])
def test_it_never_hears_what_is_hidden_in_its_own_notes(
    hanging: TestClient, curator: Curator, notes: str
) -> None:
    """A folder, a picture in it, and an artist who is only there."""
    assert noted(hanging, notes) == notes

    hide(hanging)

    assert noted(hanging, notes) is None
    assert detail(hanging, SIGNAC)["curators_notes"] == notes
    work = artwork_id(hanging, "Paul Signac - La Rochelle.jpg")
    [told] = answers(curator, [("read_artwork", {"id": work})])
    assert told["notes"] is None


@pytest.mark.parametrize("notes", TEXTS["told"])
def test_a_note_that_names_nothing_hidden_is_told(
    hanging: TestClient, notes: str
) -> None:
    """A folder is often called by a word that says nothing, or after an artist of the
    art, and a short title is also what an ordinary sentence says."""
    hide(hanging)

    assert noted(hanging, notes) == notes


def test_a_folder_after_an_artist_still_counts_with_the_one_around_it(
    hanging: TestClient,
) -> None:
    hide(hanging)

    assert noted(hanging, "It was in AI images/Van Gogh before.") is None
