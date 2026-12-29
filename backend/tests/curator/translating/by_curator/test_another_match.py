"""A work that gets another match waits by itself for the languages that it had texts
in, and nothing else does."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, USER, Origin
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from support.another_match import ABOUT, NOTES, REAPER, another, nothing_happens, waits
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.queue_requests import ask as tell_queue
from support.translating import (
    HARVEST,
    MILL,
    QUAY,
    at_wikidata,
    know,
    save_found,
    titles,
    translations,
    until,
)
from support.translating_works import state, words
from support.translator import WHOLE, Translator, dutch
from support.work_texts import give_texts, stored_texts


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
