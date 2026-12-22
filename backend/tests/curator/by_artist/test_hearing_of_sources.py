"""What the Curator hears of the sources that Artwall asked again."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.asking_again import DOWN, STILL_SILENT, told_again
from support.by_artist import searching_like
from support.curating import curated, details, saving
from support.fake_source import NOTHING, Answer, InTurns, Museum
from support.scripted_model import Script


def test_it_hears_which_source_answered_without_anything_new(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([DOWN, Answer(NOTHING)])
    script = Script(
        [
            searching_like(winter),
            saving(winter, notes="Museum did not answer."),
            saving(winter, notes="Nothing clear."),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    first, second = script.answers[1:]
    assert "saved" in first
    assert first["nothing_new"]["sources"] == ["Museum"]
    assert "save the details again" in first["nothing_new"]["why"]
    assert not {"answered_since", "still_silent"} & first.keys()
    assert "nothing_new" not in second
    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_it_hears_which_source_stayed_silent_and_that_the_notes_tell_so(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = DOWN
    script = Script(
        [
            searching_like(winter),
            saving(winter, notes="Museum did not answer."),
            saving(winter, notes="Nothing clear."),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    first, second = script.answers[1:]
    assert first["still_silent"]["sources"] == ["Museum"]
    assert "Artwall adds" in first["still_silent"]["why"]
    assert not {"answered_since", "nothing_new"} & first.keys()
    assert "still_silent" not in second
    assert details(client, winter)["curators_notes"] == f"Nothing clear. {STILL_SILENT}"


def test_a_source_that_is_silent_for_one_search_counts_as_silent(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([DOWN, DOWN, Answer(NOTHING), DOWN])
    script = Script(
        [searching_like(winter), searching_like(winter, "Sisley cold"), saving(winter)]
    )
    scripts.append(script)

    curated(client, winter)

    assert script.answers[2]["still_silent"]["sources"] == ["Museum"]
    assert "nothing_new" not in script.answers[2]


def test_it_knows_beforehand_that_artwall_adds_who_did_not_answer(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script([saving(winter)])
    scripts.append(script)

    curated(client, winter)

    notes = script.parameters["save_details"]["properties"]["notes"]
    assert "which sources did not answer, because Artwall adds" in notes["description"]


def test_its_own_search_gives_all_that_it_does_not_have_yet(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    """Only a search that Artwall added itself is cut to the three closest."""
    works = [{"id": number, "title": f"Winter {number}"} for number in range(6)]
    museum_only.answers["/search"] = InTurns(
        [Answer({"data": works[:1]}), DOWN, Answer({"data": works})]
    )
    script = Script(
        [searching_like(winter), searching_like(winter, "Winter"), saving(winter)]
    )
    scripts.append(script)

    curated(client, winter)

    [found] = told_again(script)["found"]
    titles = [one["title"] for one in found["sources"][0]["results"]]
    assert titles == [f"Winter {number}" for number in range(1, 6)]


def test_the_search_for_the_title_still_gives_the_three_closest(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    works = [{"id": number, "title": f"Winter {number}"} for number in range(6)]
    museum_only.answers["/search"] = InTurns(
        [Answer(NOTHING), DOWN, Answer({"data": works})]
    )
    script = Script([searching_like(winter, "Sisley cold"), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    [found] = told_again(script)["found"]
    assert found["searched_for"] == "Winter Landscape"
    assert len(found["sources"][0]["results"]) == 3


def test_the_save_is_told_also_when_the_sources_have_very_much(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    """In JSON for the model, each of these letters takes six characters."""
    works = [
        {"id": number, "title": f"雪 {number}", "short_description": "雪 " * 750}
        for number in range(10)
    ]
    museum_only.answers["/search"] = InTurns([DOWN, Answer({"data": works})])
    script = Script([searching_like(winter), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    assert "saved" in script.answers[1]
    [found] = told_again(script)["found"]
    assert len(found["sources"][0]["results"]) == 3
