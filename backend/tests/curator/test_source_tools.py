"""Searching the user's metadata sources, and looking at the pictures of results."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.task import PLAIN, Task, Ways
from artwall.curator.workbench import Step
from support.curator_runs import only_sources
from support.fake_source import Museum
from support.lookup_requests import PICTURE_PATH, picture
from support.scripted_model import Script, Turn


def run(curator: Curator, *turns: Turn, ways: Ways = PLAIN) -> Script:
    script = Script(turns=list(turns))
    task = Task(
        name="Searching",
        goal="Search.",
        request="Go.",
        tools=("search_sources", "list_artist_works", "look_at_picture"),
    )
    asyncio.run(run_task(task, script.model(), ways, curator.library))
    return script


def titles(answer: dict[str, Any]) -> list[tuple[str, list[str]]]:
    return [
        (found["source"], [result["title"] for result in found.get("results", [])])
        for found in answer["sources"]
    ]


def test_the_switched_on_sources_are_searched_in_their_order(
    client: TestClient, curator: Curator, museum: Museum
) -> None:
    only_sources(client, museum, museum)
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})

    [answer] = run(curator, [("search_sources", {"words": "the bedroom"})]).answers

    assert titles(answer) == [
        ("Museum 1", ["The Bedroom"]),
        ("Museum 2", ["The Bedroom"]),
    ]
    result = answer["sources"][0]["results"][0]
    assert result["artist"] == "Vincent van Gogh"
    assert result["year"] == 1889
    assert "link" not in result
    assert result["has_picture"] is True
    assert len(result["reference"]) > 10


def test_a_source_that_fails_comes_back_as_a_problem_and_the_others_answer(
    client: TestClient, curator: Curator, museum: Museum
) -> None:
    only_sources(client, museum)
    client.put("/api/sources/wikidata/enabled", json={"enabled": True})

    [answer] = run(curator, [("search_sources", {"words": "the bedroom"})]).answers

    wikidata, found = answer["sources"]
    assert wikidata["source"] == "Wikidata"
    assert wikidata["problem"]
    assert titles({"sources": [found]}) == [("Museum 1", ["The Bedroom"])]


SEEING = Ways(code=False, pictures=True)


def test_looking_at_a_found_picture_by_its_reference(
    client: TestClient, curator: Curator, museum: Museum
) -> None:
    only_sources(client, museum)
    museum.answers[PICTURE_PATH] = picture()
    program = (
        "found = await search_sources(words='the bedroom')\n"
        "reference = found['sources'][0]['results'][0]['reference']\n"
        "await look_at_picture(of=reference)"
    )

    script = run(curator, program, ways=Ways(code=True, pictures=True))

    [found_picture] = script.pictures
    assert found_picture.media_type == "image/jpeg"
    assert "The Bedroom" in str(script.answers)


def test_a_reference_that_this_task_did_not_get_is_refused(
    client: TestClient, curator: Curator, museum: Museum
) -> None:
    only_sources(client, museum)
    museum.answers[PICTURE_PATH] = picture()
    first = run(curator, [("search_sources", {"words": "the bedroom"})])
    reference = first.answers[0]["sources"][0]["results"][0]["reference"]

    second = run(curator, [("look_at_picture", {"of": reference})], ways=SEEING)

    assert second.pictures == []
    assert second.answers == [
        {
            "problem": "There is no work of art with this ID, and no result with it"
            " either."
        }
    ]
    assert PICTURE_PATH not in museum.paths


def test_without_a_switched_on_source_the_model_is_told_so(
    client: TestClient, curator: Curator
) -> None:
    only_sources(client)
    reported: list[Step] = []
    script = Script(turns=[[("search_sources", {"words": "the bedroom"})]])
    task = Task(
        name="Searching", goal="Search.", request="Go.", tools=("search_sources",)
    )

    asyncio.run(
        run_task(task, script.model(), PLAIN, curator.library, on_step=reported.append)
    )

    assert script.answers == [{"problem": "No source is switched on."}]
    assert reported == [
        Step(
            told("sources-not-searched", why=told("no-source-on")),
            "Could not search the sources: No source is switched on.",
        )
    ]
    assert reported[0].failed


@pytest.mark.parametrize("tool", ["search_sources", "list_artist_works"])
@pytest.mark.parametrize(
    ("given", "used"),
    [("Winter " * 40, ("Winter " * 28).strip()), (" ", None)],
    ids=["too long", "empty"],
)
def test_the_limits_of_words_cost_the_model_no_try(
    client: TestClient,
    curator: Curator,
    museum: Museum,
    tool: str,
    given: str,
    used: str | None,
) -> None:
    only_sources(client, museum)
    name = "words" if tool == "search_sources" else "artist"

    script = run(curator, [(tool, {name: given})])

    assert script.retries == []
    [answer] = script.answers
    if used is None:
        assert answer == {"problem": "There are no words to look for."}
    else:
        assert "problem" not in answer
    if tool == "search_sources":
        asked = [one["query"]["q"] for one in museum.requests]
        assert asked == ([[used]] if used else [])
    limits = script.parameters[tool]["properties"][name]
    assert "At most 200 characters" in limits["description"]
    assert (limits["minLength"], limits["maxLength"]) == (1, 200)
