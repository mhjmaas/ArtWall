"""An order for everything goes in its steps: the names that the sources have, the names
of artists and lists, and then each work."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.edit_requests import detail
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.many_translations import ABOUT_SWELL, carried_out, tag
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    QUAY,
    order,
    shown,
    stop,
    translations,
    until,
)
from support.translator import WHOLE, Translator, dutch


def test_everything_that_lacked_something_is_in_dutch_after_it(
    dutch_wall: TestClient, translator: Translator
) -> None:
    told = translations(dutch_wall)
    assert (told["works_lacking"], told["names_lacking"]) == (3, 1)

    done = carried_out(dutch_wall)

    assert (done["works_lacking"], done["names_lacking"]) == (0, 0)
    assert not done["is_offered"]
    # The first by Wikidata, and the others by the Curator.
    titles = [shown(dutch_wall, one)[0] for one in (HARVEST, MILL, BRIDGE)]
    assert titles == ["De oogst", "The Millje", "The Bridgeje"]
    assert detail(dutch_wall, MILL)["tags"] == ["Swellje"]
    assert tag(dutch_wall, "Swellje")["description"] == dutch(ABOUT_SWELL)
    assert detail(dutch_wall, HARVEST)["curation_status"] == "curated"
    assert translator.about() == ["names", WHOLE]
    speak(dutch_wall, "en")
    assert shown(dutch_wall, MILL)[0] == "The Mill"
    assert tag(dutch_wall, "Swell")["description"] == ABOUT_SWELL
    assert not translations(dutch_wall)["is_offered"]


def test_each_step_waits_for_the_one_before(
    dutch_wall: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    asked_at_first: list[int] = []
    wikidata.before_answering = lambda _: asked_at_first.append(len(translator.asked))
    translator.holds = lambda asked: asked.about == "names"
    order(dutch_wall)
    assert translator.held.wait(10)

    [now] = translations(dutch_wall)["orders"]

    assert (now["step"], now["by_curator"]) == ("names", True)
    # The tag, and the two artists of the art.
    assert (now["names"], now["names_done"], now["works"], now["done"]) == (3, 0, 3, 0)
    assert set(asked_at_first) == {0}
    translator.gate.set()
    until(lambda: not translations(dutch_wall)["orders"])
    assert translator.about() == ["names", WHOLE]


def test_only_names_that_lack_something_are_an_order_too(
    dutch_wall: TestClient, translator: Translator
) -> None:
    carried_out(dutch_wall)
    translator.asked.clear()
    speak(dutch_wall, "en")
    dutch_wall.post("/api/lists/tags", json={"name": "Foam"}).raise_for_status()
    speak(dutch_wall, "nl")
    told = translations(dutch_wall)
    assert (told["works_lacking"], told["names_lacking"]) == (0, 1)
    assert told["is_offered"]
    translator.holds = lambda _: True
    translator.gate.clear()

    order(dutch_wall)
    assert translator.held.wait(10)
    [now] = translations(dutch_wall)["orders"]
    assert (now["works"], now["names"], now["step"]) == (0, 1, "names")
    translator.gate.set()
    until(lambda: not translations(dutch_wall)["orders"])

    assert translator.names_asked()[:1] == ["Foam"]
    assert tag(dutch_wall, "Foamje")["language"] is None


def test_what_a_user_typed_and_cleared_stays(
    dutch_wall: TestClient, translator: Translator
) -> None:
    """Also when that happens while the order runs."""

    def edits(_: object) -> None:
        translator.before = lambda _: None
        work = detail(dutch_wall, BRIDGE)["id"]
        mine = {"title": "Mijn brug", "description": "Zelf geschreven.\n"}
        dutch_wall.patch(f"/api/art/{work}", json=mine).raise_for_status()

    translator.before = edits

    carried_out(dutch_wall)

    bridge = detail(dutch_wall, BRIDGE)
    assert (bridge["title"], bridge["description"]) == (
        "Mijn brug",
        "Zelf geschreven.",
    )


def test_stopping_keeps_what_is_done_and_takes_out_the_rest(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.holds = lambda asked: asked.about == WHOLE
    order(dutch_wall)
    assert translator.held.wait(10)

    told = stop(dutch_wall)

    assert told["orders"] == []
    assert told["names_lacking"] == 0
    assert told["works_lacking"] >= 2
    translator.gate.set()
    assert tag(dutch_wall, "Swellje")


def test_ordering_again_keeps_what_is_done_in_the_numbers(
    dutch_wall: TestClient, translator: Translator
) -> None:
    translator.holds = lambda asked: "The Bridge " in asked.text
    order(dutch_wall)
    until(lambda: translations(dutch_wall)["orders"][0]["done"] == 2)

    [now] = order(dutch_wall)["orders"]

    assert (now["works"], now["done"], now["names_done"]) == (3, 2, 3)
    translator.gate.set()
    until(lambda: not translations(dutch_wall)["orders"])


@pytest.mark.parametrize("then", ["en", "nl"])
def test_after_a_switch_halfway_it_goes_on_in_its_own_language(
    dutch_wall: TestClient, translator: Translator, then: str
) -> None:
    translator.holds = lambda asked: asked.about == WHOLE
    order(dutch_wall)
    assert translator.held.wait(10)

    speak(dutch_wall, "en")

    told = translations(dutch_wall)
    assert [one["language"] for one in told["orders"]] == ["nl"]
    assert (told["language"], told["is_offered"]) == ("en", False)
    speak(dutch_wall, then)
    translator.gate.set()
    until(lambda: not translations(dutch_wall)["orders"])
    speak(dutch_wall, "nl")
    assert shown(dutch_wall, MILL)[0] == "The Millje"
    assert not translations(dutch_wall)["is_offered"]


def test_new_art_is_curated_in_the_chosen_language_after_it(
    dutch_wall: TestClient, translator: Translator
) -> None:
    """It waits for the order, and is no part of it."""
    translator.holds = lambda asked: asked.about == WHOLE
    order(dutch_wall)
    assert translator.held.wait(10)
    dutch_wall.post("/api/curator/queue/start").raise_for_status()

    queue = dutch_wall.get("/api/curator/queue").json()
    assert queue["counts"]["waiting"] == 1
    assert detail(dutch_wall, QUAY)["curation_status"] == "waiting"
    assert translations(dutch_wall)["orders"][0]["works"] == 3
    translator.gate.set()
