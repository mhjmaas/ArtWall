"""A picture whose form is in another language than Artwall: a new one, and one of a
missing work that comes back."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.artist_names import call_artist
from support.client import rescan
from support.edit_requests import BLUE_RAY, detail
from support.edit_requests import save as edit
from support.language_requests import speak
from support.pictures_to_add import (
    ADDRESS,
    described,
    lose,
    mark,
    name_for,
    picture,
    put,
    saved,
    sent,
)
from support.work_texts import titled


def test_what_a_user_types_is_in_the_language_of_the_form(client: TestClient) -> None:
    """What the picture told is in one that nobody knows, and stays below it."""
    id = sent(client, described("At Sea", "Ada Painter"))["id"]
    typed = {"title": "Op zee", "description": "Een vuurtoren.", "language": "nl"}

    work = saved(client, id, **typed)["artwork"]

    assert (work["title"], work["description"]) == ("Op zee", "Een vuurtoren.")
    path = work["relative_path"]
    assert titled(client, path) == {"nl": "Op zee", "und": "At Sea"}
    assert work["texts"]["description"]["language"] == "nl"


def test_the_file_is_named_in_the_language_of_the_form_for_good(
    client: TestClient,
) -> None:
    id = sent(client, described("At Sea", "Ada Painter"))["id"]
    work = saved(client, id, title="Op zee", language="nl")["artwork"]
    assert work["filename"] == "Ada Painter - Op zee.jpg"
    edit(client, {"title": "At the sea"}, work["relative_path"])
    assert detail(client, work["relative_path"])["title"] == "At the sea"


@pytest.fixture
def lost_in_two_languages(client: TestClient, art_root: Path) -> bytes:
    """A missing work with a title, and an artist, in English and in Dutch."""
    mark(client, "", "art")
    (art_root / BLUE_RAY).write_bytes(picture("PNG"))
    rescan(client)
    names = {"title": "The Night Watch", "artist": "Hieronymus Bosch"}
    edit(client, names, BLUE_RAY)
    call_artist(client, "Hieronymus Bosch", nl="Jheronimus Bosch")
    edit(client, {"title": "De Nachtwacht", "language": "nl"}, BLUE_RAY)
    return lose(client, art_root, BLUE_RAY)


def test_a_form_in_another_language_has_the_work_and_names_the_file_in_it(
    client: TestClient, lost_in_two_languages: bytes
) -> None:
    """Somebody switched to English since the form was opened in Dutch."""
    id = sent(client, lost_in_two_languages)["id"]
    asked = client.get(f"{ADDRESS}/{id}", params={"language": "nl"}).json()
    work = asked["known"]["artwork"]
    assert (work["title"], work["artist"]) == ("De Nachtwacht", "Jheronimus Bosch")
    name = "Jheronimus Bosch - De Nachtwacht.png"
    assert name_for(client, id, language="nl")["name"] == name

    changes = {"description": "Een compagnie.", "language": "nl"}
    back = put(client, id, folder="Albums", details=changes).json()["artwork"]

    assert back["filename"] == name
    assert (back["title"], back["artist"]) == ("The Night Watch", "Hieronymus Bosch")
    speak(client, "nl")
    again = detail(client, back["relative_path"])
    assert (again["title"], again["filename"]) == ("De Nachtwacht", name)


def test_a_picture_is_told_in_the_language_in_which_it_was_chosen(
    client: TestClient, lost_in_two_languages: bytes
) -> None:
    params = {"name": "Harbor.png", "language": "nl"}
    answer = client.post(ADDRESS, params=params, content=lost_in_two_languages)
    assert answer.json()["known"]["artwork"]["title"] == "De Nachtwacht"


def test_an_emptied_title_names_the_file_by_the_one_that_shows_next(
    client: TestClient, lost_in_two_languages: bytes
) -> None:
    id = sent(client, lost_in_two_languages)["id"]
    typed = {"title": "", "artist": "Jheronimus Bosch", "language": "nl"}
    name = "Jheronimus Bosch - The Night Watch.png"
    assert name_for(client, id, **typed)["name"] == name

    changes = {"title": "", "language": "nl"}
    back = put(client, id, folder="Albums", details=changes).json()["artwork"]

    assert (back["filename"], back["title"]) == (name, "The Night Watch")
