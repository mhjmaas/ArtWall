"""Every tool call reports a step: a code for users, and the words for the model and the
log."""

from __future__ import annotations

import asyncio
from itertools import islice

from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.steps import Step
from artwall.curator.task import Task, ToolName, Ways
from artwall.curator.workbench import Doing
from support.fake_source import Museum
from support.lookup_requests import PICTURE_PATH, add_museum, picture
from support.scripted_model import Script, Turn

FAILED = ("Could not ", "Asked for something", "Wanted to")
SEEING = Ways(code=False, pictures=True)


def steps_of(
    curator: Curator,
    *turns: Turn,
    tools: tuple[ToolName, ...],
    ways: Ways = SEEING,
    doing: list[Doing | None] | None = None,
) -> list[str]:
    reported: list[Step] = []
    task = Task(name="Steps", goal="Work.", request="Go.", tools=tools)
    outcome = asyncio.run(
        run_task(
            task,
            Script(turns=list(turns)).model(),
            ways,
            curator.library,
            on_step=reported.append,
            on_doing=None if doing is None else doing.append,
        )
    )
    texts = [step.text for step in reported]
    assert list(outcome.steps) == reported
    # Only what did not work is told as such.
    failed = [step.text for step in reported if step.failed]
    assert failed == [text for text in texts if text.startswith(FAILED)]
    return texts


def assert_told(steps: list[str], *turns: set[str]) -> None:
    """Check the steps, turn by turn.

    The tools of one turn run at the same time, and each tells its step as soon as it
    is done, so the steps of one turn can come in any order.
    """
    told = iter(steps)
    assert [set(islice(told, len(turn))) for turn in turns] == list(turns)
    assert list(told) == []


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
        [("read_artwork", {"id": signac}), ("look_at_picture", {"of": signac})],
        [("read_artwork", {"id": "sha256:none"})],
        tools=(
            "look_through_art_folders",
            "read_lists",
            "find_art",
            "read_artwork",
            "look_at_picture",
        ),
    )

    assert_told(
        steps,
        {"Looked through the art folders", "Read the lists"},
        {"Found 1 work for “rochelle”"},
        {"Found no work for “nothing”"},
        {"Found 2 works"},
        {
            "Read the details of “Paul Signac La Rochelle”",
            "Looked at the picture of “Paul Signac La Rochelle”",
        },
        {"Asked for something that is not there, and tries another way"},
    )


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
        "await look_at_picture(of=results[0]['reference'])"
    )

    steps = steps_of(
        curator,
        program,
        tools=("search_sources", "look_at_picture"),
        ways=Ways(code=True, pictures=True),
    )

    assert steps[0].startswith("Could not search Wikidata: ")
    assert steps[1:] == [
        "Searched The Museum for “Die Welle”",
        "Looked at the picture of “The Bedroom” from The Museum",
    ]


def test_what_it_does_now_is_told_before_the_step_and_ends_with_the_tool(
    client: TestClient, curator: Curator
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    doing: list[Doing | None] = []

    steps_of(
        curator,
        [("read_artwork", {"id": signac})],
        [("look_at_picture", {"of": signac})],
        [("read_artwork", {"id": "sha256:none"})],
        [("find_art", {"words": "rochelle"})],
        tools=("read_artwork", "look_at_picture", "find_art"),
        doing=doing,
    )

    assert doing == [
        Doing(told("reading-details")),
        None,
        Doing(told("looking-at-picture")),
        None,
        Doing(told("reading-details")),
        None,
        Doing(told("looking-for-art", words="rochelle")),
        None,
    ]


def test_users_do_not_get_the_reason_that_is_for_the_model_but_the_log_does(
    client: TestClient, curator: Curator
) -> None:
    task = Task(name="Steps", goal="Work.", request="Go.", tools=("read_artwork",))
    script = Script(turns=[[("read_artwork", {"id": "sha256:none"})]])

    outcome = asyncio.run(run_task(task, script.model(), SEEING, curator.library))

    reason = "There is no work of art with this ID."
    assert script.answers[0] == {"problem": reason}
    [step] = outcome.steps
    assert step.told == told("asked-for-nothing-there")
    assert "ID" not in step.text
    [entry] = [one for one in outcome.entries if one.who == step.text]
    assert reason in entry.text
