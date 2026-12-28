"""A match in whose picture Artwall did not recognize the work, while it did in another
one: the Curator is asked once whether it is sure."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.model.store import ModelStore
from support.curating import (
    LA_ROCHELLE,
    LA_ROCHELLE_PICTURE,
    curated,
    details,
    edit,
    found,
    saving,
    searching,
)
from support.fake_source import Answer, Museum
from support.giving_up import without_pictures
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script, Turn
from support.web_curating import lead, looking_at_lead, searching_web

SAME, OTHER = 7, 3
WAVES = {
    **LA_ROCHELLE,
    "title": "The Restless Sea",
    "artist_title": "Karl Hagemeister",
    "short_description": None,
}


@pytest.fixture(autouse=True)
def museum_has_the_title(client: TestClient, museum: Museum) -> None:
    """The museum has a work with the title that a website gives, but its picture shows
    something else."""
    museum.answers["/search"] = {"data": [WAVES]}
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(OTHER)))


def looking(work: str) -> Turn:
    def calls(script: Script) -> Calls:
        return [
            ("look_at_picture", {"of": work}),
            ("look_at_picture", {"of": found(script)}),
        ]

    return calls


def matching() -> Turn:
    return saving(verdict="the same work", result=0, notes="Found it.")


def run(client: TestClient, scripts: list[Script], work: str, *turns: Turn) -> Script:
    script = Script([searching("The Restless Sea"), *turns])
    scripts.append(script)
    curated(client, work)
    return script


def problem(answer: Any) -> str:
    return str(answer.get("problem", ""))


@pytest.mark.usefixtures("salon")
def test_it_is_asked_once_and_can_still_save_the_match(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    """The picture of a right match can be too soft, or only a part of it."""
    script = run(
        client,
        scripts,
        welle,
        searching_web(welle),
        looking(welle),
        matching(),
        matching(),
    )

    asked, kept = script.answers[-2:]
    assert lead(script, "art.salon") in problem(asked)
    assert found(script) in problem(asked)
    assert "Compare the pictures" in problem(asked)
    assert "saved" in kept
    work = details(client, welle)
    assert (work["title"], work["match_not_confirmed"]) == ("The Restless Sea", True)


@pytest.mark.usefixtures("salon")
def test_a_curator_that_is_not_sure_gives_the_work_up(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = run(
        client,
        scripts,
        welle,
        searching_web(welle),
        looking(welle),
        matching(),
        saving(),
    )
    assert "saved" in script.answers[-1]
    assert details(client, welle)["curation_status"] == "unable-to-match"


@pytest.mark.usefixtures("salon")
def test_a_model_without_pictures_is_not_told_to_look(
    client: TestClient, scripts: list[Script], welle: str, model: ModelStore
) -> None:
    without_pictures(model)
    # The title of the file, so that it can save without a look.
    edit(client, welle, {"title": "The Restless Sea"})
    script = run(client, scripts, welle, searching_web(welle), matching(), matching())
    asked, kept = script.answers[-2:]
    assert lead(script, "art.salon") in problem(asked)
    assert "Compare the pictures" not in problem(asked)
    assert "saved" in kept


def test_a_match_that_is_recognized_nowhere_is_not_asked_about(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = run(client, scripts, welle, looking(welle), matching())
    assert "saved" in script.answers[-1]


@pytest.mark.usefixtures("salon")
def test_a_picture_that_was_not_compared_says_nothing(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [{**WAVES, "image_id": None}]}
    edit(client, welle, {"title": "The Restless Sea"})
    script = run(client, scripts, welle, searching_web(welle), matching())
    assert "saved" in script.answers[-1]


@pytest.mark.usefixtures("salon")
def test_a_better_match_of_a_source_is_the_only_question(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    """A result by the same artist that shows the work, beside the one of the web."""
    edit(client, welle, {"artist": "Karl Hagemeister"})
    right = {**WAVES, "id": 5, "title": "Breakers", "image_id": "5/right"}
    museum.answers["/search"] = {"data": [WAVES, right]}
    museum.answers["/pictures/5/right.jpg"] = Answer(as_file(brushwork(SAME)))
    script = run(
        client,
        scripts,
        welle,
        searching_web(welle),
        looking(welle),
        matching(),
        matching(),
    )
    asked, kept = script.answers[-2:]
    assert "so there is a match" not in problem(asked)
    assert "by the same artist, while no picture confirms" in problem(asked)
    assert lead(script, "art.salon") not in problem(asked)
    assert "saved" in kept


@pytest.mark.usefixtures("another_picture")
def test_a_lead_that_does_not_show_the_work_is_no_reason_to_ask(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = run(
        client,
        scripts,
        welle,
        searching_web(welle),
        looking_at_lead(welle, "art.salon"),
        looking(welle),
        matching(),
    )
    assert "saved" in script.answers[-1]


def breakers(museum: Museum, **more: Any) -> None:
    """Give the museum another work, whose picture shows that of the user."""
    right = {**WAVES, "id": 5, "title": "Breakers", "image_id": "5/right", **more}
    museum.answers["/search"] = {"data": [WAVES, right]}
    museum.answers["/pictures/5/right.jpg"] = Answer(as_file(brushwork(SAME)))


def titled(script: Script, title: str) -> str:
    """Return the reference of the result with a title that the last search found."""
    [found_there] = script.answers[0]["sources"]
    [one] = [one for one in found_there["results"] if one["title"] == title]
    return str(one["reference"])


def saving_titled(title: str) -> Turn:
    def calls(script: Script) -> Calls:
        turn = saving(verdict="the same work", notes="Found it.")
        assert callable(turn)
        [(tool, given)] = turn(script)
        return [(tool, {**given, "result": titled(script, title)})]

    return calls


def looking_at_titled(work: str, title: str) -> Turn:
    def calls(script: Script) -> Calls:
        both = (work, titled(script, title))
        return [("look_at_picture", {"of": one}) for one in both]

    return calls


@pytest.mark.parametrize(
    ("artist", "named"),
    [
        (None, "Karl Hagemeister"),
        ("Living Room", "Karl Hagemeister"),
        ("Karl Hagemeister", "Emil Engraver"),
    ],
    ids=["no artist", "a wrong artist", "a result under another name"],
)
def test_a_result_that_shows_the_work_is_offered_as_the_match(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    museum: Museum,
    artist: str | None,
    named: str,
) -> None:
    if artist:
        edit(client, welle, {"artist": artist})
    breakers(museum, artist_title=named)
    script = run(
        client,
        scripts,
        welle,
        looking_at_titled(welle, "The Restless Sea"),
        saving_titled("The Restless Sea"),
        looking_at_titled(welle, "Breakers"),
        saving_titled("Breakers"),
    )

    asked, *_, kept = script.answers[3:]
    assert "may be the match" in problem(asked)
    assert "Save the details with" in problem(asked)
    assert "can be wrong" not in problem(asked)
    assert "saved" in kept
    work = details(client, welle)
    assert (work["title"], work["match_not_confirmed"]) == ("Breakers", False)


@pytest.mark.usefixtures("salon")
def test_a_result_of_a_source_comes_before_a_lead(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    """A lead cannot be saved."""
    breakers(museum)
    script = run(
        client,
        scripts,
        welle,
        searching_web(welle),
        looking_at_titled(welle, "The Restless Sea"),
        saving_titled("The Restless Sea"),
    )
    asked = script.answers[-1]
    assert "from Museum 1" in problem(asked)
    assert lead(script, "art.salon") not in problem(asked)


@pytest.mark.usefixtures("salon")
def test_a_lead_is_not_offered_as_the_match(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = run(
        client, scripts, welle, searching_web(welle), looking(welle), matching()
    )
    assert "can be wrong" in problem(script.answers[-1])
    assert "may be the match" not in problem(script.answers[-1])


@pytest.mark.usefixtures("salon")
def test_a_picture_that_there_was_no_time_to_compare_says_nothing(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only those of the sources are not compared, and the web shows the work."""
    monkeypatch.setattr("artwall.curator.tools.compared.SEARCH_SECONDS", 0.0)
    script = run(
        client, scripts, welle, searching_web(welle), looking(welle), matching()
    )
    assert script.answers[1]["leads"][0]["same_picture"] is True
    assert "saved" in script.answers[-1]
    below = [one["code"] for one in details(client, welle)["artwalls_notes"]]
    assert "match-not-compared" in below


@pytest.mark.parametrize("title", ["Restless Sea", "Breakers"])
def test_a_model_without_pictures_is_offered_only_what_it_can_save(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    museum: Museum,
    model: ModelStore,
    title: str,
) -> None:
    """Without a known artist it can save no result with another title."""
    without_pictures(model)
    edit(client, welle, {"title": "The Restless Sea"})
    breakers(museum, title=title)
    can_save = title != "Breakers"
    script = run(
        client,
        scripts,
        welle,
        saving_titled("The Restless Sea"),
        saving_titled(title if can_save else "The Restless Sea"),
    )
    asked, kept = script.answers[-2:]
    assert ("may be the match" in problem(asked)) is can_save
    assert "can be wrong" not in problem(asked)
    assert "Compare the pictures" not in problem(asked)
    assert "saved" in kept
