"""Once nothing is missing, all that the Curator translated can be made again, such as
with a better model. Until something new is saved, the old translation stays."""

from __future__ import annotations

import shutil
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, USER, Origin
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from artwall.core.codes import told
from artwall.core.config import Settings
from artwall.curator.model.store import ModelStore
from support.edit_requests import detail, save
from support.fake_wikidata import Wikidata
from support.following import ended, failed, shown_as_failed, translating_until
from support.language_requests import speak
from support.list_requests import rename
from support.many_translations import ABOUT_SWELL, carried_out, tag
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_status, queue_until
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    Opened,
    done_without_minutes,
    finished,
    know,
    orders_in,
    save_found,
    stop,
    titles,
    translations,
    until,
)
from support.translating_works import NOTES, state, words
from support.translator import WHOLE, Asked, Translator, dutch
from support.work_texts import give_texts, stored_texts

TEXTS = ("title", "description", "notes")
NAMES = ["Hieronymus Bosch", "Swell"]
"""Those that only the Curator has in Dutch."""


def again(client: TestClient, language: str = "nl") -> dict[str, Any]:
    """Press “Translate again”."""
    asked = {"language": language, "again": True}
    answer = client.post("/api/translations", json=asked)
    assert answer.status_code == 202, answer.text
    found: dict[str, Any] = answer.json()
    return found


def is_offered(client: TestClient) -> bool:
    offered: bool = translations(client)["can_translate_again"]
    return offered


class Better(Translator):
    """Another model, which calls everything otherwise, and adds a word to each text."""

    def name_of(self, name: str) -> str:
        return self.called.get(name, f"{name}tje")

    def _translated(self, told: dict[str, Any]) -> dict[str, Any]:
        given = super()._translated(told)
        for part in ("description", "notes"):
            if part in given:
                given[part] = f"Nu {given[part]}"
        for one in given.get("reasons", ()):
            one["text"] = f"Nu {one['text']}"
        return given


@pytest.fixture
def in_dutch(dutch_wall: TestClient, translator: Translator) -> TestClient:
    """All of it in Dutch by the Curator, which has a better model since."""
    carried_out(dutch_wall)
    translator.asked.clear()
    translator.__class__ = Better
    return dutch_wall


def every_text(client: TestClient) -> dict[tuple[str, str], Text]:
    """Return every text in Dutch of all works."""
    return {
        (path, part): found["nl"]
        for path in (HARVEST, MILL, BRIDGE)
        for part in TEXTS
        if "nl" in (found := stored_texts(client, part, path))  # type: ignore[arg-type]
    }


def nothing_is_lost(client: TestClient, before: dict[tuple[str, str], Text]) -> bool:
    """Tell whether every text of before is there still, or a new one."""
    now = every_text(client)
    return now.keys() == before.keys() and all(
        one.text and not one.outdated for one in now.values()
    )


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


def test_the_old_translation_shows_until_there_is_a_new_one_also_after_stopping(
    in_dutch: TestClient, translator: Translator
) -> None:
    before = every_text(in_dutch)
    swell = tag(in_dutch, "Swellje")
    translator.holds = lambda asked: asked.about == WHOLE
    again(in_dutch)
    assert translator.held.wait(10)

    assert every_text(in_dutch) == before
    assert tag(in_dutch, "Swelltje")["description"] != ABOUT_SWELL
    # Nothing is missing, so the page of a work says nothing.
    assert state(in_dutch, MILL) == (False, False)
    now = stop(in_dutch)

    assert (now["works_lacking"], now["names_lacking"]) == (0, 0)
    assert now["can_translate_again"]
    assert nothing_is_lost(in_dutch, before)
    assert swell["name"] != tag(in_dutch, "Swelltje")["name"]
    translator.gate.set()
    queue_until(in_dutch, lambda now: now["busy"] == [])
    assert nothing_is_lost(in_dutch, before)


