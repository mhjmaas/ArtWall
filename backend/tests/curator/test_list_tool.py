"""Reading the lists that the Curator chooses from."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi.testclient import TestClient

from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.task import PLAIN, Task
from support.list_requests import add, change
from support.scripted_model import Script


def read_lists(curator: Curator) -> dict[str, Any]:
    script = Script(turns=[[("read_lists", {})]])
    task = Task(name="Lists", goal="Read.", request="Go.", tools=("read_lists",))
    asyncio.run(run_task(task, script.model(), PLAIN, curator.library))
    [answer] = script.answers
    found: dict[str, Any] = answer
    return found


def test_the_lists_say_what_belongs_in_each_and_whether_it_may_be_used(
    client: TestClient, curator: Curator
) -> None:
    add(client, "collections", "Quiet Evenings")
    change(
        client,
        "collections",
        name="Quiet Evenings",
        description="Calm scenes at dusk.",
        curator_may_use=False,
    )

    answer = read_lists(curator)

    assert set(answer) == {"styles", "tags", "collections"}
    assert answer["collections"] == [
        {
            "name": "Quiet Evenings",
            "what_belongs_here": "Calm scenes at dusk.",
            "curator_may_use": False,
        }
    ]
    impressionism = next(
        one for one in answer["styles"] if one["name"] == "Impressionism"
    )
    assert impressionism["curator_may_use"] is True
    assert impressionism["what_belongs_here"]
    assert len(answer["tags"]) > 20
