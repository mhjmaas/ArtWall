"""Translating one work: what the user presses for, and what the work has then."""

from __future__ import annotations

from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.artworks.texts import Text
from support.edit_requests import detail
from support.language_requests import speak
from support.scripted_model import Script
from support.translating import HARVEST, match
from support.translating_works import (
    ALL,
    BESCHRIJVING,
    MUSEUM,
    NOTITIES,
    ask,
    saving,
    state,
    translated,
    words,
)
from support.work_texts import give_texts


def test_it_gets_its_title_description_and_notes(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    before = detail(harvest, HARVEST)
    english = words(harvest, "en")
    script = Script([saving(**ALL)])
    scripts.append(script)
    assert state(harvest) == (True, False)

    translated(harvest)

    now = detail(harvest, HARVEST)
    assert (now["title"], now["description"], now["curators_notes"]) == (
        "De oogst",
        BESCHRIJVING,
        NOTITIES,
    )
    assert state(harvest) == (False, False)
    assert words(harvest, "en") == english
    for name in ("curation_status", "curator_steps", "match_not_confirmed", "tags"):
        assert now[name] == before[name]
    source = {"name": "Chicago", "link": "https://museum.example/1"}
    assert now["origins"]["title"] == {"type": "curator", **source}
    assert now["origins"]["description"] == {"type": "curator", **source}
    assert now["texts"]["description"]["made_from"] == "en"
    # Everything was right, so the model was asked once.
    assert len(script.requests) == 1


def test_nothing_waits_when_nothing_is_missing(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    scripts.append(Script([saving(**ALL)]))
    translated(harvest)

    assert not ask(harvest)
    assert state(harvest) == (False, False)


def test_somebody_who_only_ever_used_english_is_offered_nothing(
    client: TestClient,
) -> None:
    """A museum can have a work in Dutch alone."""
    match(client, HARVEST, "De oogst", MUSEUM, artist=None)
    give_texts(client, "title", HARVEST, nl=Text("De oogst", MUSEUM))

    told = detail(client, HARVEST)["translation"]
    assert told == {"is_missing": True, "is_offered": False, "waits": False}

    speak(client, "nl")
    speak(client, "en")
    assert detail(client, HARVEST)["translation"]["is_offered"]
