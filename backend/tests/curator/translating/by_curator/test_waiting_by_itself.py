"""How a work that got another match waits without an order: who hears of it, stopping
it, and beside an order."""

from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR
from artwall.artworks.texts import Text
from artwall.curator.model.store import ModelStore
from support.another_match import NOTES, another, nothing_happens, waits
from support.curator_runs import mark_folders
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_status
from support.translating import (
    CHICAGO,
    HARVEST,
    MILL,
    at_wikidata,
    finished,
    order,
    save_found,
    stop,
    translations,
    until,
)
from support.translating_works import NOTITIES, words
from support.translator import Translator, dutch
from support.work_texts import give_texts, stored_texts


def test_stopping_takes_it_out_and_it_is_offered_again(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    tell_queue(both, "pause")
    save_found(both, HARVEST, another(at_wikidata(wikidata, "Q20")))
    assert waits(both)

    stop(both)
    tell_queue(both, "continue")

    nothing_happens(both, translator)
    assert stored_texts(both, "description", HARVEST)["nl"].outdated
    speak(both, "nl")
    told = translations(both)
    assert (told["is_offered"], told["works_lacking"]) == (True, 1)


def test_settings_hears_of_what_waits_by_itself(
    both: TestClient, wikidata: Wikidata
) -> None:
    """Of both languages at the same time, and of no work for which a user asked."""
    assert translations(both)["can_translate_again"] is False
    tell_queue(both, "pause")
    found = another(at_wikidata(wikidata, "Q20"))
    save_found(both, HARVEST, found)
    speak(both, "nl")

    told = translations(both)

    waits = {"works": 1, "languages": ["nl"], "curator_waits_for": "paused"}
    assert told["by_itself"] == waits
    # The one that lacks its Dutch is the one that waits for it.
    assert (told["works_lacking"], told["is_offered"]) == (1, False)
    assert told["can_translate_again"] is False
    in_dutch = replace(another(CHICAGO), notes=NOTITIES, language="nl")
    save_found(both, MILL, in_dutch)
    save_found(both, HARVEST, in_dutch)
    assert translations(both)["by_itself"] == {
        **waits,
        "works": 2,
        "languages": ["en", "nl"],
    }

    told = stop(both)

    assert (told["by_itself"], told["orders"]) == (None, [])
    assert told["is_offered"]


def test_an_order_takes_it_along_and_ends(both: TestClient, wikidata: Wikidata) -> None:
    """It waits after all new art by itself, and an order goes before that."""
    tell_queue(both, "pause")
    mark_folders(both, {"Photos": "art"})
    tell_queue(both, "start")
    save_found(both, HARVEST, another(at_wikidata(wikidata, "Q20")))
    speak(both, "nl")

    [now] = order(both)["orders"]

    assert (now["works"], now["done"]) == (1, 0)
    assert queue_status(both)["leads"] == "translating"
    stop(both)


def test_without_a_model_it_does_not_wait(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    tell_queue(both, "pause")
    save_found(both, HARVEST, another(at_wikidata(wikidata, "Q20")))
    store = both.app.state.settings.data_dir  # type: ignore[attr-defined]
    ModelStore(store).remove()

    until(lambda: not waits(both))

    assert stored_texts(both, "description", HARVEST)["nl"].outdated
    assert translator.asked == []


def test_it_is_not_counted_in_the_order_that_runs(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    """Unless it is one of its works already."""
    give_texts(both, "notes", MILL, en=Text(NOTES, CURATOR))
    translator.holds = lambda _: True
    order(both, "nl")
    assert translator.held.wait(10)

    save_found(both, HARVEST, another(at_wikidata(wikidata, "Q20")))

    [now] = translations(both)["orders"]
    assert (now["works"], now["done"]) == (1, 0)
    assert waits(both)
    translator.gate.set()
    finished(both)
    until(lambda: words(both)["notes"] == dutch(NOTES))
