"""The artist of a picture to add, who can be in the art already."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.artist_names import artists, by_user, call_artist, stored_names
from support.language_requests import speak
from support.pictures_to_add import described, picture, save, saved, sent


def test_the_artist_is_the_one_who_has_the_name_in_any_language(
    client: TestClient,
) -> None:
    first = saved(client, sent(client, described(None, "Jan Steen"))["id"])
    assert stored_names(client) == [{"und": ("Jan Steen", "file")}]
    call_artist(client, "Jan Steen", nl="Johannes Steen")
    speak(client, "nl")

    id = sent(client, picture("PNG"), "Other.png")["id"]
    answer = save(client, id, artist="Jan Steen")

    assert answer.json()["artwork"]["artist"] == "Johannes Steen"
    assert artists(client)["Johannes Steen"] == 2
    assert first["artwork"]["artist"] == "Jan Steen"


def test_a_new_artist_is_in_the_language_in_which_the_user_typed(
    client: TestClient,
) -> None:
    speak(client, "nl")
    answer = save(client, sent(client, picture())["id"], artist="Steen")
    assert answer.is_success, answer.text
    assert stored_names(client) == [{"nl": by_user("Steen")}]


def test_the_users_spelling_of_the_artist_goes_before_that_of_a_file(
    client: TestClient,
) -> None:
    saved(client, sent(client, described(None, "claude monet"))["id"])
    id = sent(client, picture("PNG"), "Other.png")["id"]

    answer = save(client, id, artist="Claude Monet")

    assert answer.json()["artwork"]["artist"] == "Claude Monet"
    assert artists(client)["Claude Monet"] == 2
