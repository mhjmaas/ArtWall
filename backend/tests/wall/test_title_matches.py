"""The works that have the words of a search in a title, as the filter drawer lists
them."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.artist_names import call_artist
from support.edit_requests import BLUE_RAY, SUNSET, save
from support.language_requests import speak

DAWN = "Albums/Dawn.jpg"
NIGHT_WATCH = ("The Night Watch", "en")
NACHTWACHT = ("De Nachtwacht", "nl")


@pytest.fixture
def gallery(client: TestClient) -> TestClient:
    """The Night Watch, by an artist with another name in each language."""
    save(client, {"title": "The Night Watch", "artist": "Hieronymus Rembrandt"})
    save(client, {"title": "De Nachtwacht", "language": "nl"})
    call_artist(client, "Hieronymus Rembrandt", nl="Jheronimus Rembrandt")
    return client


def titles(client: TestClient, words: str, **params: Any) -> dict[str, Any]:
    answer = client.get("/api/art/titles", params={"title": words, **params})
    assert answer.status_code == 200, answer.text
    found: dict[str, Any] = answer.json()
    return found


def matches(
    client: TestClient, words: str, **params: Any
) -> list[tuple[str, tuple[str, str] | None]]:
    """Return the titles that show, each with the one that has the words."""
    return [
        (one["title"], (other := one["matched_title"]) and tuple(other.values()))
        for one in titles(client, words, **params)["items"]
    ]


@pytest.mark.parametrize(
    ("words", "in_english", "in_dutch"),
    [
        ("Night Watch", None, NIGHT_WATCH),
        ("nachtwacht", NACHTWACHT, None),
        # The artist is not on the row, and a name of theirs is no title.
        ("Rembrandt nachtwacht", NACHTWACHT, None),
        ("jheronimus NIGHT watch", None, NIGHT_WATCH),
        ("de night", NACHTWACHT, NIGHT_WATCH),
    ],
)
def test_the_title_that_has_the_words_is_told_when_it_does_not_show(
    gallery: TestClient,
    words: str,
    in_english: tuple[str, str] | None,
    in_dutch: tuple[str, str] | None,
) -> None:
    assert matches(gallery, words) == [("The Night Watch", in_english)]
    speak(gallery, "nl")
    assert matches(gallery, words) == [("De Nachtwacht", in_dutch)]


def test_an_artist_alone_finds_no_titles(gallery: TestClient) -> None:
    """They are among the artists, and the wall shows their works."""
    save(gallery, {"title": "Rembrandt himself"}, DAWN)
    assert matches(gallery, "rembrandt") == [("Rembrandt himself", None)]
    assert matches(gallery, "rembrandt hieronymus") == []

    # The artist has the word too, but it is a title that is found.
    save(gallery, {"title": "Rembrandt zelf", "language": "nl"})
    assert matches(gallery, "rembrandt") == [
        ("Rembrandt himself", None),
        ("The Night Watch", ("Rembrandt zelf", "nl")),
    ]


@pytest.mark.parametrize("words", ["van gogh", "vincent van gogh"])
def test_the_name_of_an_artist_finds_only_titles_that_have_it(
    client: TestClient, words: str
) -> None:
    """Also where a title of theirs has a word of it by chance."""
    save(client, {"title": "Avenue in Advance", "artist": "Vincent van Gogh"}, DAWN)
    save(client, {"title": "Pavane", "artist": "Vincent van Gogh"}, BLUE_RAY)
    gauguin = {"title": "Chair of Vincent van Gogh", "artist": "Paul Gauguin"}
    save(client, gauguin)
    assert matches(client, words) == [("Chair of Vincent van Gogh", None)]
    # One word that is not the artist's is enough to find the rest by their name.
    assert matches(client, f"{words} advance") == [("Avenue in Advance", None)]


def test_a_title_with_the_artists_name_is_told_when_it_does_not_show(
    client: TestClient,
) -> None:
    save(client, {"title": "View of the Rhine", "artist": "Rembrandt van Rijn"})
    save(client, {"title": "Gezicht op de Rijn", "language": "nl"})
    assert matches(client, "rembrandt rijn") == []
    assert matches(client, "rembrandt gezicht rijn") == [
        ("View of the Rhine", ("Gezicht op de Rijn", "nl"))
    ]
    assert matches(client, "rijn") == [
        ("View of the Rhine", ("Gezicht op de Rijn", "nl"))
    ]
    save(client, {"title": "Rembrandt van Rijn zelf", "language": "nl"})
    assert matches(client, "rembrandt rijn") == [
        ("View of the Rhine", ("Rembrandt van Rijn zelf", "nl"))
    ]


def test_titles_on_the_screen_come_first_and_else_the_order_stays(
    client: TestClient,
) -> None:
    both = {
        DAWN: ("Lake", "Water"),
        SUNSET: ("Below", "Onder water"),
        BLUE_RAY: ("Waterfall", "Waterval"),
    }
    for path, (english, dutch) in both.items():
        save(client, {"title": english, "language": "en"}, path)
        save(client, {"title": dutch, "language": "nl"}, path)

    in_order = [
        ("Waterfall", None),
        ("Lake", ("Water", "nl")),
        ("Below", ("Onder water", "nl")),
    ]
    assert matches(client, "water") == in_order
    assert matches(client, "water", limit=2) == in_order[:2]
    assert matches(client, "water", limit=1) == in_order[:1]
    assert titles(client, "water", limit=1)["total"] == 3

    speak(client, "nl")
    assert matches(client, "water") == [
        ("Water", None),
        ("Onder water", None),
        ("Waterval", None),
    ]


def test_a_misspelled_word_finds_titles_as_the_wall_does(gallery: TestClient) -> None:
    """It is told, so that the browser looks for its options in the same way."""
    assert matches(gallery, "nihgt") == [("The Night Watch", None)]
    assert matches(gallery, "nachtwahct") == [("The Night Watch", NACHTWACHT)]
    assert matches(gallery, "rembrant nihgt") == [("The Night Watch", None)]
    # The artist alone finds no titles, however the name is spelled.
    assert matches(gallery, "rembrant") == []

    assert titles(gallery, "rembrant night")["misspelled"] == ["rembrant"]
    assert titles(gallery, "zzzzzz")["misspelled"] == ["zzzzzz"]
    assert titles(gallery, " ")["misspelled"] == []


def test_filters_narrow_the_titles(gallery: TestClient) -> None:
    save(gallery, {"title": "Night"}, DAWN)
    assert len(matches(gallery, "night")) == 2
    found = matches(gallery, "night", artist="Hieronymus Rembrandt")
    assert found == [("The Night Watch", None)]
    refused = gallery.get(
        "/api/art/titles", params={"title": "a", "collection": "nowhere:A"}
    )
    assert refused.status_code == 422


def test_without_words_there_is_nothing_to_find(gallery: TestClient) -> None:
    """Every title has them, and the wall lists those."""
    assert titles(gallery, " ")["items"] == []
