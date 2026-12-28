"""Finding works by their titles and the names of their artist in every language."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, FILE, USER
from artwall.artworks.texts import Text
from support.artist_names import call_artist
from support.client import ClientFactory
from support.edit_requests import SUNSET, save
from support.language_requests import speak
from support.work_texts import give_texts

DAWN = "Albums/Dawn.jpg"


@pytest.fixture
def gallery(client: TestClient) -> TestClient:
    """The Night Watch, by an artist with another name in each language, and a work that
    has a title in English alone."""
    named = {"title": "The Night Watch", "artist": "Hieronymus Rembrandt"}
    save(client, {**named, "language": "en"})
    save(client, {"title": "De Nachtwacht", "language": "nl"})
    call_artist(client, "Hieronymus Rembrandt", nl="Jheronimus Rembrandt")
    save(client, {"title": "The Watch", "language": "en"}, DAWN)
    return client


def found(client: TestClient, **params: object) -> list[str]:
    """Return the paths of the works that match, in the order of the wall."""
    answer = client.get("/api/art", params=params)
    assert answer.status_code == 200, answer.text
    return [one["relative_path"] for one in answer.json()["items"]]


@pytest.mark.parametrize("language", ["en", "nl"])
@pytest.mark.parametrize(
    "words",
    [
        "Night Watch",
        "nachtwacht",
        "Rembrandt nachtwacht",
        "Rembrandt night watch",
        # Each word can be found in another language.
        "Jheronimus night",
        "hieronymus NACHTWACHT",
        "night nachtwacht",
    ],
)
def test_the_same_words_find_a_work_in_both_languages(
    gallery: TestClient, language: str, words: str
) -> None:
    speak(gallery, language)
    assert found(gallery, q=words) == [SUNSET]


def test_a_word_is_in_one_title_and_not_across_two(gallery: TestClient) -> None:
    assert found(gallery, q="watchde") == found(gallery, q="wachtthe") == []


def test_outdated_titles_and_those_of_no_known_language_count(
    client_factory: ClientFactory, art_root: Path
) -> None:
    sidecar = art_root / Path(SUNSET).with_suffix(".json")
    sidecar.write_text(json.dumps({"title": "Avondlicht"}), encoding="utf-8")
    with client_factory() as client:
        assert found(client, q="avondlicht") == [SUNSET]
        titles = {
            "und": Text("Avondlicht", FILE),
            "en": Text("Evening light", USER),
            "nl": Text("Schemering", CURATOR, made_from="en", outdated=True),
        }
        give_texts(client, "title", SUNSET, **titles)
        for words in ("avondlicht", "evening", "schemering"):
            assert found(client, q=words) == [SUNSET]


def test_descriptions_are_not_searched(gallery: TestClient) -> None:
    save(gallery, {"description": "Een schutterij", "language": "nl"})
    speak(gallery, "nl")
    assert found(gallery, q="schutterij") == []


def test_a_title_that_goes_is_no_longer_found(gallery: TestClient) -> None:
    save(gallery, {"title": "De compagnie", "language": "nl"})
    assert found(gallery, q="nachtwacht") == []
    assert found(gallery, q="compagnie") == found(gallery, q="night") == [SUNSET]
