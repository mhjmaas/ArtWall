"""What becomes of a save after the Curator was asked for a text in the right language."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.curating import details, saving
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
from support.language_requests import speak
from support.list_requests import suggested_tags
from support.scripted_model import Script
from support.work_texts import described


def test_the_second_one_replaces_the_first(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")

    run(client, scripts, signac, matching(ENGLISH, ENGLISH_NOTES), matching())

    assert described(client, SIGNAC) == {"nl": DUTCH}
    assert notes(client) == {"nl": (DUTCH_NOTES, False)}


def test_a_later_save_that_finds_no_match_only_brings_its_notes(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")

    _, second = run(
        client,
        scripts,
        signac,
        matching(ENGLISH, ENGLISH_NOTES),
        saving(notes=DUTCH_NOTES, considered=[(0, "Andere boten")]),
    )

    assert second["saved"]
    work = details(client, signac)
    assert (work["title"], work["curation_status"]) == ("La Rochelle", "curated")
    assert described(client, SIGNAC) == {"en": ENGLISH}
    assert notes(client) == {"nl": (DUTCH_NOTES, False)}


@pytest.mark.parametrize("description", [None, "", ENGLISH.replace("small", "tiny")])
def test_a_later_save_without_a_better_text_leaves_the_one_from_before(
    client: TestClient, scripts: list[Script], signac: str, description: str | None
) -> None:
    speak(client, "nl")
    other = {"style": "Cubism", "tags": ["winter"], "result": 1}

    run(
        client,
        scripts,
        signac,
        matching(ENGLISH, DUTCH_NOTES),
        saving(
            verdict="the same work",
            notes=ENGLISH_NOTES,
            description=description,
            **other,
        ),
    )

    work = details(client, signac)
    assert described(client, SIGNAC) == {"en": ENGLISH}
    assert notes(client) == {"nl": (DUTCH_NOTES, False)}
    assert (work["title"], work["style"]) == ("La Rochelle", "Impressionisme")
    assert work["tags"] == ["haven"]


def test_tags_that_were_asked_for_together_with_the_language_are_taken_over(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")

    first, _ = run(
        client,
        scripts,
        signac,
        matching(ENGLISH, tags=None),
        matching(tags=["winter"]),
    )

    assert {"tags_missing", "in_another_language"} <= set(first)
    assert details(client, signac)["tags"] == ["winter"]


def test_a_new_entry_that_comes_again_takes_the_place_of_the_first(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")
    english = "It is for the works that were made in the open air."
    entries = [f"Open air: {english}", "Wolken: Een lucht vol wolken."]

    run(
        client,
        scripts,
        signac,
        matching(new_tags=entries),
        matching(new_tags=["Openlucht: Buiten gemaakt.", entries[1]]),
    )

    assert suggested_tags(client) == {"Openlucht": "nl", "Wolken": "nl"}


def test_a_work_keeps_its_match_when_the_curator_does_not_answer_that(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    speak(client, "nl")

    [asked] = run(client, scripts, signac, matching(ENGLISH, ENGLISH_NOTES))

    assert "description (English), notes (English)" in asked["in_another_language"]
    assert details(client, signac)["title"] == "La Rochelle"
    assert notes(client) == {"en": (ENGLISH_NOTES, False)}
