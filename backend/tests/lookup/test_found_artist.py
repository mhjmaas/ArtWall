"""Taking over an artist whom a source gave, by hand: the names in every language come
along, and two artists can turn out to be one."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.artist_names import artists, stored_names
from support.client import wait_for_initial_scan
from support.edit_requests import SUNSET, detail, save
from support.fake_wikidata import Wikidata, item_id, name, open_wikidata, work
from support.language_requests import speak
from support.lookup_requests import look_up
from support.pictures_to_add import picture, saved, sent
from support.work_texts import titled

DAWN = "Albums/Dawn.jpg"
SHORT, FULL = "Rembrandt", "Rembrandt van Rijn"


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    with open_wikidata() as wikidata:
        wikidata.items = {
            "Q1": work({"en": "The Night Watch"}, P170=[item_id("Q5598")]),
            "Q2": work({"nl": "Bloemen"}, P170=[item_id("Q5598")]),
            "Q5598": name(FULL, nl="Rembrandt Harmensz"),
        }
        yield wikidata


@pytest.fixture
def client(settings: Settings, wikidata: Wikidata) -> Iterator[TestClient]:
    here = replace(
        settings, wikidata_address=wikidata.base, commons_address=wikidata.base
    )
    with TestClient(create_app(here)) as test_client:
        wait_for_initial_scan(test_client)
        yield test_client


def take_over(
    client: TestClient, path: str, words: str = "night watch", **more: Any
) -> dict[str, Any]:
    """Save the artist of a result, and return the answer."""
    [found] = look_up(client, "wikidata", words)
    given = {"artist": found["artist"], **more}
    taken = {**given, "found": dict.fromkeys(given, found["reference"])}
    response = client.patch(f"/api/art/{detail(client, path)['id']}", json=taken)
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer


def test_a_found_artist_has_their_names_in_every_language(client: TestClient) -> None:
    answer = take_over(client, SUNSET)

    assert "one_artist_now" not in answer
    speak(client, "nl")
    assert detail(client)["artist"] == "Rembrandt Harmensz"


def test_the_answer_tells_which_artists_became_one(
    client: TestClient, wikidata: Wikidata
) -> None:
    """Which nothing tells afterwards. The name that the user just chose stays."""
    # With a style, so that the names are asked for anew for the other work.
    both = {"P170": [item_id("Q5598")], "P135": [item_id("Q9")]}
    wikidata.items["Q3"] = work({"en": "Self-portrait"}, **both)
    wikidata.items.update({"Q5598": name(SHORT), "Q9": name("Baroque")})
    take_over(client, DAWN, "self-portrait")
    wikidata.items["Q5598"] = name(FULL)

    answer = take_over(client, SUNSET)

    assert answer["one_artist_now"] == [FULL, SHORT]
    assert answer["artist"] == FULL
    assert artists(client) == {FULL: 2, None: 1}
    assert "one_artist_now" not in detail(client)
    assert "one_artist_now" not in save(client, {"year": 1642})


def test_an_artist_who_was_typed_by_hand_combines_nobody(client: TestClient) -> None:
    take_over(client, SUNSET)

    save(client, {"artist": SHORT}, DAWN)

    assert artists(client) == {FULL: 1, SHORT: 1, None: 1}
    assert len(stored_names(client)) == 2


def test_a_found_title_has_the_language_that_its_source_marks(
    client: TestClient,
) -> None:
    """It shows in English too, for want of another."""
    take_over(client, SUNSET, "bloemen", title="Bloemen")

    assert detail(client)["title"] == "Bloemen"
    assert titled(client) == {"nl": "Bloemen", "und": "Sunset One"}


def test_a_picture_that_is_added_with_a_found_artist_makes_two_one_too(
    client: TestClient,
) -> None:
    [found] = look_up(client, "wikidata", "night watch")
    waiting = sent(client, picture())
    save(client, {"artist": "Rembrandt Harmensz"})
    given = {"artist": FULL, "found": {"artist": found["reference"]}}
    answer = saved(client, waiting["id"], **given)

    # The name that the user typed stays.
    assert answer["one_artist_now"] == ["Rembrandt Harmensz", FULL]
    assert saved(client, waiting["id"], **given)["one_artist_now"] == []
    assert stored_names(client) == [
        {
            "en": ("Rembrandt Harmensz", "user"),
            "nl": ("Rembrandt Harmensz", "source"),
        }
    ]
