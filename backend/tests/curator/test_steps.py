"""Every tool call reports a step in plain words, which is what users see."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.task import Task, ToolName, Ways
from support.fake_source import Museum
from support.lookup_requests import PICTURE_PATH, add_museum, picture
from support.scripted_model import Script, Turn

SEEING = Ways(code=False, pictures=True)


def steps_of(
    curator: Curator,
    *turns: Turn,
    tools: tuple[ToolName, ...],
    ways: Ways = SEEING,
) -> list[str]:
    reported: list[str] = []
    task = Task(name="Steps", goal="Work.", request="Go.", tools=tools)
    outcome = asyncio.run(
        run_task(
            task,
            Script(turns=list(turns)).model(),
            ways,
            curator.library,
            on_step=reported.append,
        )
    )
    assert list(outcome.steps) == reported
    return reported


def artwork_id(client: TestClient, filename: str) -> str:
    items = client.get("/api/art", params={"limit": 100}).json()["items"]
    [found] = [item["id"] for item in items if item["filename"] == filename]
    return str(found)


def test_reading_the_art_is_told_in_plain_words(
    client: TestClient, curator: Curator
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    steps = steps_of(
        curator,
        [("look_through_art_folders", {}), ("read_lists", {})],
        [("find_art", {"words": "rochelle"})],
        [("find_art", {"words": "nothing"})],
        [("find_art", {"folders": ["By Artist/Signac"]})],
        [("read_artwork", {"id": signac}), ("look_at_picture", {"id": signac})],
        [("read_artwork", {"id": "sha256:none"})],
        tools=(
            "look_through_art_folders",
            "read_lists",
            "find_art",
            "read_artwork",
            "look_at_picture",
        ),
    )

    assert steps == [
        "Looked through the art folders",
        "Read the lists",
        "Found 1 work for “rochelle”",
        "Found no work for “nothing”",
        "Found 2 works",
        "Read the details of “Paul Signac La Rochelle”",
        "Looked at the picture of “Paul Signac La Rochelle”",
        "Could not read an artwork: There is no work of art with this ID.",
    ]


def test_searching_and_comparing_is_told_in_plain_words(
    client: TestClient, curator: Curator, museum: Museum
) -> None:
    for source in client.get("/api/sources").json()["sources"]:
        client.put(f"/api/sources/{source['id']}/enabled", json={"enabled": False})
    add_museum(client, museum, name="The Museum")
    client.put("/api/sources/wikidata/enabled", json={"enabled": True})
    museum.answers[PICTURE_PATH] = picture()
    program = (
        "found = await search_sources(words='Die Welle')\n"
        "results = found['sources'][1]['results']\n"
        "await look_at_found_picture(reference=results[0]['reference'])"
    )

    steps = steps_of(
        curator,
        program,
        tools=("search_sources", "look_at_found_picture"),
        ways=Ways(code=True, pictures=True),
    )

    assert steps[0].startswith("Could not search Wikidata: ")
    assert steps[1:] == [
        "Searched The Museum for “Die Welle”",
        "Looked at the picture of “The Bedroom” from The Museum",
    ]
