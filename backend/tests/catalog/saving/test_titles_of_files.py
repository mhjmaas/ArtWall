"""What becomes of the title that a file gives when the Curator finds a match."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import FILE, Origin
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from support.edit_requests import detail, save
from support.fake_source import Museum
from support.language_requests import speak
from support.lookup_requests import find_bedroom
from support.pictures_to_add import mark
from support.work_texts import give_texts, stored_texts, titled


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    """Only art is curated."""
    mark(client, "Albums", "art")


@pytest.mark.parametrize("language_told", ["en", "nl"])
@pytest.mark.parametrize("title", ["Slaapkamer", "Bedroom"])
def test_a_match_never_drops_a_title_that_a_sidecar_tells_in_another_language(
    client: TestClient, language_told: str, title: str
) -> None:
    """It goes on to show where it did, also before a title of the match whose language
    nobody knows. Nothing else has the words of a sidecar."""
    of_file = Text("Van Gogh's room", FILE)
    give_texts(client, "title", **{language_told: of_file})
    matches = {
        "Slaapkamer": Origin("source", "Wikipedia", "https://de.wikipedia.org/wiki/S"),
        "Bedroom": Origin("source", "My museum", "https://museum.example/1"),
    }

    fields = {"title": (title, matches[title])}
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(
        detail(client)["id"], Curation("curated", "Found it.", fields=fields)
    )

    assert stored_texts(client, "title")[language_told] == of_file
    assert title in titled(client).values()
    if language_told == "en" or title == "Bedroom":
        assert detail(client)["title"] == of_file.text


def matched(client: TestClient, number: int, **titles: str) -> None:
    """Save a match whose source marks the languages of its titles."""
    origin = Origin("source", "Wikidata", f"https://www.wikidata.org/wiki/Q{number}")
    fields = {"title": (next(iter(titles.values())), origin)}
    found = Curation("curated", "Found it.", fields=fields, titles=titles)
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client)["id"], found)


@pytest.mark.parametrize("language", ["en", "und"])
def test_a_title_in_whose_place_a_match_has_one_comes_back_after_another(
    client: TestClient, language: str
) -> None:
    """Meanwhile it shows nowhere, and is missing in no language."""
    of_file = Text("Van Gogh's room", FILE)
    give_texts(client, "title", **{language: of_file})
    matched(client, 1, **{language: "Bedroom"})
    assert titled(client) == {language: "Bedroom"}
    assert stored_texts(client, "file-title") == {language: of_file}
    before = client.get("/api/language").json()["works_lacking"]
    speak(client, "nl")
    assert detail(client)["title"] == "Bedroom"
    speak(client, "en")
    assert client.get("/api/language").json()["works_lacking"] == before

    matched(client, 2, nl="Slaapkamer")

    assert stored_texts(client, "title")[language] == of_file
    assert stored_texts(client, "file-title") == {}


def test_a_title_that_a_user_types_over_that_of_the_file_leaves_it_there(
    client: TestClient,
) -> None:
    of_file = Text("Van Gogh's room", FILE)
    give_texts(client, "title", en=of_file)
    save(client, {"title": "The Bedroom"})
    assert titled(client) == {"en": "The Bedroom"}
    assert stored_texts(client, "file-title") == {"en": of_file}


def test_a_title_that_a_user_takes_over_leaves_that_of_the_file_there(
    client: TestClient, museum: Museum
) -> None:
    """The title that they chose goes on to show, also once the Curator finds the same
    match again."""
    of_file = Text("Van Gogh's room", FILE)
    give_texts(client, "title", en=of_file)
    found = find_bedroom(client, museum)
    save(client, {"title": found["title"], "found": {"title": found["reference"]}})
    assert detail(client)["title"] == "The Bedroom"
    assert stored_texts(client, "file-title") == {"en": of_file}

    origin = Origin(**detail(client)["origins"]["title"])
    fields = {"title": ("The Bedroom", origin)}
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(
        detail(client)["id"], Curation("curated", "Found it.", fields=fields)
    )

    assert detail(client)["title"] == "The Bedroom"
    assert of_file.text not in titled(client).values()
