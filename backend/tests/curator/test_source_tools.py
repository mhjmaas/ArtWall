"""Searching the user's metadata sources, and looking at the pictures of results."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi.testclient import TestClient

from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.task import PLAIN, Task, Ways
from support.fake_source import Museum
from support.lookup_requests import PICTURE_PATH, add_museum, picture
from support.scripted_model import Script, Turn


def only_sources(client: TestClient, *museums: Museum) -> list[str]:
    """Switch the starting sources off, and add the museums."""
    for source in client.get("/api/sources").json()["sources"]:
        switched = client.put(
            f"/api/sources/{source['id']}/enabled", json={"enabled": False}
        )
        assert switched.status_code == 200, switched.text
    return [
        add_museum(client, museum, name=f"Museum {number}")
        for number, museum in enumerate(museums, start=1)
    ]


def run(curator: Curator, *turns: Turn, ways: Ways = PLAIN) -> Script:
    script = Script(turns=list(turns))
    task = Task(
        name="Searching",
        goal="Search.",
        request="Go.",
        tools=("search_sources", "look_at_found_picture"),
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
    assert result["link"] == "https://museum.example/works/28560"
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
        "await look_at_found_picture(reference=reference)"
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

    second = run(
        curator, [("look_at_found_picture", {"reference": reference})], ways=SEEING
    )

    assert second.pictures == []
    assert second.answers == [
        {"problem": "There is no found result with this reference."}
    ]
    assert PICTURE_PATH not in museum.paths


def test_without_a_switched_on_source_the_model_is_told_so(
    client: TestClient, curator: Curator
) -> None:
    only_sources(client)
    reported: list[str] = []
    script = Script(turns=[[("search_sources", {"words": "the bedroom"})]])
    task = Task(
        name="Searching", goal="Search.", request="Go.", tools=("search_sources",)
    )

    asyncio.run(
        run_task(task, script.model(), PLAIN, curator.library, on_step=reported.append)
    )

    assert script.answers == [{"problem": "No source is switched on."}]
    assert reported == ["Could not search the sources: No source is switched on."]
