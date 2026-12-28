"""A missing work that comes back by a form in another language than Artwall is in."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.artist_names import call_artist
from support.client import rescan
from support.edit_requests import BLUE_RAY, detail
from support.edit_requests import save as edit
from support.language_requests import speak
from support.pictures_to_add import ADDRESS, lose, mark, name_for, picture, put, sent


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
