"""Fuzzy matching in the search box: a misspelled word still finds the right works."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.edit_requests import SUNSET, save


def found(client: TestClient, **params: object) -> list[str]:
    """Return the paths of the works that match, in the order of the wall."""
    answer = client.get("/api/art", params=params)
    assert answer.status_code == 200, answer.text
    return [one["relative_path"] for one in answer.json()["items"]]


def test_misspelled_artist_name_finds_its_works(client: TestClient) -> None:
    """Typing 'renour' finds the works of Renoir, whose name is spelled otherwise."""
    save(client, {"artist": "Pierre-Auguste Renoir", "title": "Bal du moulin"})

    assert found(client, q="renour") == [SUNSET]


def test_misspelled_title_word_finds_its_work(client: TestClient) -> None:
    """Typing 'sunest' finds the work titled 'Sunset'."""
    save(client, {"title": "Sunset over the harbor"})

    assert found(client, q="sunest") == [SUNSET]


def test_a_part_of_a_name_still_finds_its_works(client: TestClient) -> None:
    """A short part of a name finds the works too, as it did before fuzzy matching."""
    save(client, {"artist": "Pierre-Auguste Renoir", "title": "Bal du moulin"})

    assert found(client, q="noi") == [SUNSET]
