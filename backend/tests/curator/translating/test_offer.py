"""Who is offered translations, and what the number counts."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import USER
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from support.artist_names import forget_the_language
from support.edit_requests import save
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.naming import switch_source
from support.translating import (
    BRIDGE,
    CHICAGO,
    CLEVELAND,
    HARVEST,
    MILL,
    QUAY,
    at_wikidata,
    fetched,
    know,
    match,
    order,
    save_found,
    translations,
    without_match,
)
from support.work_texts import give_texts

WITHOUT_MODEL = {
    "has_model": False,
    "seconds": None,
    "can_do_the_rest": False,
    "can_translate_again": False,
    "by_itself": None,
}


def offered(client: TestClient) -> int:
    """Return how many works are offered to be translated, 0 without an offer."""
    told = translations(client)
    return told["works_lacking"] if told["is_offered"] else 0


def harvest(client: TestClient, wikidata: Wikidata, **more: Any) -> None:
    know(wikidata, "Q10", "The Harvest", "De oogst")
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"), **more)


def test_who_switches_is_offered_what_the_works_from_before_lack(
    client: TestClient, wikidata: Wikidata
) -> None:
    harvest(client, wikidata)
    match(client, MILL, "The Mill", CHICAGO)
    assert translations(client) == {
        "language": "en",
        "is_offered": False,
        "works_lacking": 0,
        "names_lacking": 0,
        **WITHOUT_MODEL,
        "can_fetch": False,
        "unanswered": [],
        "orders": [],
    }

    speak(client, "nl")

    assert translations(client) == {
        "language": "nl",
        "is_offered": True,
        "works_lacking": 2,
        "names_lacking": 0,
        **WITHOUT_MODEL,
        "can_fetch": True,
        "unanswered": [],
        "orders": [],
    }
    # There is nothing in Dutch that English lacks.
    speak(client, "en")
    assert offered(client) == 0


def test_who_never_switched_sees_no_offer(client: TestClient) -> None:
    """Also with titles in another language, as sidecars have them."""
    match(client, HARVEST, "The Harvest", CHICAGO)
    give_texts(client, "title", HARVEST, nl=Text("De oogst", USER))

    told = translations(client)

    assert (told["works_lacking"], told["is_offered"]) == (1, False)


def test_who_started_in_a_language_sees_no_offer(client: TestClient) -> None:
    """The setup asks for it before there is anything to translate."""
    speak(client, "nl")
    match(client, HARVEST, "The Harvest", CHICAGO)

    told = translations(client)

    assert (told["works_lacking"], told["is_offered"]) == (1, False)
    # Whoever switches after that has works from before.
    speak(client, "en")
    speak(client, "nl")
    assert offered(client) == 1


def test_only_works_of_art_that_were_looked_at_count(
    client: TestClient, wikidata: Wikidata
) -> None:
    """Curating gives the others the language, and nothing goes to a source about what
    is no art."""
    harvest(client, wikidata)
    match(client, MILL, "The Mill", CHICAGO)
    save(client, {"kind": "ai-image"}, MILL)
    give_texts(client, "title", BRIDGE, en=Text("The Bridge", CHICAGO))
    without_match(client, QUAY)
    speak(client, "nl")

    assert offered(client) == 2


def test_what_was_typed_before_artwall_kept_languages_lacks_nothing_in_english(
    client: TestClient,
) -> None:
    """Who tries Dutch and comes back would be offered all of it otherwise."""
    match(client, HARVEST, "The Harvest", CHICAGO, artist="Willem Kalf")
    forget_the_language(client, "Willem Kalf")
    give_texts(client, "title", HARVEST, und=Text("Harvest", USER))
    speak(client, "nl")
    assert offered(client) == 1

    speak(client, "en")

    assert offered(client) == 0


def test_the_name_of_an_artist_alone_counts(client: TestClient) -> None:
    speak_later = {"en": Text("The Quay", USER), "nl": Text("De kade", USER)}
    save_found(client, QUAY, Curation("unable-to-match", ""))
    give_texts(client, "title", QUAY, **speak_later)
    speak(client, "nl")

    assert offered(client) == 1


@pytest.mark.parametrize("artist", ["Unknown", "Unknown artist"])
def test_nobody_has_no_name_to_translate(client: TestClient, artist: str) -> None:
    match(client, HARVEST, "The Harvest", CHICAGO, artist=artist)
    both = {"en": Text("The Harvest", CHICAGO), "nl": Text("De oogst", USER)}
    give_texts(client, "title", HARVEST, **both)
    give_texts(client, "notes", HARVEST)
    speak(client, "nl")

    assert offered(client) == 0


def test_fetching_is_only_offered_again_for_something_new(
    client: TestClient, wikidata: Wikidata
) -> None:
    """New works and a new match are, and what the sources did not know is not."""
    harvest(client, wikidata)
    match(client, MILL, "The Mill", CLEVELAND)
    speak(client, "nl")
    told = fetched(client)
    assert (told["works_lacking"], told["can_fetch"]) == (2, False)

    know(wikidata, "Q11", "The Bridge")
    match(client, BRIDGE, "The Bridge", at_wikidata(wikidata, "Q11"))
    assert translations(client)["can_fetch"]
    assert not fetched(client)["can_fetch"]

    know(wikidata, "Q12", "The Mill", "De molen")
    match(client, MILL, "The Mill", at_wikidata(wikidata, "Q12"))
    assert translations(client)["can_fetch"]
    assert not fetched(client)["can_fetch"]


def test_a_source_that_is_off_is_not_asked(
    client: TestClient, wikidata: Wikidata
) -> None:
    """The works still count, and can be fetched once it is on again."""
    harvest(client, wikidata)
    match(client, MILL, "The Mill", CHICAGO)
    without_match(client, QUAY)
    speak(client, "nl")
    switch_source(client, "Wikidata", on=False)

    told = translations(client)
    assert (told["works_lacking"], told["can_fetch"]) == (3, False)
    assert order(client)["orders"] == []
    assert wikidata.requests == []

    switch_source(client, "Wikidata", on=True)
    assert translations(client)["can_fetch"]


def test_an_order_needs_a_language_that_is_offered(client: TestClient) -> None:
    for payload in ({}, {"language": "tlh"}, {"language": "nl", "all": True}):
        assert client.post("/api/translations", json=payload).status_code == 422