def test_a_restart_in_the_middle_goes_on_with_the_rest(
    in_dutch: TestClient, translator: Translator, opened: Opened
) -> None:
    translator.holds = lambda asked: "The Bridge" in asked.text
    again(in_dutch)
    assert translator.held.wait(10)
    until(lambda: orders_in(translations(in_dutch))[0]["done"] == 2)

    with opened() as other:
        translator.holds = lambda _: False
        translator.asked.clear()
        finished(other)

        assert translator.names_asked() == []
        assert words(other, path=BRIDGE)["title"] == "The Bridgetje"
        assert "The Mill" not in "".join(one.text for one in translator.asked)
    translator.gate.set()


def test_it_goes_on_once_a_model_that_was_away_is_back(
    in_dutch: TestClient, translator: Translator
) -> None:
    before = every_text(in_dutch)
    translator.is_silent = True
    again(in_dutch)
    queue_until(in_dutch, lambda now: now["state"] == "lost")

    assert every_text(in_dutch) == before
    translator.is_silent = False
    done_without_minutes(in_dutch)

    assert words(in_dutch, path=MILL)["title"] == "The Milltje"


def test_what_fails_keeps_its_translation_and_is_not_told_as_missing(
    in_dutch: TestClient, translator: Translator
) -> None:
    before = words(in_dutch, path=BRIDGE)
    translator.breaks_on, translator.refuses = {"The Bridge"}, {"Swell"}
    translator.holds = lambda asked: "The Mill " in asked.text
    again(in_dutch)

    def has_failed(now: dict[str, Any]) -> bool:
        return bool(now["failed"] == 1)

    now = translating_until(in_dutch, has_failed)
    assert now["untranslated"] == []
    translator.gate.set()
    done = ended(in_dutch)

    assert words(in_dutch, path=BRIDGE) == before
    assert tag(in_dutch, "Swellje")
    assert failed(in_dutch) is None
    assert shown_as_failed(in_dutch) == set()
    # The harvest, the mill, and the name of Bosch.
    assert (done["translated"]["works"], done["translated"]["names"]) == (2, 1)
    # Nor is it told later, when something else is missing.
    save(in_dutch, {"description": None}, BRIDGE)
    speak(in_dutch, "en")
    save(in_dutch, {"title": "The New Bridge"}, BRIDGE)
    speak(in_dutch, "nl")
    assert failed(in_dutch) is None


def test_a_source_that_is_silent_is_no_reason_to_lose_a_title_or_to_tell_of_it(
    in_dutch: TestClient, here: Settings, wikidata: Wikidata
) -> None:
    wikidata.broken = True
    # An answer is remembered for 30 days.
    shutil.rmtree(here.data_dir / "source-answers")

    again(in_dutch)
    done = ended(in_dutch)

    assert words(in_dutch, path=MILL)["title"] == "The Millje"
    assert done["untranslated"] == []
    assert not translations(in_dutch)["unanswered"]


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


def test_only_who_had_something_translated_is_offered_it(
    before: TestClient, in_dutch: TestClient
) -> None:
    speak(in_dutch, "en")
    # Nothing in English is a translation.
    assert not is_offered(in_dutch)
    assert again(in_dutch, "en")["orders"] == []
    kept = Text("The Mill", Origin("curator"), made_from="nl", kept=True)
    dutch = Text("De molen", USER)
    give_texts(in_dutch, "title", MILL, en=kept, nl=dutch)
    assert is_offered(in_dutch)
    save(in_dutch, {"kind": "ai-image"}, MILL)
    assert not is_offered(in_dutch)


def test_who_never_switched_is_not_offered_it(before: TestClient) -> None:
    """A title from a file in another language was translated while curating."""
    kept = Text("The Mill", Origin("curator"), made_from="nl")
    give_texts(before, "title", MILL, en=kept, nl=Text("De molen", USER))

    assert not is_offered(before)


def test_without_a_model_nothing_starts(in_dutch: TestClient) -> None:
    ModelStore(in_dutch.app.state.settings.data_dir).remove()  # type: ignore[attr-defined]

    answer = in_dutch.post("/api/translations", json={"language": "nl", "again": True})

    assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "no-model")
    assert is_offered(in_dutch)
    assert not translations(in_dutch)["has_model"]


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
