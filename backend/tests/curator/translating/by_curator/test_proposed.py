"""The suggestions for the lists and the proposal that wait, in an order for
everything."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.curation import Curation, Suggested
from support.edit_requests import detail
from support.language_requests import speak
from support.list_requests import add, entry, lists, names
from support.many_translations import carried_out
from support.proposing import confirmed, proposal, waiting
from support.translating import HARVEST, MILL, save_found, translations
from support.translator import Translator, dutch

ABOUT_CLOUDS = "Any sky with many clouds in it."


@pytest.fixture
def suggested(before: TestClient) -> TestClient:
    """The Curator suggested clouds for two works, and dismissed is a suggestion of
    ships."""
    for path in (HARVEST, MILL):
        both = (
            Suggested("tag", "Clouds", ABOUT_CLOUDS),
            Suggested("tag", "Ships", "Every work with a ship in it."),
        )
        save_found(before, path, Curation("curated", "Found it.", suggestions=both))
    before.delete(
        "/api/lists/suggestions/tags", params={"name": "Ships"}
    ).raise_for_status()
    speak(before, "nl")
    return before


def suggestion(client: TestClient) -> dict[str, Any]:
    [found] = proposal(client)["suggestions"]["tags"]
    return dict(found)


def test_a_suggestion_shows_in_dutch_and_gives_its_works_the_entry(
    suggested: TestClient, translator: Translator
) -> None:
    assert suggestion(suggested)["name"] == "Clouds"
    carried_out(suggested)

    now = suggestion(suggested)
    assert (now["name"], now["language"], now["works"]) == ("Cloudsje", "nl", 2)
    assert (now["first_name"], now["description"]) == ("Clouds", dutch(ABOUT_CLOUDS))
    # What was dismissed goes nowhere.
    assert "Ships" not in str(translator.names_asked())
    speak(suggested, "en")
    assert suggestion(suggested)["name"] == "Clouds"
    speak(suggested, "nl")

    by = {"name": now["first_name"]}
    suggested.post("/api/lists/suggestions/tags", json=by).raise_for_status()

    for path in (HARVEST, MILL):
        assert "Cloudsje" in detail(suggested, path)["tags"]
    added = entry(lists(suggested), "tags", "Cloudsje")
    assert (added["language"], added["description"]) == (None, dutch(ABOUT_CLOUDS))
    speak(suggested, "en")
    assert entry(lists(suggested), "tags", "Clouds")["description"] == ABOUT_CLOUDS
    assert not translations(suggested)["is_offered"]


def test_one_with_the_name_of_an_entry_is_added_beside_it(
    suggested: TestClient, translator: Translator
) -> None:
    add(suggested, "tags", "Wolken")
    translator.called = {"Clouds": "Wolken"}
    carried_out(suggested)

    shown = {"name": "Wolken"}
    suggested.post("/api/lists/suggestions/tags", json=shown).raise_for_status()

    assert names(lists(suggested), "tags").count("Wolken") == 2
    speak(suggested, "en")
    assert "Clouds" in detail(suggested, HARVEST)["tags"]


def test_a_dismissed_one_is_known_by_its_dutch_name_too(
    suggested: TestClient,
) -> None:
    carried_out(suggested)
    suggested.delete(
        "/api/lists/suggestions/tags", params={"name": "Cloudsje"}
    ).raise_for_status()

    again = (Suggested("tag", "Cloudsje", "Een lucht met wolken en de zon."),)
    save_found(suggested, MILL, Curation("curated", "Weer.", suggestions=again))

    assert proposal(suggested)["suggestions"]["tags"] == []


def test_a_proposal_shows_in_dutch_and_is_confirmed_in_every_language(
    before: TestClient, translator: Translator
) -> None:
    waiting(before, styles=["Pointillism", "Baroque"], tags=["Waves", "Surf"])
    translator.called = {"Waves": "Golven", "Surf": "Golven"}
    speak(before, "nl")

    carried_out(before)

    now = proposal(before)["proposal"]
    assert now["language"] == "nl"
    assert [one["name"] for one in now["styles"]] == ["Pointillismje", "Barok"]
    # So that nobody has two of one name to choose from.
    assert [one["name"] for one in now["tags"]] == ["Golven", "Surf"]
    assert {one["reason_language"] for one in now["styles"]} == {"nl"}
    assert "Abstracte kunst" in str(now["left_out"]["styles"])
    keep = {
        name: [
            {"name": one["name"], "description": one["description"]}
            for one in now[name]
        ]
        for name in ("styles", "tags")
    }
    keep["tags"][1]["description"] = "Mijn eigen woorden."

    confirmed(before, **keep)

    speak(before, "en")
    tags = lists(before)
    assert set(names(tags, "tags")) >= {"Waves", "Surf"}
    assert entry(tags, "tags", "Waves")["description"] == "Works of Waves."
    speak(before, "nl")
    tags = lists(before)
    assert set(names(tags, "styles")) >= {"Pointillismje", "Barok"}
    assert entry(tags, "tags", "Surf")["description"] == "Mijn eigen woorden."


def test_a_page_with_the_proposal_from_before_can_still_confirm_it(
    before: TestClient,
) -> None:
    """The user changed a description in it, while the Curator translated it."""
    waiting(before, tags=["Waves"])
    speak(before, "nl")
    carried_out(before)
    body = {
        "styles": [],
        "collections": [],
        "tags": [{"name": "Waves", "description": "All of the sea."}],
        "language": "en",
    }

    answer = before.post("/api/lists/proposal/confirm", json=body)

    assert answer.status_code == 200, answer.text
    assert entry(answer.json(), "tags", "Wavesje")["description_language"] == "en"
    speak(before, "en")
    assert entry(lists(before), "tags", "Waves")["description"] == "All of the sea."


def test_who_switches_without_an_order_sees_a_proposal_as_it_was(
    before: TestClient,
) -> None:
    waiting(before, styles=["Pointillism", "Baroque"])
    speak(before, "nl")

    now = proposal(before)["proposal"]

    assert now["language"] == "en"
    assert [one["name"] for one in now["styles"]] == ["Pointillism", "Baroque"]


@pytest.mark.parametrize("how", ["add", "dismiss"])
def test_the_first_name_goes_before_what_another_one_is_called(
    before: TestClient, translator: Translator, how: str
) -> None:
    """“Arts” is Dutch for a doctor, and an English word of its own."""
    both = (
        Suggested("tag", "Doctor", "Anyone who heals the sick people."),
        Suggested("tag", "Arts", "All of the arts and crafts here."),
    )
    save_found(before, HARVEST, Curation("curated", "Found it.", suggestions=both))
    speak(before, "nl")
    translator.called = {"Doctor": "Arts", "Arts": "Kunsten"}
    carried_out(before)
    before.delete(
        "/api/lists/suggestions/tags", params={"name": "Doctor"}
    ).raise_for_status()
    assert suggestion(before)["name"] == "Kunsten"

    if how == "add":
        answer = before.post("/api/lists/suggestions/tags", json={"name": "Arts"})
    else:
        answer = before.delete("/api/lists/suggestions/tags", params={"name": "Arts"})

    answer.raise_for_status()
    assert proposal(before)["suggestions"]["tags"] == []
    assert ("Kunsten" in names(lists(before), "tags")) == (how == "add")
