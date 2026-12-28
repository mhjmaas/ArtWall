"""The Curator's log: off by default, and when on, a full record of the 100 latest
tasks, in the data directory only."""

from __future__ import annotations

import asyncio
import base64
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.core.config import Settings
from artwall.curator.curator import Curator
from artwall.curator.model.connection import Limits
from artwall.curator.model.trial import Line, TrialResult
from artwall.curator.task import Task, TaskLimits
from support.curator_runs import artwork_id, connected_to, stored
from support.scripted_model import Script

SECRET = "sk-very-secret-key-1234"


def working(curator: Curator, tmp_path: Path, *scripts: Script) -> Curator:
    return Curator(
        curator.library,
        stored(tmp_path / "model", key=SECRET),
        Limits(answer_seconds=5),
        curator.log,
        connect=connected_to(*scripts),
    )


def reading(artwork: str) -> Task:
    return Task(
        name="Reading",
        goal="Read the artwork and describe it.",
        request=f"Read the artwork {artwork}.",
        tools=("read_artwork", "find_art"),
        artwork_id=artwork,
    )


def the_log(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/curator/log")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def switch(client: TestClient, on: bool) -> dict[str, Any]:
    response = client.put("/api/curator/log", json={"on": on})
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def test_the_log_is_off_and_keeps_nothing_by_default(
    client: TestClient, curator: Curator, tmp_path: Path, settings: Settings
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    script = Script(turns=[[("read_artwork", {"id": signac})]])

    asyncio.run(working(curator, tmp_path, script).run(reading(signac)))

    assert the_log(client) == {"on": False, "tasks": []}
    assert not (settings.data_dir / "curator_log").exists()


def test_switched_on_it_lists_each_task_with_its_time_artwork_and_result(
    client: TestClient, curator: Curator, tmp_path: Path
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    first = Script(turns=[[("read_artwork", {"id": signac})]])
    second = Script(turns=[[("find_art", {})]] * 5)
    assert switch(client, True) == {"on": True, "tasks": []}
    before = time.time()

    asyncio.run(working(curator, tmp_path, first).run(reading(signac)))
    task = Task(
        name="Looking around",
        goal="Look.",
        request="Go.",
        tools=("find_art",),
        limits=TaskLimits(requests=2),
    )
    asyncio.run(working(curator, tmp_path, second).run(task))

    latest, earlier = the_log(client)["tasks"]
    assert (latest["title"], latest["result"]) == (
        "Looking around",
        "Stopped after 2 requests to the model",
    )
    assert (earlier["title"], earlier["result"]) == ("Paul Signac La Rochelle", "Done")
    assert before <= earlier["started_at"] <= latest["started_at"] <= time.time()
    assert 0 <= earlier["seconds"] < 5
    assert latest["id"] != earlier["id"]


def test_only_the_100_latest_tasks_are_kept(
    client: TestClient, curator: Curator, tmp_path: Path
) -> None:
    switch(client, True)
    scripts = [Script(last_words=f"Task {number}") for number in range(103)]
    runner = working(curator, tmp_path, *scripts)

    for number in range(103):
        task = Task(name=f"Task {number}", goal="Wait.", request="Go.", tools=())
        asyncio.run(runner.run(task))

    titles = [task["title"] for task in the_log(client)["tasks"]]
    assert titles == [f"Task {number}" for number in range(102, 2, -1)]


def test_switching_it_off_removes_the_record(
    client: TestClient, curator: Curator, tmp_path: Path, settings: Settings
) -> None:
    switch(client, True)
    task = Task(name="Waiting", goal="Wait.", request="Go.", tools=())
    asyncio.run(working(curator, tmp_path, Script()).run(task))

    assert switch(client, False) == {"on": False, "tasks": []}
    asyncio.run(working(curator, tmp_path, Script()).run(task))

    assert switch(client, True) == {"on": True, "tasks": []}
    assert list((settings.data_dir / "curator_log").iterdir()) == []


def logged(client: TestClient) -> list[dict[str, Any]]:
    """Return the entries of the latest task."""
    latest = the_log(client)["tasks"][0]
    response = client.get(f"/api/curator/log/{latest['id']}")
    assert response.status_code == 200, response.text
    assert response.json()["title"] == latest["title"]
    entries: list[dict[str, Any]] = response.json()["entries"]
    return entries


def test_a_task_in_full_tells_what_was_sent_called_answered_and_written(
    client: TestClient, curator: Curator, tmp_path: Path
) -> None:
    switch(client, True)
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    script = Script(
        turns=[[("read_artwork", {"id": signac})]],
        last_words="It is a harbour by Signac.",
    )

    asyncio.run(working(curator, tmp_path, script).run(reading(signac)))

    given, asked, read, answered = logged(client)
    assert given["who"] == "Artwall gave the task"
    assert "Read the artwork and describe it." in given["text"]
    assert f"Read the artwork {signac}." in given["text"]
    assert "Tools: read an artwork, find art" in given["text"]
    assert asked["who"] == "The model used a tool: read an artwork"
    assert signac in asked["text"]
    assert read["who"] == "Read the details of “Paul Signac La Rochelle”"
    assert '"file": "Paul Signac - La Rochelle.jpg"' in read["text"]
    assert answered == {
        "who": "The model answered",
        "seconds": answered["seconds"],
        "text": "It is a harbour by Signac.",
    }
    assert all(
        entry["seconds"] is None or entry["seconds"] >= 0 for entry in logged(client)
    )


def test_a_program_and_its_pictures_are_logged_but_never_pictures_or_the_key(
    client: TestClient, curator: Curator, tmp_path: Path, settings: Settings
) -> None:
    switch(client, True)
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    program = f"await look_at_picture(of={signac!r})"
    script = Script(turns=[program])
    store = stored(tmp_path / "model", key=SECRET)
    lines = tuple(
        Line(line_id, True) for line_id in ("answers", "tools", "pictures", "steps")
    )
    store.change(lambda now: now.with_test(now.connection, TrialResult(lines)))
    runner = Curator(
        curator.library,
        store,
        Limits(answer_seconds=5),
        curator.log,
        connect=connected_to(script),
    )
    task = Task(name="Seeing", goal="Look.", request="Go.", tools=("look_at_picture",))

    asyncio.run(runner.run(task))

    [picture] = script.pictures
    _, wrote, looked, _ = logged(client)
    assert wrote["who"] == "The model wrote a program"
    assert wrote["text"] == program
    assert looked["who"] == "Looked at the picture of “Paul Signac La Rochelle”"
    assert looked["text"].endswith(
        "A small copy of the picture was sent. Pictures are not kept in this log."
    )
    kept = b"".join(
        path.read_bytes() for path in (settings.data_dir / "curator_log").iterdir()
    )
    assert SECRET.encode() not in kept
    assert picture.data[:200] not in kept
    assert base64.b64encode(picture.data)[:100] not in kept
    assert len(kept) < 20_000


def test_a_task_that_stops_says_why_at_the_end(
    client: TestClient, curator: Curator, tmp_path: Path
) -> None:
    switch(client, True)
    script = Script(turns=[[("find_art", {})]] * 5)
    task = Task(
        name="Looking around",
        goal="Look.",
        request="Go.",
        tools=("find_art",),
        limits=TaskLimits(requests=2),
    )

    asyncio.run(working(curator, tmp_path, script).run(task))

    assert logged(client)[-1] == {
        "who": "Artwall stopped the task",
        "seconds": None,
        "text": "Stopped after 2 requests to the model",
    }


def test_what_the_model_was_told_to_try_again_is_logged(
    client: TestClient, curator: Curator, tmp_path: Path
) -> None:
    switch(client, True)
    script = Script(turns=[[("find_art", {"page": 0})]])
    task = Task(name="Finding", goal="Find.", request="Go.", tools=("find_art",))

    asyncio.run(working(curator, tmp_path, script).run(task))

    again = [
        entry for entry in logged(client) if entry["who"].startswith("Artwall asked")
    ]
    assert [entry["who"] for entry in again] == ["Artwall asked the model to try again"]
    assert "greater than or equal to 1" in again[0]["text"]


def test_a_task_that_is_not_kept_is_not_found(client: TestClient) -> None:
    switch(client, True)

    for task_id in ("0" * 32, "..", "%2E%2E%2Fcurator_model"):
        assert client.get(f"/api/curator/log/{task_id}").status_code == 404
    refused = client.get(f"/api/curator/log/{'0' * 32}")
    assert refused.json()["detail"] == told("logged-task-gone")
