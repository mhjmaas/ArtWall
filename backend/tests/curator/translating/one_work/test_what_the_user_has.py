"""What a user typed or cleared, before or while the Curator translates, and what a
translation of it is."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.artworks.origins import CURATOR, FILE, USER
from artwall.artworks.texts import Text
from support.edit_requests import detail, save
from support.language_requests import speak
from support.scripted_model import Script
from support.translating import HARVEST, until
from support.translating_works import (
    ALL,
    BESCHRIJVING,
    NOTITIES,
    ask,
    saving,
    state,
    told,
    translated,
    words,
)
from support.work_texts import give_texts, stored_texts


@pytest.mark.parametrize(
    ("change", "title", "description"),
    [
        ({"title": "Oogsttijd"}, "Oogsttijd", BESCHRIJVING),
        ({"description": "Mijn oma."}, "De oogst", "Mijn oma."),
        ({"title": "Mijn akker", "description": None}, "Mijn akker", ""),
    ],
)
@pytest.mark.parametrize("when", ["before", "during"])
def test_what_a_user_typed_or_cleared_in_dutch_stays(
    harvest: TestClient,
    scripts: list[Script | Model],
    change: dict[str, Any],
    title: str,
    description: str,
    when: str,
) -> None:
    script = Script([saving(**ALL)], hold_before=0 if when == "during" else None)
    if when == "before":
        save(harvest, change, HARVEST)
    scripts.append(script)

    ask(harvest)
    if when == "during":
        assert script.held.wait(10)
        save(harvest, change, HARVEST)
        script.gate.set()
    until(lambda: not state(harvest)[1])

    assert words(harvest) == {
        "title": title,
        "description": description,
        "notes": NOTITIES,
    }
    by_user = stored_texts(harvest, next(iter(change)), HARVEST)["nl"]  # type: ignore[arg-type]
    assert by_user.origin == USER


def test_a_text_that_a_user_changes_meanwhile_is_translated_anew(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    """The translation of the earlier one is about something else, and it was no failed
    try."""
    script = Script([saving(**ALL)], hold_before=0)
    again = Script([saving(description="Mijn tante schilderde dit.")])
    scripts += [script, again]

    ask(harvest)
    assert script.held.wait(10)
    changed = {"description": "My aunt painted this.", "language": "en"}
    save(harvest, changed, HARVEST)
    script.gate.set()
    until(lambda: not state(harvest)[1])

    assert words(harvest)["description"] == "Mijn tante schilderde dit."
    assert [*told(again)] == ["work", "names", "description"]
    assert told(again)["description"] == {
        "text": "My aunt painted this.",
        "language": "English",
        "written_by": "the user",
    }
    now = stored_texts(harvest, "description", HARVEST)
    assert (now["en"].origin, now["nl"].origin) == (USER, CURATOR)


def test_it_translates_the_text_of_the_user_before_an_english_one(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    give_texts(
        harvest,
        "description",
        HARVEST,
        en=Text("A field.", CURATOR),
        de=Text("Mein Feld, und das ist die Scheune von Oma.", USER),
    )
    script = Script([saving(**{**ALL, "description": "Mijn akker, met oma’s schuur."})])
    scripts.append(script)

    translated(harvest)

    assert told(script)["description"]["language"] == "German"
    now = stored_texts(harvest, "description", HARVEST)["nl"]
    assert (now.made_from, now.origin) == ("de", CURATOR)


def test_an_outdated_text_is_no_original(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    old = Text("It is a mill.", CURATOR, outdated=True)
    give_texts(harvest, "notes", HARVEST, en=old, de=Text("Es ist ein Feld.", CURATOR))
    script = Script([saving(**{**ALL, "notes": "Het is een akker."})])
    scripts.append(script)

    translated(harvest)

    assert told(script)["notes"] == {"text": "Es ist ein Feld.", "language": "German"}
    assert words(harvest)["notes"] == "Het is een akker."


def test_an_outdated_translation_is_made_again(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    before = Text("Een molen.", CURATOR, made_from="en", outdated=True)
    english = stored_texts(harvest, "notes", HARVEST)["en"]
    give_texts(harvest, "notes", HARVEST, en=english, nl=before)
    scripts.append(Script([saving(**ALL)]))

    translated(harvest)

    assert stored_texts(harvest, "notes", HARVEST)["nl"].text == NOTITIES


def test_the_curator_tells_a_language_that_nobody_knows(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    """Artwall asks for it once when it is left out, and keeps it."""
    give_texts(harvest, "title", HARVEST, und=Text("Le blé", FILE))
    give_texts(harvest, "description", HARVEST, und=Text("Mon champ.", USER))
    given = {**ALL, "title": "Het koren", "description": "Mijn akker."}
    tells = {"title_language": "French", "description_language": "fr"}
    script = Script([saving(**given), saving(**given, **tells)])
    scripts.append(script)

    translated(harvest)

    assert told(script)["title"]["also_give"] == "title_language"
    assert [*script.answers[0]["refused"]] == ["title", "description"]
    assert words(harvest, "fr") == {
        "title": "Le blé",
        "description": "Mon champ.",
        "notes": None,
    }
    assert words(harvest) == {**given}


def test_a_translation_is_kept_when_nobody_tells_that_language(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    give_texts(harvest, "title", HARVEST, und=Text("Nana", FILE))
    scripts.append(Script([saving(**{**ALL, "title": "Oma"})]))
    # It is not asked for again, although the first try did not end well.
    scripts.append(Script([]))

    translated(harvest)

    assert words(harvest)["title"] == "Oma"
    assert words(harvest, "und")["title"] == "Nana"


def test_a_text_that_is_in_dutch_already_only_gets_its_language(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    """Artwall tells that of a longer text by itself, and the Curator of a title."""
    dutch = "Dit is de akker van mijn oma, en het is een warme dag in juni."
    give_texts(harvest, "title", HARVEST, und=Text("Akker", FILE))
    give_texts(harvest, "description", HARVEST, und=Text(dutch, USER))
    script = Script([saving(title="Akker", title_language="nl", notes=NOTITIES)])
    scripts.append(script)

    translated(harvest)

    assert "description" not in told(script)
    now = stored_texts(harvest, "description", HARVEST)
    assert now == {"nl": Text(dutch, USER)}
    assert stored_texts(harvest, "title", HARVEST) == {"nl": Text("Akker", FILE)}
    assert detail(harvest, HARVEST)["title"] == "Akker"


def test_it_works_the_other_way_around(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    give_texts(harvest, "title", HARVEST, nl=Text("Mijn oogst", USER))
    give_texts(harvest, "description", HARVEST, nl=Text("Van mijn oma.", USER))
    speak(harvest, "en")
    script = Script([saving(title="My harvest", description="My grandmother’s.")])
    scripts.append(script)

    ask(harvest, language="en")
    until(lambda: not state(harvest)[1])

    assert words(harvest, "en")["title"] == "My harvest"
    assert words(harvest, "en")["description"] == "My grandmother’s."
    assert stored_texts(harvest, "title", HARVEST)["en"].origin == CURATOR
