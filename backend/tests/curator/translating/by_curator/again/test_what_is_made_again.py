"""Once nothing is missing, all that the Curator translated can be made again, such as
with a better model. Until something new is saved, the old translation stays."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, USER
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from artwall.core.codes import told
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata
from support.following import ended
from support.language_requests import speak
from support.list_requests import rename
from support.many_translations import carried_out, tag
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_status
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    finished,
    know,
    orders_in,
    save_found,
    titles,
    translations,
    until,
)
from support.translating_again import NAMES, Better, again, is_offered
from support.translating_works import NOTES, words
from support.translator import WHOLE, Asked, Translator, dutch
from support.work_texts import give_texts, stored_texts


def test_it_makes_again_what_the_curator_translated_and_nothing_else(
    in_dutch: TestClient, translator: Translator
) -> None:
    mine = Text("Zelf geschreven, over de brug en het water.", USER)
    give_texts(in_dutch, "description", BRIDGE, nl=mine, en=Text("Water.", CURATOR))
    by_source = titles(in_dutch, HARVEST)
    before = words(in_dutch, path=MILL)
    english = words(in_dutch, "en", MILL)
    assert is_offered(in_dutch)

    again(in_dutch)
    finished(in_dutch)

    mill = words(in_dutch, path=MILL)
    assert (before["title"], mill["title"]) == ("The Millje", "The Milltje")
    assert words(in_dutch, "en", MILL) == english
    assert titles(in_dutch, HARVEST) == by_source
    assert stored_texts(in_dutch, "description", BRIDGE)["nl"] == mine
    assert detail(in_dutch, MILL)["tags"] == ["Swelltje"]
    # Each name and each work once.
    assert sorted(translator.names_asked()) == NAMES
    assert translator.about() == ["names", WHOLE]
    assert len({one.text for one in translator.asked}) == len(translator.asked)
    assert is_offered(in_dutch)


def test_the_notes_go_with_their_reasons(
    before: TestClient, translator: Translator
) -> None:
    """What the Curator wrote in the language itself is no translation."""
    why = "It is a photo of a painting, and no painting."
    own = Text("Dit schreef de Curator zelf, over de molen.", CURATOR)
    reason = told("no-style-fits", why=why)
    save_found(
        before, MILL, Curation("unable-to-match", NOTES, artwalls_notes=(reason,))
    )
    give_texts(before, "description", BRIDGE, nl=own, en=Text("Water.", CURATOR))
    speak(before, "nl")
    carried_out(before)
    notes, [first] = words(before, path=MILL)["notes"], reasons(before)
    assert first == dutch(why)
    translator.__class__ = Better

    again(before)
    finished(before)

    assert words(before, path=MILL)["notes"] == f"Nu {notes}"
    assert reasons(before) == [f"Nu {first}"]
    assert stored_texts(before, "description", BRIDGE)["nl"] == own
    speak(before, "en")
    assert (words(before, "en", MILL)["notes"], reasons(before)) == (NOTES, [why])


def test_a_reason_that_was_translated_by_itself_is_made_again_too(
    before: TestClient, translator: Translator
) -> None:
    """The notes were in Dutch from the start, and the model wrote the reason in
    English."""
    why = "It is a photo of a painting, and there is no style that is right for it."
    own = "Er is niets gevonden bij deze molen, ook niet op een andere naam."
    speak(before, "nl")
    carried_out(before)
    reason = told("no-style-fits", why=why)
    found = Curation("unable-to-match", own, artwalls_notes=(reason,), language="nl")
    save_found(before, MILL, found)
    give_texts(before, "description", MILL, en=Text("The mill at sunset.", CURATOR))
    carried_out(before)
    assert reasons(before) == [dutch(why)]
    # So that nothing else of the work is made again.
    give_texts(before, "title", MILL, nl=Text("De molen", USER))
    give_texts(before, "description", MILL, nl=Text(own, USER))
    translator.__class__ = Better

    again(before)
    finished(before)

    assert reasons(before) == [f"Nu {dutch(why)}"]
    assert words(before, path=MILL)["notes"] == own


def reasons(client: TestClient) -> list[str]:
    return [one["values"]["why"] for one in detail(client, MILL)["artwalls_notes"]]


def test_the_sources_are_asked_again_and_go_before_the_curator(
    in_dutch: TestClient, wikidata: Wikidata
) -> None:
    know(wikidata, "Q11", "The Mill", "De molen")

    again(in_dutch)
    finished(in_dutch)

    assert titles(in_dutch, MILL)["nl"][0] == "De molen"
    assert stored_texts(in_dutch, "title", MILL)["nl"].origin.type == "source"


def test_the_name_of_an_artist_is_made_again_too(
    before: TestClient, translator: Translator, wikidata: Wikidata
) -> None:
    save(before, {"artist": "The Master of the Mill"}, MILL)
    speak(before, "nl")
    carried_out(before)
    assert detail(before, MILL)["artist"] == "The Master of the Millje"
    translator.__class__ = Better

    again(before)
    finished(before)

    assert detail(before, MILL)["artist"] == "The Master of the Milltje"


def test_what_a_user_types_while_it_runs_stays(
    in_dutch: TestClient, translator: Translator
) -> None:
    def edits(asked: Asked) -> None:
        # Two tasks with names can go on at the same time.
        if "Swell" not in asked.names:
            return
        translator.before = lambda _: None
        mine = {"title": "Mijn brug", "description": "Zelf geschreven.\n"}
        save(in_dutch, mine, BRIDGE)
        rename(in_dutch, "tags", "Swellje", "Golfslag")

    translator.before = edits

    again(in_dutch)
    finished(in_dutch)

    assert detail(in_dutch, MILL)["tags"] == ["Golfslag"]

    bridge = detail(in_dutch, BRIDGE)
    assert (bridge["title"], bridge["description"]) == ("Mijn brug", "Zelf geschreven.")


def test_what_is_as_it_was_counts_as_translated_and_publishes_nothing(
    in_dutch: TestClient, translator: Translator
) -> None:
    translator.__class__ = Translator
    version = in_dutch.get("/api/art").json()["snapshot"]

    again(in_dutch)
    done = ended(in_dutch)["translated"]

    assert (done["works"], done["names"]) == (3, 2)
    assert in_dutch.get("/api/art").json()["snapshot"] == version


def test_pressing_twice_makes_nothing_twice(
    in_dutch: TestClient, translator: Translator
) -> None:
    translator.holds = lambda asked: "The Bridge" in asked.text
    again(in_dutch)
    until(lambda: orders_in(translations(in_dutch))[0]["done"] == 2)
    before = translations(in_dutch)["orders"]

    assert again(in_dutch)["orders"] == before

    translator.gate.set()
    finished(in_dutch)
    assert sorted(translator.names_asked()) == NAMES


def test_what_is_missing_goes_along(
    in_dutch: TestClient, translator: Translator
) -> None:
    speak(in_dutch, "en")
    in_dutch.post("/api/lists/tags", json={"name": "Foam"}).raise_for_status()
    speak(in_dutch, "nl")
    assert not is_offered(in_dutch)

    again(in_dutch)
    finished(in_dutch)

    assert tag(in_dutch, "Foamtje") and tag(in_dutch, "Swelltje")
    assert is_offered(in_dutch)


def test_what_was_hidden_since_goes_to_nobody(
    in_dutch: TestClient, translator: Translator
) -> None:
    tell_queue(in_dutch, "pause")
    again(in_dutch)
    save(in_dutch, {"kind": "ai-image"}, MILL)
    tell_queue(in_dutch, "continue")
    finished(in_dutch)

    assert translator.heard({"The Mill"}) == set()
    assert queue_status(in_dutch)["translating"] is None
    assert words(in_dutch, path=MILL)["title"] == "The Millje"
