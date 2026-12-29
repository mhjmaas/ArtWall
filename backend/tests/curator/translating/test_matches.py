"""What each kind of link leads to when the names of a match are fetched."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from support.edit_requests import detail
from support.fake_rijksmuseum import Rijksmuseum, Work
from support.fake_wikidata import Wikidata, work
from support.language_requests import speak
from support.translating import (
    BOSCH,
    CHICAGO,
    CLEVELAND,
    HARVEST,
    QUAY,
    RIJKSMUSEUM,
    THE_MET,
    WIKIART,
    at_wikidata,
    fetched,
    in_article,
    know,
    match,
    shown,
    titles,
    without_match,
)

DUTCH = ("De oogst", "Vincent Willem van Gogh")


def in_dutch(client: TestClient, path: str = HARVEST) -> tuple[str, str | None]:
    speak(client, "nl")
    return shown(client, path)


def test_the_item_of_the_match_tells_the_title_and_the_artist(
    client: TestClient, wikidata: Wikidata
) -> None:
    know(wikidata, "Q10", "The Harvest", "De oogst")
    link = at_wikidata(wikidata, "Q10")
    match(client, HARVEST, "The Harvest", link)
    before = detail(client, HARVEST)
    speak(client, "nl")
    assert shown(client, HARVEST) == ("The Harvest", "Vincent van Gogh")

    told = fetched(client)

    assert shown(client, HARVEST) == DUTCH
    assert titles(client, HARVEST)["nl"] == ("De oogst", link.link)
    # Its notes are still only in English, which no source can help with.
    assert (told["works_lacking"], told["can_fetch"]) == (1, False)
    speak(client, "en")
    after = detail(client, HARVEST)
    for part in ("title", "artist", "curation_status", "curators_notes", "origins"):
        assert after[part] == before[part]


@pytest.mark.parametrize(
    ("origin", "numbers"),
    [
        (CHICAGO, {"P4610": "1"}),
        (THE_MET, {"P3634": "2"}),
        (WIKIART, {"P6002": "vincent-van-gogh/the-mill-1888"}),
    ],
)
def test_a_museum_leads_to_the_item_with_its_number(
    client: TestClient, wikidata: Wikidata, origin: Origin, numbers: dict[str, str]
) -> None:
    """The museum itself is not asked, and neither is WikiArt."""
    know(wikidata, "Q10", "The Harvest", "De oogst", **numbers)
    match(client, HARVEST, "Harvest", origin)

    fetched(client)

    assert in_dutch(client) == DUTCH
    assert titles(client, HARVEST)["nl"][1] == f"{wikidata.base}/wiki/Q10"
    # The title in English is that of the match, as before.
    assert titles(client, HARVEST)["en"] == ("Harvest", origin.link)


@pytest.mark.parametrize("language", ["en", "fr"])
def test_an_article_leads_to_its_item(
    client: TestClient, wikidata: Wikidata, language: str
) -> None:
    """The match stays the article, which the origin of the new title names too."""
    articles = {"en": "Harvest (Van Gogh)", "fr": "La Moisson", "nl": "De oogst (1888)"}
    know(wikidata, "Q10", "The Harvest", "Oogst", articles=articles)
    link = in_article(wikidata, language, articles[language])
    match(client, HARVEST, "Harvest", link)

    fetched(client)

    assert in_dutch(client) == DUTCH
    assert titles(client, HARVEST)["nl"] == ("De oogst", link.link)


def test_the_rijksmuseum_tells_its_titles_itself(
    client: TestClient, rijksmuseum: Rijksmuseum, wikidata: Wikidata
) -> None:
    more: dict[str, Any] = {"title": {"en": "The Harvest", "nl": "De oogst"}}
    rijksmuseum.works[4] = Work("The Harvest", "Vincent van Gogh", more=more)
    match(client, HARVEST, "The Harvest", RIJKSMUSEUM)

    fetched(client)

    assert in_dutch(client) == ("De oogst", "Vincent van Gogh")
    assert titles(client, HARVEST)["nl"] == ("De oogst", RIJKSMUSEUM.link)
    assert (len(rijksmuseum.searches), rijksmuseum.details) == (1, [4])
    assert wikidata.requests == []


@pytest.mark.parametrize("leads", ["elsewhere", "to nothing", "to somebody", "gone"])
def test_a_work_whose_link_leads_nowhere_is_left_as_it_was(
    client: TestClient, wikidata: Wikidata, leads: str
) -> None:
    origin = {
        "elsewhere": CLEVELAND,
        "to nothing": CHICAGO,
        # As when a page of the web about the artist was the match.
        "to somebody": in_article(wikidata, "en", "Vincent"),
        "gone": at_wikidata(wikidata, "Q404"),
    }[leads]
    wikidata.items["Q77"] = {
        **work({"en": "Vincent", "nl": "Vincent"}, kind="Q5"),
        "sitelinks": {"enwiki": {"site": "enwiki", "title": "Vincent"}},
    }
    match(client, HARVEST, "The Harvest", origin)
    before = detail(client, HARVEST)

    told = fetched(client)

    assert detail(client, HARVEST) == before
    assert told["can_fetch"] is False
    asked = len(wikidata.requests)
    fetched(client)
    assert len(wikidata.requests) == asked


def test_what_wikidata_repeats_is_left_to_the_curator(
    client: TestClient, wikidata: Wikidata
) -> None:
    """By the rules of a match: the same words as in another language tell nothing."""
    know(wikidata, "Q10", "The Harvest", "The Harvest")
    match(client, HARVEST, "The Harvest", at_wikidata(wikidata, "Q10"))

    fetched(client)

    assert set(titles(client, HARVEST)) == {"en", "und"}
    assert in_dutch(client) == ("The Harvest", "Vincent Willem van Gogh")


def test_an_artist_without_a_match_is_asked_for_by_name(
    client: TestClient, wikidata: Wikidata
) -> None:
    know(wikidata, "Q11", "The Garden", artist=BOSCH)
    without_match(client, QUAY)

    fetched(client)

    assert in_dutch(client, QUAY)[1] == "Jheronimus Bosch"
    assert detail(client, QUAY)["curation_status"] == "unable-to-match"


@pytest.mark.parametrize("works_of", [(), (BOSCH, "Q99")])
def test_an_artist_whom_several_or_nobody_can_be_stays(
    client: TestClient, wikidata: Wikidata, works_of: tuple[str, ...]
) -> None:
    """The name is asked for once, also in a later order."""
    wikidata.items["Q99"] = wikidata.items[BOSCH]
    for number, artist in enumerate(works_of):
        know(wikidata, f"Q2{number}", "The Garden", artist=artist)
    without_match(client, QUAY)

    told = fetched(client)

    assert in_dutch(client, QUAY)[1] == "Hieronymus Bosch"
    assert told["can_fetch"] is False
    asked = len(wikidata.requests)
    assert asked
    fetched(client)
    assert len(wikidata.requests) == asked
