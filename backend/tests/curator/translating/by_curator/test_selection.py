"""Translating only the works that a search and filters choose, with the names on
them."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.curator_runs import stored
from support.edit_requests import save
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.list_requests import add, id_of
from support.many_translations import carried_out
from support.naming import switch_source
from support.queue_requests import ask as tell_queue
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    PHOTO,
    finished,
    held,
    order,
    shown,
    translations,
    until,
)
from support.translator import Translator

ADDRESS = "/api/translations/selection"


def counted(client: TestClient, **filters: Any) -> int:
    answer = client.get(ADDRESS, params=filters)
    assert answer.status_code == 200, answer.text
    works: int = answer.json()["works"]
    return works


def order_these(client: TestClient, language: str = "nl", **filters: Any) -> int:
    answer = client.post(ADDRESS, params=filters, json={"language": language})
    assert answer.status_code == 202, answer.text
    works: int = answer.json()["works"]
    return works


@pytest.fixture
def two_tags(before: TestClient) -> TestClient:
    """The mill has the tag Swell, and the bridge has Foam. Nothing has Surge."""
    for name in ("Foam", "Surge"):
        add(before, "tags", name)
    save(before, {"tags": ["Foam"]}, BRIDGE)
    speak(before, "nl")
    return before


def test_only_the_works_on_the_wall_and_their_names_are_in_it(
    two_tags: TestClient, translator: Translator
) -> None:
    assert counted(two_tags) == 3
    assert counted(two_tags, q="Mill") == 1

    assert order_these(two_tags, q="Mill") == 1
    [now] = translations(two_tags)["orders"]
    assert (now["works"], now["by_curator"]) == (1, True)
    told = finished(two_tags)

    assert shown(two_tags, MILL)[0] == "The Millje"
    assert shown(two_tags, BRIDGE)[0] == "The Bridge"
    assert set(translator.names_asked()) == {"Swell"}
    # The others are still offered.
    assert (told["works_lacking"], told["names_lacking"]) == (2, 2)
    assert counted(two_tags, q="Mill") == 0


def test_a_work_of_which_only_a_tag_is_missing_counts(
    two_tags: TestClient, translator: Translator
) -> None:
    carried_out(two_tags)
    speak(two_tags, "en")
    save(two_tags, {"tags": ["Brand new"]}, HARVEST)
    speak(two_tags, "nl")
    translator.asked.clear()
    assert translations(two_tags)["works_lacking"] == 0

    assert counted(two_tags) == 1
    assert order_these(two_tags, q="oogst") == 1
    finished(two_tags)

    assert set(translator.names_asked()) == {"Brand new"}
    assert counted(two_tags) == 0


def test_the_works_are_those_on_the_wall_when_it_is_pressed(
    two_tags: TestClient, translator: Translator
) -> None:
    """The wall can change after they were counted."""
    assert counted(two_tags, tag="Foam") == 1
    both = {"tags": ["Foam", "Swell"]}
    save(two_tags, both, MILL)

    assert order_these(two_tags, tag="Foam") == 2
    finished(two_tags)

    # By its first name, because the tag has another one now.
    assert counted(two_tags, tag="Foam") == 0
    assert order_these(two_tags, tag="Foam") == 0
    assert translations(two_tags)["orders"] == []


def test_it_joins_the_order_for_everything_and_the_other_way_round(
    two_tags: TestClient, translator: Translator
) -> None:
    tell_queue(two_tags, "pause")
    order_these(two_tags, q="Mill")

    order(two_tags)
    order_these(two_tags, q="Bridge")

    [now] = translations(two_tags)["orders"]
    assert (now["works"], now["done"]) == (3, 0)
    tell_queue(two_tags, "continue")
    told = finished(two_tags)
    assert (told["works_lacking"], told["names_lacking"]) == (0, 0)
    asked = translator.names_asked()
    assert len(asked) == len(set(asked))


def test_two_languages_wait_together_also_for_the_same_work(
    two_tags: TestClient, here: Settings, translator: Translator
) -> None:
    """Each in the order in which they were asked for."""
    stored(here.data_dir, at_once=1)
    entry_id = id_of(two_tags, "tags", "Foam")
    add(two_tags, "tags", "Mist boven zee")
    save(two_tags, {"tags": ["Mist boven zee"]}, HARVEST)
    tell_queue(two_tags, "pause")
    order(two_tags)
    speak(two_tags, "en")
    assert counted(two_tags, q="Harvest") == 1

    order_these(two_tags, "en", q="Harvest")

    told = translations(two_tags)
    assert [one["language"] for one in told["orders"]] == ["nl", "en"]
    # Once the sources were asked for both.
    until(
        lambda: {one["step"] for one in translations(two_tags)["orders"]} == {"names"}
    )
    tell_queue(two_tags, "continue")
    finished(two_tags)
    assert id_of(two_tags, "tags", "Mist boven zeeje")
    speak(two_tags, "nl")
    assert id_of(two_tags, "tags", "Foamje") == entry_id
    assert translator.names_asked()[-1] == "Mist boven zee"


def test_who_never_switched_and_who_has_no_model(before: TestClient) -> None:
    save(before, {"title": "Mijn oogst", "language": "nl"}, HARVEST)
    assert counted(before) == 0
    before.delete("/api/curator/model").raise_for_status()
    speak(before, "nl")

    answer = before.post(ADDRESS, json={"language": "nl"})

    assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "no-model")
    assert before.post(ADDRESS, json={"language": "tlh"}).status_code == 422


def test_other_pictures_never_count(two_tags: TestClient) -> None:
    save(two_tags, {"title": "Beach", "language": "en"}, PHOTO)

    assert counted(two_tags, q="Beach") == 0
    assert order_these(two_tags, q="Beach") == 0
    until(lambda: not translations(two_tags)["orders"])


def test_an_order_that_only_asks_a_source_that_is_off_holds_up_nothing(
    two_tags: TestClient, here: Settings, wikidata: Wikidata
) -> None:
    """It was made without a model, and waits for the source."""
    two_tags.delete("/api/curator/model").raise_for_status()
    with held(
        wikidata, lambda: switch_source(two_tags, "Wikidata", on=False)
    ) as switched:
        order(two_tags)
        until(lambda: switched)
    until(lambda: translations(two_tags)["orders"][0]["waits_for"] == ["Wikidata"])
    stored(here.data_dir)

    order_these(two_tags, q="Mill")

    until(lambda: shown(two_tags, MILL)[0] == "The Millje")
    # The mill is only done a moment after its title is there.
    until(lambda: translations(two_tags)["orders"][0]["waits_for"] == ["Wikidata"])


@pytest.mark.parametrize("ends", ["failed", "done"])
def test_a_work_that_is_asked_for_again_counts_once(
    two_tags: TestClient, translator: Translator, ends: str
) -> None:
    """While its order still runs, after it failed or was done. The same goes for its
    names."""
    if ends == "failed":
        translator.breaks_on = {"shows The Harvest"}
    translator.holds = lambda asked: "shows The Mill" in asked.text
    order(two_tags)
    until(lambda: translations(two_tags)["orders"][0]["done"] == 2)
    if ends == "done":
        speak(two_tags, "en")
        save(two_tags, {"description": "Something else."}, HARVEST)
        speak(two_tags, "nl")
    [before] = translations(two_tags)["orders"]
    tell_queue(two_tags, "pause")

    assert order_these(two_tags, q="oogst") == 1

    [now] = translations(two_tags)["orders"]
    assert (now["works"], now["done"]) == (3, 1)
    assert (now["names"], now["names_done"]) == (before["names"], before["names"])
    translator.breaks_on = set()
    translator.gate.set()
    tell_queue(two_tags, "continue")
    assert finished(two_tags)["works_lacking"] == 0


def test_a_name_that_failed_and_is_asked_for_again_counts_once(
    two_tags: TestClient, translator: Translator
) -> None:
    translator.refuses = {"Swell"}
    translator.holds = lambda asked: asked.about != "names"
    order(two_tags)
    assert translator.held.wait(10)
    [before] = translations(two_tags)["orders"]
    assert before["names"] == before["names_done"]
    tell_queue(two_tags, "pause")

    order_these(two_tags, q="Mill")

    [now] = translations(two_tags)["orders"]
    assert (now["names"], now["names_done"]) == (before["names"], before["names"] - 1)
    translator.gate.set()
