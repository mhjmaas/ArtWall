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

from artwall.core.codes import ToldCode, told
from artwall.curator.curator import (
    NOT_TESTED,
    PICTURES_MISSED,
    Curator,
    TryOut,
)
from artwall.curator.model.connection import Connection, Limits
from artwall.curator.model.store import ModelStore
from artwall.curator.model.trial import Line, TrialResult
from artwall.curator.task import Task, TaskOutcome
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
        artwork_id=artwork,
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

    assert kept == [told("details-read", title="Paul Signac La Rochelle")]
    assert replaced == [told("works-found-for", works=1, words="rochelle")]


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
        told("details-read", title="Paul Signac La Rochelle")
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


def trying(*passed: str, tried: list[str]) -> TryOut:
    """A test of the model that finds that it can do these things."""

    async def try_out(connection: Connection) -> TrialResult:
        tried.append(connection.model)
        await asyncio.sleep(0.01)
        return TrialResult(tuple(Line(one, passed=True) for one in passed))

    return try_out


def test_a_model_that_was_never_tested_is_tested_once_before_it_works(
    curator: Curator, tmp_path: Path
) -> None:
    tried: list[str] = []
    store = stored(tmp_path / "model", at_once=2)
    scripts = [Script(), Script()]
    working = Curator(
        curator.library,
        store,
        Limits(answer_seconds=5),
        curator.log,
        connect=connected_to(*scripts),
        try_out=trying("answers", "tools", "pictures", tried=tried),
    )
    task = Task(name="Looking", goal="Look.", request="Go.", tools=("look_at_picture",))
    now: list[ToldCode | None] = []

    async def run_two() -> list[TaskOutcome]:
        return await asyncio.gather(
            *(
                working.run(
                    task, on_doing=lambda doing: now.append(doing and doing.told)
                )
                for _ in range(2)
            )
        )

    outcomes = asyncio.run(run_two())

    assert len(tried) == 1
    assert now == [told("testing-model"), None]
    assert [script.offered[0] for script in scripts] == [["look_at_picture"]] * 2
    assert all(outcome.steps == () for outcome in outcomes)
    test = store.get().test
    assert test is not None and test.passed("pictures")


def test_a_model_that_did_not_answer_its_test_is_tested_again(
    curator: Curator, tmp_path: Path
) -> None:
    tried: list[str] = []
    store = stored(tmp_path / "model")
    working = Curator(
        curator.library,
        store,
        Limits(answer_seconds=5),
        curator.log,
        connect=connected_to(Script(), Script()),
        try_out=trying(tried=tried),
    )
    task = Task(name="Looking", goal="Look.", request="Go.", tools=("look_at_picture",))

    outcome = asyncio.run(working.run(task))
    asyncio.run(working.run(task))

    assert outcome.steps == (NOT_TESTED,)
    assert len(tried) == 2
    assert store.get().test is None


def test_a_task_tells_that_the_model_cannot_see_pictures(
    curator: Curator, tmp_path: Path
) -> None:
    store = stored(tmp_path / "model")
    record_test(store, "answers", "tools")
    working = Curator(
        curator.library,
        store,
        Limits(answer_seconds=5),
        curator.log,
        connect=connected_to(Script(), Script()),
    )
    looking = Task(
        name="Looking", goal="Look.", request="Go.", tools=("look_at_picture",)
    )
    finding = Task(name="Finding", goal="Find.", request="Go.", tools=("find_art",))

    assert asyncio.run(working.run(looking)).steps == (PICTURES_MISSED,)
    assert asyncio.run(working.run(finding)).steps == ()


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
