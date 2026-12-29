"""What becomes of a text that Artwall refuses."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.artworks.origins import CURATOR
from artwall.artworks.texts import Text
from artwall.curator.texts import MAX_ACCEPTED
from support.scripted_model import Script
from support.translating import HARVEST
from support.translating_works import ALL, BESCHRIJVING, saving, translated, words
from support.work_texts import give_texts

TEXTS = json.loads(
    (Path(__file__).parents[1] / "texts" / "refused.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize(
    "one",
    [
        one
        for one in TEXTS
        # An empty one is only still to be saved.
        if (one["from"], one["to"]) == ("en", "nl") and one["check"] != "empty"
    ],
)
def test_the_curator_can_correct_it_in_the_same_task(
    harvest: TestClient, scripts: list[Script | Model], one: dict[str, str]
) -> None:
    give_texts(harvest, "description", HARVEST, en=Text(one["original"], CURATOR))
    right = "Een haven in de ochtend."
    script = Script(
        [
            saving(**{**ALL, "description": one["translation"]}),
            # Nothing else is asked for again, and what else it gives is left out.
            saving(description=right, notes="Iets anders."),
        ]
    )
    scripts.append(script)

    translated(harvest)

    first = script.answers[0]
    assert first["saved"] == ["title", "notes"]
    assert [*first["refused"]] == first["still_to_save"] == ["description"]
    [offered] = script.parameters.values()
    if words(harvest)["description"] == right:
        assert [*offered["properties"]] == ["description"]
    assert words(harvest)["notes"] == ALL["notes"]


def test_a_good_title_is_kept_when_the_description_fails_three_times(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    """Then the work leaves the queue, and the description shows in English."""
    english = words(harvest, "en")
    wrong = BESCHRIJVING.replace("1888", "1889")
    first = Script([saving(**{**ALL, "description": wrong})])
    others = [Script([saving(description=wrong)]) for _ in range(2)]
    scripts += [first, *others]

    translated(harvest)

    assert words(harvest) == {**ALL, "description": None}
    assert words(harvest, "en") == english
    assert scripts == []
    assert "1888" in first.answers[0]["refused"]["description"]


def test_a_text_without_end_is_refused(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    endless = "Het is een akker. " * MAX_ACCEPTED
    script = Script([saving(description=endless), saving(**ALL)])
    scripts.append(script)

    translated(harvest)

    assert words(harvest) == ALL
    assert "much longer" in script.answers[0]["refused"]["description"]


def test_it_puts_the_quotation_marks_right(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    give_texts(harvest, "notes", HARVEST, en=Text("Your file says “Corn”.", CURATOR))
    scripts.append(Script([saving(**{**ALL, "notes": 'Je bestand zegt "Koren".'})]))

    translated(harvest)

    assert words(harvest)["notes"] == "Je bestand zegt “Koren”."
