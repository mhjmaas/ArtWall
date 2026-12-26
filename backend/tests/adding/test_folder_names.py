"""The name of a new folder: what becomes of what a user types, and what is there."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.adding import folders as folders_module
from artwall.adding.names import cleaned_folder
from artwall.core.config import Settings
from support.client import rescan
from support.files import make_image
from support.pictures_to_add import folder_named, folders

SKIPPED = (
    "Artwall skips folders with this name, so the picture would never hang. Choose"
    " another name."
)
UNUSABLE = "A folder cannot be called this. Use letters or numbers."


@pytest.mark.parametrize(
    ("typed", "becomes"),
    [
        ("Paul Klee", "Paul Klee"),
        ("AC/DC", "AC-DC"),
        ("Blue: Period", "Blue - Period"),
        ("  Two   spaces ", "Two spaces"),
        (".hidden", "hidden"),
        ("St. Remy", "St. Remy"),
        ("Vol. 2.jpg", "Vol. 2.jpg"),
        ("CON", "_CON"),
        ("Cafe\u0301", "Café"),
        # What goes can leave an accent beside its letter.
        ("Cafe\x00\u0301", "Café"),
        ("../../etc", "-..-etc"),
        ("???", ""),
        ("..", ""),
        (" ", ""),
        ("é" * 200, "é" * 127),
    ],
)
def test_a_name_is_cleaned_as_that_of_a_file(typed: str, becomes: str) -> None:
    assert cleaned_folder(typed) == becomes
    # The page sends back what it was told, which has to stay the same.
    assert cleaned_folder(becomes) == becomes


def test_a_name_for_a_new_folder(client: TestClient, settings: Settings) -> None:
    assert folder_named(client, "Albums", "AC/DC") == {
        "name": "AC-DC",
        "problem": None,
        "folder": {"path": "Albums/AC-DC", "count": 0, "mark": None, "kind": None},
        "is_new": True,
    }
    assert folder_named(client, "", "Klee")["folder"]["path"] == "Klee"
    # Asking makes nothing.
    assert "Klee" not in folders(client)
    assert not (settings.art_root / "Albums" / "AC-DC").exists()


@pytest.mark.parametrize("typed", ["thumbs", "Thumbnails", ".thumbs", "__THUMBNAILS__"])
def test_a_name_that_scans_skip(client: TestClient, typed: str) -> None:
    told = folder_named(client, "Albums", typed)
    assert (told["problem"], told["folder"]) == (SKIPPED, None)


@pytest.mark.parametrize("typed", ["???", "..", "", "Dawn.jpg", "dawn.JPG", "linked"])
def test_a_name_that_cannot_be_used(
    client: TestClient, settings: Settings, typed: str
) -> None:
    """Also that of a file, and of a link."""
    albums = settings.art_root / "Albums"
    (albums / "Linked").symlink_to(albums / "Nested")
    told = folder_named(client, "Albums", typed)
    assert (told["problem"], told["folder"]) == (UNUSABLE, None)


@pytest.mark.parametrize("form", ["NFC", "NFD"])
@pytest.mark.parametrize("typed", ["Café Rouge", "CAFÉ rouge", "café rouge"])
def test_a_name_that_is_there_already(
    client: TestClient, settings: Settings, form: str, typed: str
) -> None:
    """In either form of its accents, on the disk and as it is typed."""
    there = unicodedata.normalize(form, "Café Rouge")
    make_image(settings.art_root / "Albums" / there / "Cup.jpg", (4, 5, 6))
    rescan(client)
    for one in (typed, unicodedata.normalize("NFD", typed)):
        told = folder_named(client, "Albums", one)
        assert told["name"] == "Café Rouge"
        assert told["is_new"] is False
        assert told["folder"] == folders(client)["Albums/Café Rouge"]
        assert told["folder"]["count"] == 1


@pytest.mark.parametrize("name", ["Warhol Inc.", "What If?", "Two  spaces", ".Klee"])
def test_a_folder_that_no_new_one_could_be_called(
    client: TestClient, settings: Settings, name: str
) -> None:
    """It is there all the same, unless scans skip it."""
    (settings.art_root / name).mkdir()
    told = folder_named(client, "", name)
    is_hidden = name.startswith(".")
    assert told["is_new"] is is_hidden
    assert told["folder"]["path"] == ("Klee" if is_hidden else name)


def test_a_disk_that_tells_capitals_apart(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The very name goes first, and any folder before a file."""
    albums = settings.art_root / "Albums"
    there = {"PAUL KLEE": True, "Paul Klee": True, "monet": False, "Monet": True}

    class Entry:
        def __init__(self, name: str) -> None:
            self.name = name

        def is_symlink(self) -> bool:
            return False

        def is_dir(self) -> bool:
            return there[self.name]

    def list_folder(folder: Path) -> list[Entry]:
        assert folder == albums.resolve()
        return [Entry(name) for name in there]

    monkeypatch.setattr(folders_module, "list_folder", list_folder)
    assert folder_named(client, "Albums", "Paul Klee")["name"] == "Paul Klee"
    assert folder_named(client, "Albums", "PAUL KLEE")["name"] == "PAUL KLEE"
    assert folder_named(client, "Albums", "monet")["name"] == "Monet"


def test_the_folder_around_it_is_gone(client: TestClient) -> None:
    answer = folder_named(client, "Mauritshuis", "Vermeer", status=409)
    assert answer["detail"]["kind"] == "folder-gone"
    assert answer["detail"]["message"].startswith("“Mauritshuis” is not there now.")
