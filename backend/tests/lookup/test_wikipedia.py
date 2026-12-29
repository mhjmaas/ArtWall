"""Wikipedia, the built-in source for descriptions: searching it for works of art,
and finding the article about a work that another source found."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import told
from artwall.core.config import Settings
from artwall.lookup.asking.client import SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.exceptions import SourceError
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import WIKIPEDIA, WikidataSites
from artwall.lookup.wikipedia.article import (
    MAX_TEXT,
    Article,
    article_about,
    item_of,
    prose,
)
from support.client import wait_for_initial_scan
from support.fake_wikidata import (
    BEDROOM,
    HUMAN,
    Wikidata,
    in_wikipedia,
    open_wikidata,
    text_value,
    wikipedia_at,
    work,
)
from support.lookup_requests import CONTACT, listed, look_up, set_contact

INTRO = "The Bedroom is a painting of the room of Vincent van Gogh in Arles. " * 4
TEXT = (
    f"{INTRO}\n\n\n== Description ==\nThe bed is of pale wood.\n\n\n"
    "== See also ==\nA list of paintings.\n\n=== More ===\nAnother list."
)
STUB = "The Bedroom is a painting by Vincent van Gogh."


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    """Run Wikidata and Wikipedia on this computer, with an article on a painting."""
    with open_wikidata() as wikidata:
        wikidata.items["Q1"] = in_wikipedia(BEDROOM, en="Bedroom in Arles")
        wikidata.articles["en"] = {"Bedroom in Arles": ("Q1", TEXT)}
        yield wikidata


@pytest.fixture
def asking(settings: Settings, wikidata: Wikidata) -> Iterator[TestClient]:
    at_fake = replace(
        settings,
        wikidata_address=wikidata.base,
        commons_address=wikidata.base,
        wikipedia_address=wikipedia_at(wikidata.base),
    )
    with TestClient(create_app(at_fake)) as test_client:
        wait_for_initial_scan(test_client)
        yield test_client


def read(tmp_path: Path, wikidata: Wikidata, item: str = "Q1") -> Article | None:
    """Return the article about an item."""
    sites = WikidataSites(wikidata.base, wikidata.base, wikipedia_at(wikidata.base))

    async def ask() -> Article | None:
        async with SourceClient(WIKIPEDIA, Courtesy(tmp_path, sites)) as client:
            return await article_about(client.fetch, sites, item)

    return asyncio.run(ask())


def test_it_is_built_in_on_and_after_wikiart(client: TestClient) -> None:
    sources = listed(client)
    assert list(sources)[-2:] == ["wikiart", "wikipedia"]
    wikipedia = sources["wikipedia"]
    assert (wikipedia["built_in"], wikipedia["enabled"]) == (True, True)
    assert wikipedia["receives_contact"] is True
    assert client.delete("/api/sources/wikipedia").status_code == 409


def test_sources_stored_before_it_was_there_get_it(
    client: TestClient, settings: Settings
) -> None:
    """After WikiArt, before those of the user, and it can be switched off."""
    client.put("/api/sources/the-met/enabled", json={"enabled": False})
    file = settings.data_dir / "sources.json"
    stored = json.loads(file.read_text())
    kept = [one for one in stored["holds"] if one["id"] != "wikipedia"]
    own = {**kept[1], "id": "own", "name": "Own"}
    file.write_text(json.dumps({**stored, "holds": [*kept, own]}))

    assert list(listed(client))[-3:] == ["wikiart", "wikipedia", "own"]
    assert listed(client)["wikipedia"]["enabled"] is True
    client.put("/api/sources/wikipedia/enabled", json={"enabled": False})
    assert listed(client)["wikipedia"]["enabled"] is False


def test_a_search_has_the_facts_of_wikidata_and_the_introduction(
    asking: TestClient, wikidata: Wikidata
) -> None:
    [found] = look_up(asking, "wikipedia", "bedroom arles")
    assert (found["title"], found["artist"], found["year"]) == (
        "The Bedroom",
        "Vincent van Gogh",
        1888,
    )
    assert found["description"] == INTRO.strip()
    assert found["link"].endswith("/en.wikipedia/wiki/Bedroom_in_Arles")
    assert found["picture_url"]
    assert "wikidata_id" not in found


def test_a_search_leaves_out_what_is_no_work_of_art(
    asking: TestClient, wikidata: Wikidata
) -> None:
    """Such as the artist, a page without an item, and nothing at all."""
    wikidata.items["Q9"] = work({"en": "Bedroom singer"}, kind=HUMAN)
    wikidata.articles["en"] = {
        "Bedroom singer": ("Q9", "A bedroom in Arles made them famous."),
        **wikidata.articles["en"],
    }
    results = look_up(asking, "wikipedia", "bedroom arles")
    assert [one["title"] for one in results] == ["The Bedroom"]
    assert look_up(asking, "wikipedia", "nothing like it") == []


def test_an_error_of_wikipedia_is_told(asking: TestClient, wikidata: Wikidata) -> None:
    wikidata.wikipedia_broken = True
    response = asking.post("/api/sources/wikipedia/search", json={"words": "bedroom"})
    assert response.status_code == 502
    assert response.json()["detail"] == told(
        "source-answer-unexpected", source="Wikipedia"
    )


def test_wikipedia_and_wikidata_hear_who_asks(
    asking: TestClient, wikidata: Wikidata
) -> None:
    set_contact(asking, CONTACT)
    look_up(asking, "wikipedia", "bedroom arles")
    agents = {one["headers"]["user-agent"] for one in wikidata.requests}
    [agent] = agents
    assert agent.endswith(f"({CONTACT})")


def test_an_article_is_its_prose_without_lists(
    tmp_path: Path, wikidata: Wikidata
) -> None:
    article = read(tmp_path, wikidata)
    assert article is not None
    assert (article.title, article.language) == ("Bedroom in Arles", "en")
    assert article.text.startswith(INTRO.strip())
    assert article.text.endswith("The bed is of pale wood.")
    assert "==" not in article.text and "list" not in article.text


def test_a_stub_gives_way_to_an_article_in_another_language(
    tmp_path: Path, wikidata: Wikidata
) -> None:
    german = "Das Schlafzimmer in Arles ist ein Gemälde. " * 6
    wikidata.items["Q1"] = in_wikipedia(BEDROOM, en="Bedroom", de="Das Schlafzimmer")
    wikidata.articles = {
        "en": {"Bedroom": ("Q1", STUB)},
        "de": {"Das Schlafzimmer": ("Q1", german)},
    }
    article = read(tmp_path, wikidata)
    assert article is not None
    assert (article.language, article.text) == ("de", german.strip())
    assert article.link.endswith("/de.wikipedia/wiki/Das_Schlafzimmer")


@pytest.mark.parametrize(
    "article",
    [("Q1", STUB), ("Q999", TEXT)],
    ids=["a stub", "about something else"],
)
def test_without_a_useful_article_there_is_none(
    tmp_path: Path, wikidata: Wikidata, article: tuple[str, str]
) -> None:
    wikidata.articles["en"] = {"Bedroom in Arles": article}
    assert read(tmp_path, wikidata) is None
    assert read(tmp_path, wikidata, "Q2") is None  # It has no article at all.


def test_a_long_article_is_cut(tmp_path: Path, wikidata: Wikidata) -> None:
    wikidata.articles["en"] = {"Bedroom in Arles": ("Q1", "word " * 5_000)}
    article = read(tmp_path, wikidata)
    assert article is not None
    assert len(article.text) <= MAX_TEXT


def test_a_broken_wikipedia_is_no_missing_article(
    tmp_path: Path, wikidata: Wikidata
) -> None:
    wikidata.wikipedia_broken = True
    with pytest.raises(SourceError):
        read(tmp_path, wikidata)


def test_a_section_after_a_list_is_kept() -> None:
    text = "One.\n== References ==\nBook.\n=== More ===\nBook.\n== Style ==\nTwo."
    assert prose(text) == "One.\n\nTwo."


@pytest.mark.parametrize(
    "heading",
    [
        *("References", "See also", "Further reading", "External links"),
        *("Referenties", "Zie ook", "Bronnen", "Literatuur", "Externe links"),
        *("Einzelnachweise", "Siehe auch", "Literatur", "Weblinks", "Anmerkungen"),
        *("Références", "Voir aussi", "Notes et références", "Liens externes"),
        *("Referencias", "Véase también", "Bibliografía", "Enlaces externos"),
        *("Note", "Voci correlate", "Bibliografia", "Collegamenti esterni"),
    ],
)
def test_a_description_stops_before_its_references(heading: str) -> None:
    """In each language that is read."""
    assert prose(f"One.\n\n== {heading} ==\nA book.") == "One."


def result(**known: Any) -> SourceResult:
    empty = dict.fromkeys(("title", "artist", "year", "style", "description"))
    return SourceResult(**{**empty, "tags": (), "picture": None, "link": None, **known})


@pytest.mark.parametrize(
    ("known", "item"),
    [
        ({"wikidata_id": "Q7"}, "Q7"),
        ({"link": "https://www.artic.edu/artworks/28560"}, "Q1"),
        ({"link": "https://www.artic.edu/artworks/28560/the-bedroom"}, "Q1"),
        ({"link": "https://www.metmuseum.org/art/collection/search/436"}, "Q1"),
        ({"link": "https://www.wikiart.org/en/vincent-van-gogh/bedroom-1888"}, "Q1"),
        ({"link": "https://www.artic.edu/artworks/1"}, None),
        ({"link": "https://museum.example/artworks/28560"}, None),
        ({}, None),
    ],
)
def test_the_item_of_a_result(
    tmp_path: Path, wikidata: Wikidata, known: dict[str, Any], item: str | None
) -> None:
    """From the source itself, or by its page at a museum, never by its title."""
    wikidata.items["Q1"] = work(
        {"en": "The Bedroom"},
        P4610=[text_value("28560")],
        P3634=[text_value("436")],
        P6002=[text_value("vincent-van-gogh/bedroom-1888")],
    )
    sites = WikidataSites(wikidata.base, wikidata.base, wikipedia_at(wikidata.base))

    async def ask() -> str | None:
        async with SourceClient(WIKIPEDIA, Courtesy(tmp_path, sites)) as client:
            return await item_of(client.fetch, sites, result(**known))

    assert asyncio.run(ask()) == item
