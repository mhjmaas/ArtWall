"""Public API coverage for the wall in another language: a section and a filter stay what
they were after a switch, and a text in another language than Artwall's tells its own."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.artist_names import call_artist
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.language_requests import speak
from support.list_requests import add, lists, search

DAWN = "Albums/Dawn.jpg"


@pytest.fixture
def wall(client: TestClient) -> TestClient:
    """Three works, whose tags and styles come in another order in Dutch."""
    save(client, {"tags": ["harbour", "Picnics"], "style": "Baroque"})
    save(client, {"tags": ["harbour"], "style": "Symbolism"}, BLUE_RAY)
    save(client, {"tags": ["evening"], "style": "Dutch Golden Age"}, DAWN)
    return client


def sections(client: TestClient, **params: object) -> dict[str, Any]:
    response = client.get("/api/art/sections", params=params)
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def keys(client: TestClient, group: str) -> dict[str, str]:
    """Return the names of the sections by their keys, in the order of the wall."""
    found = sections(client, group=group)["sections"]
    return {one["key"]: one["name"] for one in found}


@pytest.mark.parametrize("group", ["style", "tag", "collection"])
def test_a_section_keeps_its_key(wall: TestClient, group: str) -> None:
    add(wall, "collections", "Boats")
    save(wall, {"collections": ["Boats"]})
    before = keys(wall, group)

    speak(wall, "nl")

    after = keys(wall, group)
    assert after.keys() == before.keys()
    if group != "collection":
        assert list(after.values()) != list(before.values())


def test_a_work_is_found_in_the_section_that_it_was_in(wall: TestClient) -> None:
    """Its section has another name, and is somewhere else on the wall."""
    english = {name: key for key, name in keys(wall, "tag").items()}
    asked = {
        "group": "tag",
        "id": detail(wall)["id"],
        "section": english["harbour"],
    }

    speak(wall, "nl")

    place = wall.get("/api/art/position", params=asked).json()["position"]
    hung = [
        name
        for one in sections(wall, group="tag")["sections"]
        for name in [one["name"]] * one["count"]
    ]
    assert hung[place] == "haven"


def test_filters_tell_what_they_are_called_now(wall: TestClient) -> None:
    """So that a page can go on with them under their new names."""
    save(wall, {"artist": "Hieronymus Bosch", "collections": ["Boats"]})
    call_artist(wall, "Hieronymus Bosch", nl="Jheronimus Bosch")
    asked = {
        "tag": ["harbour", "Picnics", "Nowhere"],
        "style": ["Baroque", "~none"],
        "artist": "Hieronymus Bosch",
        "collection": ["sidecar:Boats", "saved-search:harbour"],
    }
    search(wall, "harbour", tags=["harbour"])
    assert sections(wall, **asked)["renamed"] == {}

    speak(wall, "nl")

    found = sections(wall, **asked)
    assert found["renamed"] == {
        "tag": {"harbour": "haven"},
        "style": {"Baroque": "Barok"},
        "artist": {"Hieronymus Bosch": "Jheronimus Bosch"},
    }
    now = {**asked, "tag": "haven", "style": "Barok", "artist": "Jheronimus Bosch"}
    assert sections(wall, **now)["renamed"] == {}
    assert sections(wall, **now)["sections"] == found["sections"]


def test_another_spelling_is_not_another_name(wall: TestClient) -> None:
    assert sections(wall, tag="  HARBOUR ")["renamed"] == {}


def test_a_filter_keeps_a_name_that_now_means_another_entry(wall: TestClient) -> None:
    """Both show the same name in Dutch, which can only find the older one."""
    save(wall, {"artist": "Hieronymus Bosch"})
    save(wall, {"artist": "Jan Steen"}, BLUE_RAY)
    for artist in ("Hieronymus Bosch", "Jan Steen"):
        call_artist(wall, artist, nl="Jheronimus Bosch")

    speak(wall, "nl")

    asked = {
        artist: sections(wall, group="artist", artist=artist)
        for artist in ("Hieronymus Bosch", "Jan Steen")
    }
    now = {name: one["renamed"]["artist"][name] for name, one in asked.items()}
    assert now["Hieronymus Bosch"] == "Jheronimus Bosch"
    name, _, entry_id = now["Jan Steen"].partition("~")
    assert name == "Jheronimus Bosch"
    assert entry_id == asked["Jan Steen"]["sections"][0]["key"]
    found = [one["sections"][0]["key"] for one in asked.values()]
    assert len(set(found)) == 2


def test_a_work_tells_the_language_of_its_title(wall: TestClient) -> None:
    """That of the text that shows, also when it is not the one of Artwall."""
    save(wall, {"title": "The Harbour"})

    def languages() -> dict[str, str]:
        items = wall.get("/api/art").json()["items"]
        return {one["relative_path"]: one["title_language"] for one in items}

    speak(wall, "nl")
    assert languages()[SUNSET] == detail(wall)["title_language"] == "en"
    # Nobody told the language of the name of a file.
    assert languages()[DAWN] == "und"

    save(wall, {"title": "De haven"})
    assert languages()[SUNSET] == detail(wall)["title_language"] == "nl"


def test_names_without_one_in_the_language_tell_theirs(wall: TestClient) -> None:
    """Artwall brings the others in every language. The names of artists are left out,
    because people are called the same in most."""
    save(wall, {"artist": "Jan Steen", "collections": ["Boats"]})
    assert detail(wall)["names_in_other_languages"] == {}

    speak(wall, "nl")

    others = {"Picnics": "en", "Boats": "en"}
    assert detail(wall)["names_in_other_languages"] == others
    told = {
        one["name"]: one["language"]
        for entries in lists(wall).values()
        for one in entries
        if one["language"]
    }
    assert told == others
    options = wall.get("/api/art/options").json()
    assert options["names_in_other_languages"] == others
    for group, name in (("tag", "Picnics"), ("collection", "Boats")):
        found = sections(wall, group=group)["sections"]
        told = {one["name"]: one["language"] for one in found if one["language"]}
        assert told == {name: "en"}


def test_options_tell_the_names_that_mean_another_one(wall: TestClient) -> None:
    """So that a form knows a style that was chosen before a switch."""
    speak(wall, "nl")

    other = wall.get("/api/art/options").json()["other_names"]
    assert other["styles"]["Baroque"] == "Barok"
    assert other["tags"]["harbour"] == "haven"
    # The same in both.
    assert "Rococo" not in other["styles"]
    assert other["collections"] == {}
