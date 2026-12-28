"""Wikipedia is read and searched first in the language in which the Curator writes."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from support.curating import curated, details, saving, searching
from support.evidence import tell_nothing
from support.fake_wikidata import Wikidata, in_wikipedia, item_id, work
from support.language_requests import speak
from support.scripted_model import Calls, Script, Turn

ARTIKEL = "La Rochelle is een schilderij van Paul Signac van de oude haven. " * 5
REWRITTEN = "De oude haven van La Rochelle. Signac schilderde die in kleine stippen."
SEARCH: Turn = [
    ("search_sources", {"where": "wikipedia", "words": "Signac La Rochelle"})
]


@pytest.fixture
def in_dutch(wikidata: Wikidata) -> None:
    """Give the painting an article in Dutch too."""
    wikidata.items["Q30"] = in_wikipedia(
        wikidata.items["Q30"], en="La Rochelle (Signac)", nl="De haven (Signac)"
    )
    wikidata.articles["nl"] = {"De haven (Signac)": ("Q30", ARTIKEL)}


def read(client: TestClient, scripts: list[Script], work: str) -> dict[str, str]:
    """Curate a work with a description from Wikipedia, and return the text of that."""

    def save(script: Script) -> Calls:
        turn = saving(
            verdict="the same work",
            result=0,
            description=REWRITTEN,
            description_from=script.answers[1]["texts"][0]["reference"],
        )
        assert callable(turn)
        return turn(script)

    def find(script: Script) -> Calls:
        first = script.answers[0]["sources"][0]["results"][0]["reference"]
        return [("find_description", {"reference": first})]

    script = Script([searching("Signac La Rochelle"), find, save])
    scripts.append(script)
    assert curated(client, work)["result"] == "curated", script.answers
    text: dict[str, str] = script.answers[1]["texts"][0]
    return text


@pytest.mark.usefixtures("in_dutch")
def test_the_article_in_the_chosen_language_is_read(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")

    text = read(client, scripts, signac)

    assert (text["language"], text["title"]) == ("nl", "De haven (Signac)")
    work = details(client, signac)
    assert work["description"] == REWRITTEN
    assert "/nl.wikipedia/" in work["origins"]["description"]["link"]


def test_without_one_the_english_article_is_read(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")

    assert read(client, scripts, signac)["language"] == "en"

    work = details(client, signac)
    assert work["texts"]["description"]["language"] == "nl"


def test_a_stub_in_the_chosen_language_is_passed_over(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    wikidata: Wikidata,
    in_dutch: None,
) -> None:
    wikidata.articles["nl"] = {"De haven (Signac)": ("Q30", "Een schilderij.")}
    speak(client, "nl")

    assert read(client, scripts, signac)["language"] == "en"


@pytest.mark.usefixtures("in_dutch")
def test_in_english_the_english_article_is_read_as_before(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    assert read(client, scripts, signac)["language"] == "en"

    assert _asked(wikidata) == ["en"]


def found_in(
    client: TestClient, scripts: list[Script], signac: str
) -> list[tuple[str, str]]:
    """Search Wikipedia for a work, and return the title and the start of the text of
    each result."""
    tell_nothing(client, signac)
    script = Script([searching("nothing"), SEARCH, saving()])
    scripts.append(script)
    curated(client, signac)
    [wikipedia] = script.answers[1]["sources"]
    return [(one["title"], one["description"][:18]) for one in wikipedia["results"]]


def test_it_is_searched_in_the_chosen_language_and_then_in_english(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    wikidata: Wikidata,
    in_dutch: None,
) -> None:
    """A work that only English knows is still found, and one that both know once."""
    wikidata.items["Q31"] = work({"en": "La Rochelle at Dusk"}, P170=[item_id("Q34")])
    english = "La Rochelle at Dusk is a painting by Signac."
    wikidata.articles["en"]["La Rochelle at Dusk"] = ("Q31", english)
    speak(client, "nl")
    wikidata.requests.clear()

    found = found_in(client, scripts, signac)

    assert found == [
        ("La Rochelle", "La Rochelle is een"),
        ("La Rochelle at Dusk", "La Rochelle at Dus"),
    ]
    assert _asked(wikidata) == ["nl", "en"]


def test_the_english_one_is_enough_when_only_the_other_fails(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    wikidata.wikipedias_broken = {"nl"}
    speak(client, "nl")

    assert found_in(client, scripts, signac) == [("La Rochelle", "La Rochelle is a p")]


@pytest.mark.usefixtures("in_dutch")
def test_the_english_article_is_read_when_only_the_other_fails(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    wikidata.wikipedias_broken = {"nl"}
    speak(client, "nl")

    assert read(client, scripts, signac)["language"] == "en"


def test_that_the_other_fails_is_told_when_english_has_nothing(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    wikidata.wikipedias_broken = {"nl"}
    wikidata.articles["en"].clear()
    speak(client, "nl")
    tell_nothing(client, signac)
    script = Script([searching("nothing"), SEARCH, saving()])
    scripts.append(script)

    curated(client, signac)

    assert "problem" in script.answers[1]["sources"][0]


@pytest.mark.usefixtures("in_dutch")
def test_in_english_only_the_english_one_is_searched(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    found = found_in(client, scripts, signac)

    assert found == [("La Rochelle", "La Rochelle is a p")]
    assert _asked(wikidata) == ["en"]


def _asked(wikidata: Wikidata) -> list[str]:
    """Return the languages of the Wikipedias that were asked, in their order."""
    paths = (re.match(r"/(\w+)\.wikipedia/", one["path"]) for one in wikidata.requests)
    return [path[1] for path in paths if path]
