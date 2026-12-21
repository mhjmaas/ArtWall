"""The Curator runs its tasks on the stored model: in the way its test found, as
many at the same time as the user chose, and it keeps what they did."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from artwall.curator.connection import Connection, Limits
from artwall.curator.curator import Curator
from artwall.curator.store import ModelStore
from artwall.curator.task import Task
from artwall.curator.trial import Line, TrialResult
from support.client import rescan
from support.curator_runs import artwork_id, connected_to, stored
from support.scripted_model import Script


def curator_with(
    curator: Curator, data_dir: Path, *scripts: Script, **connection: Any
) -> Curator:
    return Curator(
        curator.library,
        stored(data_dir, **connection),
        Limits(answer_seconds=5),
        curator.log,
        connect=connected_to(*scripts),
    )


def curating(artwork: str) -> Task:
    return Task(
        name="Curating",
        goal="Read the artwork.",
        request=f"Read the artwork {artwork}.",
        tools=("read_artwork", "find_art"),
        artwork_ids=(artwork,),
    )


def test_the_steps_of_the_latest_task_are_kept_with_its_artwork(
    client: TestClient, curator: Curator, tmp_path: Path
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    first = Script(turns=[[("read_artwork", {"id": signac})]])
    second = Script(turns=[[("find_art", {"words": "rochelle"})]])
    working = curator_with(curator, tmp_path / "model", first, second)

    asyncio.run(working.run(curating(signac)))
    kept = client.get(f"/api/art/{signac}").json()["curator_steps"]
    asyncio.run(working.run(curating(signac)))
    replaced = client.get(f"/api/art/{signac}").json()["curator_steps"]

    assert kept == ["Read the details of “Paul Signac La Rochelle”"]
    assert replaced == ["Found 1 work for “rochelle”"]


def test_the_kept_steps_survive_a_scan_of_a_renamed_file(
    client: TestClient, curator: Curator, tmp_path: Path, art_root: Path
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    script = Script(turns=[[("read_artwork", {"id": signac})]])
    asyncio.run(curator_with(curator, tmp_path / "model", script).run(curating(signac)))
    folder = art_root / "By Artist" / "Signac"
    (folder / "Paul Signac - La Rochelle.jpg").rename(folder / "La Rochelle.jpg")

    rescan(client)

    renamed = artwork_id(client, "La Rochelle.jpg")
    assert client.get(f"/api/art/{renamed}").json()["curator_steps"] == [
        "Read the details of “Paul Signac La Rochelle”"
    ]


def record_test(store: ModelStore, *passed: str) -> None:
    lines = tuple(
        Line(line_id, line_id in passed)
        for line_id in ("answers", "tools", "long", "pictures", "steps")
    )
    store.change(lambda now: now.with_test(now.connection, TrialResult(lines)))


def offered(
    curator: Curator, data_dir: Path, *passed: str, **connection: Any
) -> list[str]:
    script = Script()
    store = stored(data_dir, **connection)
    record_test(store, *passed)
    working = Curator(
        curator.library,
        store,
        Limits(answer_seconds=5),
        curator.log,
        connect=connected_to(script),
    )
    task = Task(
        name="Looking",
        goal="Look.",
        request="Go.",
        tools=("find_art", "look_at_picture"),
    )
    asyncio.run(working.run(task))
    return script.offered[0]


def test_the_curator_works_in_the_way_that_its_model_passed_the_test(
    curator: Curator, tmp_path: Path
) -> None:
    every = ("answers", "tools", "long", "pictures", "steps")

    assert offered(curator, tmp_path / "a", *every) == ["run_code"]
    assert offered(curator, tmp_path / "b", "answers", "tools", "pictures") == [
        "find_art",
        "look_at_picture",
    ]
    assert offered(curator, tmp_path / "c", "answers", "tools", "steps") == ["run_code"]
    assert offered(curator, tmp_path / "d", "answers", "tools") == ["find_art"]
    assert offered(
        curator, tmp_path / "e", "answers", "tools", "pictures", show_pictures=False
    ) == ["find_art"]


def test_as_many_tasks_run_at_the_same_time_as_the_user_chose(
    curator: Curator, tmp_path: Path
) -> None:
    running: list[int] = [0]
    most: list[int] = [0]

    async def busy(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        running[0] += 1
        most[0] = max(most[0], running[0])
        await asyncio.sleep(0.05)
        running[0] -= 1
        return ModelResponse(parts=[TextPart("Done.")])

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield FunctionModel(busy)

    working = Curator(
        curator.library,
        stored(tmp_path / "model", at_once=2),
        Limits(answer_seconds=5),
        curator.log,
        connect=connect,
    )
    task = Task(name="Waiting", goal="Wait.", request="Go.", tools=())

    async def run_six() -> None:
        await asyncio.gather(*(working.run(task) for _ in range(6)))

    asyncio.run(run_six())

    assert most[0] == 2
