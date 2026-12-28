"""The artists that the edit form suggests while a name is typed."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.artist_names import call_artist
from support.edit_requests import BLUE_RAY, save
from support.language_requests import speak


def like(client: TestClient, typed: str) -> Any:
    response = client.get("/api/artists/like", params={"q": typed})
    assert response.status_code == 200, response.text
    return response.json()


def test_an_artist_is_found_by_another_spelling(client: TestClient) -> None:
    save(client, {"artist": "Jan Asselijn"})
    save(client, {"artist": "Claude Monet"}, BLUE_RAY)

    assert like(client, "jan assely") == {"artists": ["Jan Asselijn"]}
    assert like(client, "Jan Assel") == {"artists": []}


def test_a_changed_artist_is_followed(client: TestClient) -> None:
    save(client, {"artist": "Jan Asselijn"})
    assert like(client, "Asselyn")["artists"] == ["Jan Asselijn"]

    save(client, {"artist": "Jan Steen"})

    assert like(client, "Asselyn")["artists"] == []


def test_a_name_in_capitals_is_suggested_only_when_there_is_no_other(
    client: TestClient,
) -> None:
    save(client, {"artist": "Jan ASSELIJN"})
    assert like(client, "Asselyn")["artists"] == ["Jan ASSELIJN"]

    save(client, {"artist": "Jan Asselijn"}, BLUE_RAY)

    assert like(client, "Asselyn")["artists"] == ["Jan Asselijn"]


def test_what_is_typed_is_checked(client: TestClient) -> None:
    assert client.get("/api/artists/like").status_code == 422
    too_long = client.get("/api/artists/like", params={"q": "a" * 201})
    assert too_long.status_code == 422


def test_an_artist_is_found_by_a_name_in_another_language(client: TestClient) -> None:
    """The one that shows is suggested, once, also when only the other one has exactly
    what was typed: the browser does not find that one by itself."""
    save(client, {"artist": "Hieronymus Bosch"})
    call_artist(client, "Hieronymus Bosch", nl="Jheronimus Bosch")
    assert like(client, "Jheronimus")["artists"] == ["Hieronymus Bosch"]
    assert like(client, "Hieronymus")["artists"] == []

    speak(client, "nl")

    assert like(client, "Hieronymus")["artists"] == ["Jheronimus Bosch"]
    assert like(client, "Hieronimus Bos")["artists"] == ["Jheronimus Bosch"]
    assert like(client, "Jheronimus")["artists"] == []
