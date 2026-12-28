"""Taking over by hand what a source has in several languages, on the label in each of
them."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.artworks.origins import CURATOR, Origin
from artwall.artworks.texts import Text
from artwall.core.config import Settings
from support.artist_names import stored_names
from support.client import wait_for_initial_scan
from support.edit_requests import detail, save
from support.fake_source import BEDROOM, Museum
from support.fake_wikidata import Wikidata, item_id, name, open_wikidata, work
from support.language_requests import speak
from support.lookup_requests import add_museum, look_up, settings_with_pictures
from support.pictures_to_add import mark
from support.work_texts import described, give_texts, titled

LILIES = {"en": "Water Lilies", "nl": "Waterlelies"}
OLDER = Origin("source", "Older", "https://older.example/1")


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    with open_wikidata() as wikidata:
        wikidata.items = {
            "Q1": work(LILIES, P170=[item_id("Q5")]),
            "Q5": name("Raphael", nl="Rafaël"),
        }
        yield wikidata


@pytest.fixture
def client(settings: Settings, wikidata: Wikidata) -> Iterator[TestClient]:
    here = replace(
        settings, wikidata_address=wikidata.base, commons_address=wikidata.base
    )
    with TestClient(create_app(here)) as test_client:
        wait_for_initial_scan(test_client)
        # Only art can lack a translation.
        mark(test_client, "Albums", "art")
        yield test_client


def lilies(client: TestClient) -> dict[str, Any]:
    [found] = look_up(client, "wikidata", "lilies")
    return found


def taken(
    found: dict[str, Any], language: str | None = None, **values: Any
) -> dict[str, Any]:
    """Return what a form in a language sends once it is filled in with values of a
    result."""
    form = {} if language is None else {"language": language}
    return {**form, **values, "found": dict.fromkeys(values, found["reference"])}


def on_the_label(client: TestClient, part: str = "title") -> dict[str, tuple[str, str]]:
    """Return what the label shows in each language, with who gave it."""
    shown = {}
    for language in ("nl", "en"):
        speak(client, language)
        artwork = detail(client)
        origin = artwork["origins"][part]
        shown[language] = (artwork[part], origin.get("name", origin["type"]))
    return shown


def test_a_result_tells_its_texts_in_the_languages_of_artwall(
    client: TestClient, wikidata: Wikidata
) -> None:
    wikidata.items["Q1"]["labels"]["fr"] = {"language": "fr", "value": "Nymphéas"}
    found = lilies(client)
    assert found["titles"] == LILIES
    assert found["artist_names"] == {"en": "Raphael", "nl": "Rafaël"}
    assert found["descriptions"] == {}


@pytest.mark.parametrize(
    ("labels", "told"),
    [
        ({"fr": "Nymphéas"}, {"fr": "Nymphéas"}),
        ({"fr": "Nymphéas", "nl": "Waterlelies"}, None),
        ({"mul": "Nymphéas"}, {"und": "Nymphéas"}),
        # For all languages, so it is what somebody with English always saw.
        (
            {"mul": "Nymphéas", "nl": "Waterlelies"},
            {"en": "Nymphéas", "nl": "Waterlelies"},
        ),
        ({"en": "Nymphéas", "nl": "Nymphéas"}, None),
    ],
)
def test_a_result_without_an_english_title_tells_the_one_that_there_is(
    client: TestClient,
    wikidata: Wikidata,
    labels: dict[str, str],
    told: dict[str, str] | None,
) -> None:
    wikidata.items["Q1"] = work(labels, description="lilies")
    assert lilies(client)["titles"] == (told or labels)


def test_a_museum_only_has_english(client: TestClient, museum: Museum) -> None:
    museum.answers["/search"] = {"data": [BEDROOM]}
    settings = settings_with_pictures(museum, name="The Met")
    assert client.put("/api/sources/the-met", json=settings).status_code == 200
    [found] = look_up(client, "the-met")
    assert found["titles"] == {"en": "The Bedroom"}
    assert found["descriptions"] == {"en": found["description"]}
    assert found["artist_names"] == {"en": "Vincent van Gogh"}


@pytest.mark.parametrize("language", ["en", "nl"])
def test_every_language_of_a_result_comes_along(
    client: TestClient, language: str
) -> None:
    """In place of what is there, whichever one the form shows."""
    give_texts(
        client,
        "title",
        en=Text("Sunset", OLDER),
        nl=Text("Zonsondergang", CURATOR, made_from="en"),
    )
    speak(client, language)

    save(client, taken(lilies(client), title=LILIES[language]))

    assert on_the_label(client) == {
        "nl": ("Waterlelies", "Wikidata"),
        "en": ("Water Lilies", "Wikidata"),
    }
    facts = detail(client)["texts"]["title"]
    assert (facts["outdated"], facts["missing"]) == (False, False)


def test_what_a_user_typed_in_another_language_stays(client: TestClient) -> None:
    save(client, {"title": "My lilies", "language": "en"})
    save(client, {"title": "Mijn lelies", "language": "nl"})
    speak(client, "nl")

    save(client, taken(lilies(client), title="Waterlelies"))

    assert on_the_label(client) == {
        "nl": ("Waterlelies", "Wikidata"),
        "en": ("My lilies", "user"),
    }


def test_a_description_that_a_user_emptied_in_another_language_stays_empty(
    client: TestClient,
) -> None:
    other = "Albums/Nested/Blue-Ray.png"
    texts = {"en": Text("Lilies.", OLDER), "nl": Text("Lelies.", OLDER)}
    give_texts(client, "description", path=other, **texts)
    give_texts(client, "description", en=Text("", Origin("user")))
    speak(client, "nl")

    save(
        client,
        {
            "description": "Lelies.",
            "found": {"description": detail(client, other)["id"]},
        },
    )

    assert described(client) == {"en": "", "nl": "Lelies."}


def test_a_value_that_is_only_in_english_is_saved_as_english(
    client: TestClient, wikidata: Wikidata
) -> None:
    """The Dutch text goes, so that the wall shows what the field did."""
    wikidata.items["Q1"] = work({"en": "Water Lilies"})
    give_texts(client, "title", en=Text("Sunset", OLDER), nl=Text("Avond", OLDER))
    speak(client, "nl")

    used = save(client, taken(lilies(client), title="Water Lilies"))

    assert used["texts"]["title"]["missing"] is True
    assert on_the_label(client) == {
        "nl": ("Water Lilies", "Wikidata"),
        "en": ("Water Lilies", "Wikidata"),
    }
    assert titled(client) == {"en": "Water Lilies"}


def test_a_filled_in_text_that_the_user_changed_is_theirs(client: TestClient) -> None:
    """Whatever the page says, and only in the language of the form."""
    save(client, taken(lilies(client), title="Waterlelies bij avond", language="nl"))

    assert titled(client) == {"und": "Sunset One", "nl": "Waterlelies bij avond"}
    assert on_the_label(client)["nl"][1] == "user"


def test_the_form_can_be_in_another_language_than_artwall(client: TestClient) -> None:
    save(client, taken(lilies(client), title="Waterlelies", language="nl"))
    assert titled(client) == {"und": "Sunset One", **LILIES}


@pytest.mark.parametrize(("language", "called"), [("en", "Raphael"), ("nl", "Rafaël")])
def test_an_artist_has_the_name_that_the_form_showed(
    client: TestClient, language: str, called: str
) -> None:
    """A new one, whose names are each in the language that the source tells."""
    speak(client, language)

    save(client, taken(lilies(client), artist=called))

    assert on_the_label(client, "artist") == {
        "nl": ("Rafaël", "Wikidata"),
        "en": ("Raphael", "Wikidata"),
    }
    assert stored_names(client) == [
        {"en": ("Raphael", "source"), "nl": ("Rafaël", "source")}
    ]


@pytest.mark.parametrize("sent", ["harbour", "haven"])
def test_a_tag_of_a_museum_becomes_the_one_that_the_user_has(
    client: TestClient, museum: Museum, sent: str
) -> None:
    """The form shows it already, and it still comes from the museum. So does a
    style."""
    museum.answers["/search"] = {
        "data": [{**BEDROOM, "term_titles": ["harbour"], "style_title": "Baroque"}]
    }
    speak(client, "nl")
    [found] = look_up(client, add_museum(client, museum))
    reference = found["reference"]

    saved = save(
        client,
        {
            "tags": [sent],
            "style": "Barok",
            "found": {"tags": {sent: reference}, "style": reference},
        },
    )

    assert saved["tags"] == ["haven"]
    assert saved["origins"]["tags"]["haven"]["name"] == "Museum"
    assert (saved["style"], saved["origins"]["style"]["name"]) == ("Barok", "Museum")
