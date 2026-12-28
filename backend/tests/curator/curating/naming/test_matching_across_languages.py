"""Telling that a result is the work of the user when they are called in two languages,
by a model that sees no pictures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR
from artwall.curator.curating.matching.confirmed import OTHER_ARTIST
from support.artist_names import WIKIDATA, call_artist
from support.fake_source import Museum
from support.fake_wikidata import Wikidata, in_wikipedia, item_id
from support.fake_wikidata import work as item
from support.language_requests import speak
from support.naming import (
    FARM,
    NIGHT_WATCH,
    a_work,
    add_source,
    matching,
    no_match,
    run,
    show_work,
    switch_source,
    titles,
)
from support.scripted_model import Script


def of_rembrandt(labels: dict[str, str]) -> dict[str, object]:
    description = "painting by Rembrandt"
    return item(labels, description=description, P170=[item_id("Q5598")])


@pytest.mark.parametrize("language", ["en", "nl"])
@pytest.mark.parametrize("where", ["label", "article"])
def test_a_dutch_file_matches_an_english_title(
    client: TestClient,
    scripts: list[Script],
    wikidata: Wikidata,
    where: str,
    language: str,
) -> None:
    """The source has both, one of them maybe only as the title of an article."""
    labels = {"en": "The Night Watch", "de": "Nachtwacht Rembrandts Gemälde"}
    if where == "label":
        wikidata.items["Q219831"] = of_rembrandt({**labels, "nl": "De Nachtwacht"})
    else:
        night_watch = of_rembrandt({**labels, "fr": "De Nachtwacht Rembrandt"})
        wikidata.items["Q219831"] = in_wikipedia(
            night_watch, nl="De Nachtwacht (Rembrandt)"
        )
    speak(client, language)

    script, result = run(client, scripts, NIGHT_WATCH, matching("Wikidata"))

    assert result == "curated", script.answers
    assert titles(client, NIGHT_WATCH) == {
        "en": ("The Night Watch", "Wikidata"),
        "nl": ("De Nachtwacht", "Wikidata"),
        "und": ("De Nachtwacht", "file"),
    }


@pytest.mark.parametrize("by", ["a source", "the Curator"])
def test_an_artist_is_known_by_every_name_but_what_the_curator_made(
    client: TestClient, scripts: list[Script], museum: Museum, by: str
) -> None:
    """The museum calls him by a name that is not like the one of the user's art."""
    origin = WIKIDATA if by == "a source" else CURATOR
    call_artist(client, "Paul Signac", origin, fr="Pavel Sinjak")
    work = a_work("Boerderij in de sneeuw", "Pavel Sinjak")
    museum.answers["/search"] = {"data": [work]}

    after = [] if by == "a source" else [no_match()]
    script, result = run(client, scripts, FARM, matching("Chicago"), *after)

    if by == "a source":
        assert result == "curated", script.answers
    else:
        assert OTHER_ARTIST in script.answers[0]["problem"]


def test_a_father_is_not_his_son_whom_a_language_calls_the_same(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    call_artist(client, "Paul Signac", fr="Paul Signac de Jonge")
    work = a_work("Boerderij in de sneeuw", "Paul Signac de Oude")
    museum.answers["/search"] = {"data": [work]}

    script, _ = run(client, scripts, FARM, matching("Chicago"), no_match())

    assert OTHER_ARTIST in script.answers[0]["problem"]


def test_the_title_of_the_file_goes_on_to_tell_which_work_it_is(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    """Also once a wrong match took its place in its language."""
    link = "https://nl.wikipedia.org/wiki/{id}"
    add_source(client, museum, "Boijmans", link, path="dutch")
    museum.answers["/dutch"] = {"data": [a_work("Winter", "Paul Signac", 2)]}
    show_work(museum, FARM, number=2)
    speak(client, "nl")
    given = {"title_language": "nl", "artist_name": "Paul Signac"}
    run(client, scripts, FARM, no_match(**given), no_match(**given))
    run(client, scripts, FARM, matching("Boijmans"))
    assert titles(client, FARM) == {"nl": ("Winter", "Boijmans")}
    switch_source(client, "Boijmans", on=False)
    work = a_work("Boerderij in de sneeuw", "Paul Signac")
    museum.answers["/search"] = {"data": [work]}

    script, result = run(client, scripts, FARM, matching("Chicago"))

    assert result == "curated", script.answers
