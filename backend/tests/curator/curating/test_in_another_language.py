"""Curating while Artwall is in another language than English: what the Curator is told,
and what becomes of a text that comes in the wrong one."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.curating import curated, details, edit, ended, saving, searching, start
from support.curating_in_dutch import (
    DUTCH,
    DUTCH_NOTES,
    ENGLISH,
    ENGLISH_NOTES,
    SIGNAC,
    matching,
    notes,
    run,
)
from support.evidence import request_of
from support.frame_requests import wait_until
from support.language_requests import speak
from support.scripted_model import Script
from support.work_texts import described, stored_texts


def test_the_curator_is_told_to_write_in_the_chosen_language(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")
    script = Script([searching("Signac La Rochelle"), matching()])
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    goal = script.instructions[0] or ""
    assert "write it in Dutch from a text" in goal
    assert "in Dutch, also when what you read is in another language" in goal
    assert "“ik” and “je”, never “u”" in goal
    assert "between “ and ”" in goal
    assert "English" not in goal
    assert "“haven”" not in goal
    assert '"name": "haven"' in request_of(script)
    assert "in_another_language" not in script.answers[1]
    work = details(client, signac)
    assert (work["description"], work["curators_notes"]) == (DUTCH, DUTCH_NOTES)
    assert work["texts"]["description"]["language"] == "nl"
    assert work["texts"]["notes"]["language"] == "nl"
    assert described(client, SIGNAC) == {"nl": DUTCH}


def test_a_text_in_another_language_is_asked_for_once_more_and_then_kept(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")

    first, second = run(client, scripts, signac, matching(ENGLISH), matching(ENGLISH))

    assert first["saved"]
    assert first["in_another_language"] == (
        "Write these in Dutch: description (English). Save the details again with"
        " everything else the same, and with these in Dutch. Artwall only takes over"
        " those texts."
    )
    assert "in_another_language" not in second
    work = details(client, signac)
    assert (work["title"], work["description"]) == ("La Rochelle", ENGLISH)
    assert described(client, SIGNAC) == {"en": ENGLISH}
    assert work["texts"]["description"]["missing"] is True
    assert work["texts"]["notes"]["language"] == "nl"


def test_notes_in_another_language_are_not_hidden_by_those_of_an_earlier_run(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")
    run(client, scripts, signac, matching())

    run(client, scripts, signac, matching(notes=ENGLISH_NOTES))

    assert details(client, signac)["curators_notes"] == ENGLISH_NOTES
    assert notes(client) == {"en": (ENGLISH_NOTES, False)}


def test_one_sentence_in_another_language_is_noticed_but_no_title(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")
    stray = "The boats lie on the beach, and the sea is calm."
    title = "“The Boats on the Beach at the Edge of the Sea”"

    first, second = run(
        client,
        scripts,
        signac,
        matching(f"{DUTCH} {stray}"),
        matching(f"{DUTCH} In het museum heet het {title}."),
    )

    assert f"description (English in “{stray}”)" in first["in_another_language"]
    assert "in_another_language" not in second
    assert list(described(client, SIGNAC)) == ["nl"]


def test_what_is_asked_first_asks_for_the_language_too(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """Both in one answer, and each only once."""
    speak(client, "nl")

    first, second = run(
        client,
        scripts,
        signac,
        matching(ENGLISH, style=None),
        matching(ENGLISH),
    )

    assert "saved" not in first
    assert "would have no style" in first["problem"]
    assert first["problem"].endswith("Write these in Dutch: description (English).")
    assert "in_another_language" not in second


def test_reasons_and_new_entries_are_looked_at_too(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")
    english = "None of the styles is for the small dots of this painter."
    entry = "It is for the works that were made in the open air."
    scripts.append(
        Script(
            [
                searching("Signac La Rochelle"),
                saving(
                    notes="Ik vond het niet.",
                    considered=[(0, "The boats are on the other side of the quay")],
                    style=None,
                    why_no_style=english,
                    new_tags=[f"Openlucht: {entry}"],
                ),
            ]
        )
    )
    script = scripts[0]

    curated(client, signac)

    assert (
        "Write these in Dutch: why_no_style (English), considered (English),"
        " new_tags (English)."
    ) in script.answers[1]["in_another_language"]
    work = details(client, signac)
    assert work["artwalls_notes"][-1]["values"]["why"] == english
    [suggested] = client.get("/api/lists/proposal").json()["suggestions"]["tags"]
    assert (suggested["name"], suggested["language"]) == ("Openlucht", "en")


def test_english_is_asked_for_in_the_same_way(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    [asked] = run(client, scripts, signac, matching(DUTCH, ENGLISH_NOTES))

    assert (
        "Write these in English: description (Dutch)." in asked["in_another_language"]
    )
    assert described(client, SIGNAC) == {"nl": DUTCH}


@pytest.mark.parametrize("language", ["en", "nl"])
def test_artwall_puts_quotation_marks_right_without_asking(
    client: TestClient, scripts: list[Script], signac: str, language: str
) -> None:
    speak(client, language)
    text = {
        "en": 'This is "La Rochelle" by the sea. It is one of the painter\'s boats.',
        "nl": "Dit is ‘La Rochelle’ aan de zee. Het is een van de „boten” van ’s avonds.",
    }[language]

    [answer] = run(client, scripts, signac, matching(text, 'Het is "La Rochelle".'))

    assert list(answer) == ["saved"]
    work = details(client, signac)
    assert "“La Rochelle”" in work["description"]
    assert (
        "painter's boats" in work["description"]
        or "“boten” van ’s avonds" in (work["description"])
    )
    assert work["curators_notes"] == "Het is “La Rochelle”."


def test_curating_again_makes_only_the_chosen_language_again(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """With the same match, a description is still about the same work. The notes tell of
    a run, and of an earlier one by now."""
    run(client, scripts, signac, matching(ENGLISH, ENGLISH_NOTES))
    speak(client, "nl")

    run(client, scripts, signac, matching())

    descriptions = stored_texts(client, "description", SIGNAC)
    assert {one: text.text for one, text in descriptions.items()} == {
        "en": ENGLISH,
        "nl": DUTCH,
    }
    assert not any(text.outdated for text in descriptions.values())
    assert notes(client) == {"en": (ENGLISH_NOTES, True), "nl": (DUTCH_NOTES, False)}


@pytest.mark.parametrize("typed", ["Mine.", None])
def test_what_a_user_typed_or_cleared_in_another_language_stays(
    client: TestClient, scripts: list[Script], signac: str, typed: str | None
) -> None:
    run(client, scripts, signac, matching(ENGLISH, ENGLISH_NOTES))
    edit(client, signac, {"description": typed})
    speak(client, "nl")

    [answer] = run(client, scripts, signac, matching())

    assert "description" in answer["changed"][0]
    assert described(client, SIGNAC) == {"en": typed or ""}


def test_a_work_is_finished_in_the_language_in_which_it_began(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")
    script = Script([searching("Signac La Rochelle"), matching(ENGLISH), matching()])
    script.hold_before = 1
    scripts.append(script)
    start(client, signac)
    wait_until(script.held.is_set, "the Curator has the work")

    speak(client, "en")
    script.gate.set()
    ended(client, signac)

    assert "Write these in Dutch" in script.answers[1]["in_another_language"]
    assert described(client, SIGNAC) == {"nl": DUTCH}
    assert details(client, signac)["texts"]["notes"]["language"] == "nl"
