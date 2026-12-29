"""A work that gets another match waits by itself for the languages that it had texts
in, and nothing else does."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, USER, Origin
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from artwall.curator.model.store import ModelStore
from support.curator_runs import mark_folders
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.many_translations import carried_out
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_status
from support.translating import (
    CHICAGO,
    HARVEST,
    MILL,
    QUAY,
    at_wikidata,
    finished,
    know,
    order,
    save_found,
    stop,
    titles,
    translations,
    until,
)
from support.translating_works import NOTITIES, state, words
from support.translator import WHOLE, Translator, dutch
from support.work_texts import give_texts, stored_texts

REAPER = "The Reaper"
ABOUT = "A man cuts the corn, and the sun is hot behind him on that day."
NOTES = "This is another painting than the one that I found at first."


@pytest.fixture
def both(dutch_wall: TestClient, translator: Translator) -> TestClient:
    """All of it in English and in Dutch, while Artwall is in English."""
    carried_out(dutch_wall)
    speak(dutch_wall, "en")
    translator.asked.clear()
    return dutch_wall


def another(origin: Origin, title: str = REAPER, **more: Any) -> Curation:
    by_curator = Origin("curator", origin.name, origin.link)
    fields: dict[Any, Any] = {
        "title": (title, origin),
        "artist": ("Vincent van Gogh", origin),
        "description": (ABOUT, by_curator),
    }
    return Curation("curated", NOTES, fields=fields, **more)


def waits(client: TestClient, path: str = HARVEST) -> bool:
    """Tell whether a work waits for its Dutch."""
    speak(client, "nl")
    try:
        return state(client, path)[1]
    finally:
        speak(client, "en")


def nothing_happens(client: TestClient, translator: Translator) -> None:
    """Look a while whether anything is translated."""
    time.sleep(0.3)
    assert translator.asked == []
    assert queue_status(client)["translating"] is None


def test_it_gets_its_other_language_again_about_the_new_match(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    know(wikidata, "Q20", REAPER)
    origin = at_wikidata(wikidata, "Q20")

    save_found(both, HARVEST, another(origin))
    until(lambda: words(both)["notes"] == dutch(NOTES))

    assert words(both) == {
        "title": "The Reaperje",
        "description": dutch(ABOUT),
        "notes": dutch(NOTES),
    }
    assert titles(both, HARVEST)["nl"] == ("The Reaperje", origin.link)
    assert not any(
        stored_texts(both, part, HARVEST)["nl"].outdated  # type: ignore[arg-type]
        for part in ("title", "description", "notes")
    )
    assert words(both, "en")["description"] == ABOUT
    # Only this work, and nobody ordered it.
    assert translator.about() == [WHOLE]
    assert translations(both)["orders"] == []


def test_what_a_user_typed_stays_in_every_language(
    both: TestClient, wikidata: Wikidata
) -> None:
    mine = Text("Mijn oogst bij het dorp, op een hete dag.", USER)
    give_texts(both, "description", HARVEST, nl=mine)

    save_found(both, HARVEST, another(at_wikidata(wikidata, "Q20")))
    until(lambda: words(both)["notes"] == dutch(NOTES))

    assert stored_texts(both, "description", HARVEST)["nl"] == mine


def test_the_same_match_again_queues_nothing(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    before = words(both)

    save_found(both, HARVEST, another(at_wikidata(wikidata, "Q10"), "The Harvest"))

    nothing_happens(both, translator)
    # The notes are of the earlier run, and wait for an order.
    assert words(both) == before
    speak(both, "nl")
    assert state(both) == (True, False)


def test_neither_does_the_same_work_from_another_source(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    """The museum's page and the item in Wikidata are of one work."""
    museum = Origin("source", "The Met", "https://www.metmuseum.org/art/20")
    item = at_wikidata(wikidata, "Q10").link
    assert item is not None

    found = another(museum, "The Harvest", pages_read=(museum.link or "", item))
    save_found(both, HARVEST, found)

    nothing_happens(both, translator)
    assert not stored_texts(both, "title", HARVEST)["nl"].outdated


def test_neither_does_a_run_without_a_match(
    both: TestClient, translator: Translator
) -> None:
    save_found(both, HARVEST, Curation("unable-to-match", "Found nothing."))

    nothing_happens(both, translator)
    assert detail(both, HARVEST)["curation_status"] == "curated"


def take_over(client: TestClient, path: str, *fields: str) -> None:
    """Have a user take these details of a work over for the harvest, by hand."""
    work = detail(client, path)
    found = dict.fromkeys(fields, work["id"])
    save(client, {**{one: work[one] for one in fields}, "found": found}, HARVEST)


def test_a_match_that_a_user_takes_over_by_hand_counts_too(both: TestClient) -> None:
    """Its title in Dutch was the one of a source, for the earlier match."""
    en = stored_texts(both, "title", MILL)["en"]
    give_texts(both, "title", MILL, en=en)
    english = stored_texts(both, "description", MILL)["en"]
    give_texts(both, "description", MILL, en=english)
    mine = Text("Zo noemde ik het zelf.", USER)
    give_texts(both, "notes", HARVEST)

    tell_queue(both, "pause")
    take_over(both, MILL, "title", "artist", "description")

    assert stored_texts(both, "title", HARVEST)["nl"].outdated
    assert stored_texts(both, "description", HARVEST)["nl"].outdated
    assert waits(both)
    give_texts(both, "description", HARVEST, en=english, nl=mine)
    tell_queue(both, "continue")
    until(lambda: words(both)["title"] == "The Millje")
    assert stored_texts(both, "description", HARVEST)["nl"] == mine


def test_only_the_description_of_another_work_is_no_other_match(
    both: TestClient, translator: Translator
) -> None:
    take_over(both, MILL, "description")

    nothing_happens(both, translator)
    assert not stored_texts(both, "title", HARVEST)["nl"].outdated


def test_new_art_that_a_user_described_is_only_curated(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    """Its first match is no other one."""
    give_texts(both, "description", QUAY, nl=Text("Een kade bij avond.", USER))

    save_found(both, QUAY, another(at_wikidata(wikidata, "Q20")))

    nothing_happens(both, translator)


def test_who_never_switched_notices_nothing(
    before: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    """A model can have written in another language by mistake, and sources give titles
    in every language."""
    found = another(at_wikidata(wikidata, "Q10"), titles={"en": "A", "nl": "B"})
    save_found(before, HARVEST, found)
    give_texts(before, "notes", HARVEST, nl=Text("Ik vond het.", CURATOR))

    save_found(before, HARVEST, another(at_wikidata(wikidata, "Q20")))

    nothing_happens(before, translator)


def test_a_title_that_only_a_source_gave_is_no_language_that_it_had(
    both: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    title = Text("De molen", at_wikidata(wikidata, "Q11"))
    give_texts(both, "title", MILL, nl=title, en=Text("The Mill", title.origin))
    give_texts(both, "description", MILL, en=Text(ABOUT, CURATOR))
    give_texts(both, "notes", MILL)

    save_found(both, MILL, another(at_wikidata(wikidata, "Q20")))

    nothing_happens(both, translator)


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
