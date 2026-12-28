"""What the words of a saved search find once Artwall is in another language."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.artist_names import call_artist
from support.edit_requests import SUNSET, save
from support.language_requests import speak
from support.list_requests import saved_search, search


@pytest.mark.parametrize("words", ["Night Watch", "Hieronymus nachtwacht"])
def test_the_words_stay_as_typed_and_find_the_same_works(
    client: TestClient, words: str
) -> None:
    save(client, {"title": "The Night Watch", "artist": "Hieronymus Rembrandt"})
    save(client, {"title": "De Nachtwacht", "language": "nl"})
    call_artist(client, "Hieronymus Rembrandt", nl="Jheronimus Rembrandt")
    search(client, "Mine", query=words)

    def found() -> list[str]:
        params = {"collection": "saved-search:Mine"}
        items = client.get("/api/art", params=params).json()["items"]
        return [one["relative_path"] for one in items]

    assert found() == [SUNSET]
    speak(client, "nl")
    assert found() == [SUNSET]
    assert saved_search(client, "Mine")["query"] == words
    options = client.get("/api/art/options").json()["collections"]
    assert [(one["name"], one["count"]) for one in options] == [("Mine", 1)]
