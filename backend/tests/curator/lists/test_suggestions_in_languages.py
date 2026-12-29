"""The language of what the Curator suggests while it curates, and what it hears of what
it suggested before."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.suggested_before import BEFORE
from support.curating import curated, details, saving
from support.curator_runs import artwork_id, only_sources
from support.evidence import request_of
from support.language_requests import speak
from support.list_requests import entry as listed
from support.list_requests import lists, names, remove, suggested_tags
from support.proposing import (
    LOOK_AT_SIGNAC,
    confirmed,
    finished,
    proposal,
    proposing,
    start,
    waiting,
)
from support.scripted_model import Script
from support.suggesting import dismiss, propose, proposed, suggest


@pytest.fixture(autouse=True)
def without_sources(client: TestClient) -> None:
    """Curating a work would search them."""
    only_sources(client)


def told_before(script: Script) -> dict[str, Any] | None:
    """Return what the model was told of earlier suggestions, or nothing."""
    _, found, after = request_of(script).partition(f"{BEFORE}\n")
    if not found:
        return None
    told: dict[str, Any] = json.loads(after.partition("\n\n")[0])
    return told


def test_a_suggestion_keeps_its_language_until_it_is_added(
    client: TestClient, scripts: list[Script]
) -> None:
    suggest(client, scripts, "Dots: Painted in small dots.")
    speak(client, "nl")
    suggest(client, scripts, "Golven: De zee in beweging.")
    assert suggested_tags(client) == {"Dots": "en", "Golven": "nl"}

    for name in ("Dots", "Golven"):
        added = client.post("/api/lists/suggestions/tags", json={"name": name})
        assert added.status_code == 200, added.text

    found = lists(client)
    assert listed(found, "tags", "Dots")["language"] == "en"
    assert listed(found, "tags", "Golven")["language"] is None
    welle = details(client, artwork_id(client, "Die Welle.jpg"))
    assert {"Dots", "Golven"} <= set(welle["tags"])


@pytest.mark.parametrize(
    ("first", "then"), [("harbour", "haven"), ("haven", "harbour")]
)
def test_a_starter_entry_that_was_dismissed_stays_so_in_every_language(
    client: TestClient, scripts: list[Script], first: str, then: str
) -> None:
    remove(client, "tags", "harbour")
    suggest(client, scripts, f"{first}: Ships at a quay.")
    assert list(suggested_tags(client)) == [first]
    dismiss(client, first)
    speak(client, "nl")

    suggest(client, scripts, f"{then}: Schepen aan een kade.")
    waiting(client)
    confirmed(client, tags=["zee"])
    scripts.append(Script([LOOK_AT_SIGNAC, proposing(tags=[proposed(then)])]))
    start(client)
    ended = finished(client)["ended"]

    assert ended["message"]["code"] == "lists-nothing-new"
    assert suggested_tags(client) == {}


def test_a_starter_entry_that_waits_gets_the_works_under_its_other_name(
    client: TestClient, scripts: list[Script]
) -> None:
    remove(client, "tags", "harbour")
    suggest(client, scripts, "harbour: Ships at a quay.")
    speak(client, "nl")
    scripts.append(Script([saving(new_tags=["haven: Schepen aan een kade."])]))
    curated(client, artwork_id(client, "Paul Signac - La Rochelle.jpg"))

    [harbour] = proposal(client)["suggestions"]["tags"]

    assert (harbour["name"], harbour["works"]) == ("harbour", 2)


def test_the_curator_hears_what_it_suggested_before(
    client: TestClient, scripts: list[Script]
) -> None:
    """But not while everything is in English, where it goes on as it always did."""
    script = suggest(client, scripts, "Dots: Painted in dots.", "Waves: The sea.")
    assert told_before(script) is None
    dismiss(client, "Dots")
    assert told_before(suggest(client, scripts)) is None
    speak(client, "nl")

    script = suggest(client, scripts, "Wolken: Een lucht vol wolken.")

    assert told_before(script) == {
        "waits": {"tags": ["Waves"]},
        "dismissed": {"tags": ["Dots"]},
    }
    dismiss(client, "Wolken")
    now = {"waits": {"tags": ["Waves"]}, "dismissed": {"tags": ["Wolken", "Dots"]}}
    assert told_before(suggest(client, scripts)) == now
    assert json.dumps(now) in str(propose(client, scripts, []).first_request())
    speak(client, "en")
    assert told_before(suggest(client, scripts)) == now


def test_what_was_dismissed_in_the_same_language_is_told_too(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")
    suggest(client, scripts, "Zeegezichten: De zee of de kust.")
    dismiss(client, "Zeegezichten")

    script = suggest(client, scripts)

    assert told_before(script) == {"dismissed": {"tags": ["Zeegezichten"]}}


def test_a_starter_entry_is_added_with_its_names_in_every_language(
    client: TestClient, scripts: list[Script]
) -> None:
    remove(client, "tags", "harbour")
    speak(client, "nl")
    english = "The ships that lie at the quay, and the harbour of a town."
    suggest(client, scripts, f"haven: {english}")

    added = client.post("/api/lists/suggestions/tags", json={"name": "haven"})

    haven = listed(added.json(), "tags", "haven")
    assert (haven["language"], haven["from_starter_list"]) == (None, True)
    assert (haven["description"], haven["description_language"]) == (english, "en")
    welle = details(client, artwork_id(client, "Die Welle.jpg"))
    assert "haven" in welle["tags"]
    speak(client, "en")
    assert "harbour" in names(lists(client), "tags")
    assert "haven" not in names(lists(client), "tags")


def test_a_starter_entry_that_the_list_got_meanwhile_is_not_added_twice(
    client: TestClient, scripts: list[Script]
) -> None:
    remove(client, "tags", "harbour")
    suggest(client, scripts, "harbour: Ships at a quay.")
    client.post("/api/lists/starter").raise_for_status()

    added = client.post("/api/lists/suggestions/tags", json={"name": "harbour"})

    assert names(added.json(), "tags").count("harbour") == 1
