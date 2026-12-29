"""The names of the artist and of the lists that a work needs, which come before its
texts."""

from __future__ import annotations

from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from support.edit_requests import detail, save
from support.language_requests import speak
from support.scripted_model import Script
from support.translating import HARVEST, MILL, match
from support.translating_works import (
    ALL,
    MUSEUM,
    in_english,
    naming,
    saving,
    told,
    translated,
)


def named(client: TestClient, **details: object) -> None:
    """Give the harvest names while Artwall is in English."""
    speak(client, "en")
    save(client, {**details}, HARVEST)
    speak(client, "nl")


def test_they_are_translated_first_and_used_in_the_texts(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    named(harvest, tags=["corn cart"], collections=["Summer days"])
    names = Script([naming("korenkar", "Zomerdagen")])
    texts = Script([saving(**ALL)])
    scripts += [names, texts]

    translated(harvest)

    work = detail(harvest, HARVEST)
    assert work["tags"] == ["korenkar"]
    assert work["collections"] == ["Zomerdagen"]
    assert told(texts)["names"] == {
        "corn cart": "korenkar",
        "Summer days": "Zomerdagen",
    }
    speak(harvest, "en")
    assert detail(harvest, HARVEST)["tags"] == ["corn cart"]
    [tag] = [
        one
        for one in harvest.get("/api/lists").json()["tags"]
        if one["name"] == "corn cart"
    ]
    assert tag["count"] == 1


def test_rembrandt_does_not_become_rembrandt_van_rijn(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    speak(harvest, "en")
    match(harvest, HARVEST, "The Harvest", MUSEUM, artist="Rembrandt")
    in_english(harvest)
    speak(harvest, "nl")
    names = Script([naming("Rembrandt van Rijn"), naming("Rembrandt")])
    scripts += [names, Script([saving(**ALL)])]

    translated(harvest)

    assert detail(harvest, HARVEST)["artist"] == "Rembrandt"
    assert [*names.answers[0]["refused"]] == ["1"]


def test_a_name_that_another_artist_has_makes_nobody_one(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    """The artist keeps the name that they have, also in Dutch."""
    speak(harvest, "en")
    save(harvest, {"artist": "Jan Boer"}, MILL)
    match(harvest, HARVEST, "The Harvest", MUSEUM, artist="John Farmer")
    in_english(harvest)
    speak(harvest, "nl")
    scripts += [
        Script([naming("Jan Boer", original_language="en")]),
        Script([saving(**ALL)]),
    ]

    translated(harvest)

    assert detail(harvest, HARVEST)["artist"] == "John Farmer"
    assert detail(harvest, MILL)["artist"] == "Jan Boer"
    assert not detail(harvest, HARVEST)["translation"]["is_missing"]


def test_a_name_that_fails_costs_the_texts_nothing(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    named(harvest, tags=["corn cart"])
    scripts += [Script([]), Script([saving(**ALL)]), Script([]), Script([])]

    translated(harvest)

    work = detail(harvest, HARVEST)
    assert (work["title"], work["tags"]) == ("De oogst", ["corn cart"])
    assert scripts == []
