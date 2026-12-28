"""The names that a source has for the artist of a match, and whom they are for."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from support.artist_names import (
    artists,
    by_user,
    call_artist,
    forget_the_language,
    from_museum,
    in_dutch,
    match_artist,
    stored_names,
    told_by_wikidata,
)
from support.curator_runs import mark_folders
from support.edit_requests import BLUE_RAY, SUNSET, save
from support.list_requests import total

DAWN = "Albums/Dawn.jpg"
BOSCH, JHERONIMUS = "Hieronymus Bosch", "Jheronimus Bosch"


@pytest.fixture(autouse=True)
def of_art(client: TestClient) -> None:
    mark_folders(client, {"Albums": "art"})


def test_a_match_brings_the_names_of_its_artist_in_every_language(
    client: TestClient,
) -> None:
    told = told_by_wikidata(1, en=BOSCH, nl=JHERONIMUS)

    assert match_artist(client, SUNSET, told) == BOSCH

    assert stored_names(client) == [
        {"en": (BOSCH, "source"), "nl": (JHERONIMUS, "source")}
    ]
    assert in_dutch(client) == {JHERONIMUS: 1, None: 2}


def test_a_name_that_a_user_typed_stays_and_shows(client: TestClient) -> None:
    """Also when nobody knew its language, and in the language of somebody else."""
    save(client, {"artist": JHERONIMUS})
    call_artist(client, JHERONIMUS, nl="Jeroen Bosch", origin=Origin("user"))
    told = told_by_wikidata(1, en=JHERONIMUS, nl=JHERONIMUS)

    assert match_artist(client, DAWN, told) == JHERONIMUS

    assert stored_names(client) == [
        {"en": by_user(JHERONIMUS), "nl": by_user("Jeroen Bosch")}
    ]


def test_a_typed_name_goes_on_to_show_when_a_source_has_an_english_one(
    client: TestClient,
) -> None:
    """Nobody told the language of the typed one, so another would go before it."""
    save(client, {"artist": JHERONIMUS})
    forget_the_language(client, JHERONIMUS)

    told = told_by_wikidata(1, en=BOSCH, nl=JHERONIMUS)
    assert match_artist(client, DAWN, told) == JHERONIMUS

    assert artists(client) == {JHERONIMUS: 2, None: 1}
    assert total(client, artist=BOSCH) == 2


@pytest.mark.parametrize("certain", [True, False])
def test_a_match_tells_about_an_artist_whom_a_user_typed_only_by_their_name(
    client: TestClient, certain: bool
) -> None:
    save(client, {"artist": "Hiëronymus BOSCH"})
    save(client, {"artist": "Jan Steen"}, DAWN)
    told = told_by_wikidata(1, certain, en="Bosch, Hieronymus", nl="Jeroen Bosch")

    match_artist(client, SUNSET, told)
    match_artist(client, DAWN, told)

    assert stored_names(client) == [
        {"en": by_user("Hiëronymus BOSCH"), "nl": ("Jeroen Bosch", "source")},
        {"en": by_user("Jan Steen")},
    ]


def test_whom_the_curator_took_for_the_artist_learns_nothing_from_the_match(
    client: TestClient,
) -> None:
    """A model can take a father for his son."""
    match_artist(client, SUNSET, from_museum(en="Jan Brueghel"))
    told = told_by_wikidata(1, en="Jan Bruegel II", nl="Jan Brueghel de Jonge")

    assert match_artist(client, DAWN, told, artist_as="Jan Brueghel") == "Jan Brueghel"
    match_artist(client, BLUE_RAY, told_by_wikidata(1, en="Jan Bruegel II"))

    assert artists(client) == {"Jan Brueghel": 2, "Jan Bruegel II": 1}
    assert stored_names(client)[0] == {"en": ("Jan Brueghel", "source")}
