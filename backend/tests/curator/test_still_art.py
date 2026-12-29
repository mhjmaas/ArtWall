"""What a user hides while a task runs is in none of its later requests to the model."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import RunContext, Tool

from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.steps import Step
from artwall.curator.task import PLAIN, Task, TaskOutcome, ToolName
from artwall.curator.tools.answers import Answer, reported
from artwall.curator.workbench import Workbench
from support.client import rescan
from support.copies import copy_to
from support.curator_runs import artwork_id, mark_folders
from support.scripted_model import Calls, Script, Turn

WAVE = "Seascapes/Die Welle.jpg"
COPY = "Private/Us at the beach.jpg"


def run(curator: Curator, script: Script, **task: Any) -> TaskOutcome:
    """Run a task that may read the art, about nothing unless told otherwise."""
    tools: tuple[ToolName, ...] = (
        "look_through_art_folders",
        "find_art",
        "read_artwork",
    )
    settings: dict[str, Any] = {
        "name": "Looking around",
        "goal": "Look around.",
        "request": "Tell me about the art.",
        "tools": tools,
        **task,
    }
    return asyncio.run(
        run_task(Task(**settings), script.model(), PLAIN, curator.library)
    )


def choose_kind(client: TestClient, work: str, kind: str) -> None:
    changes = {"kind": kind}
    answer = client.patch(f"/api/art/{quote(work, safe='')}", json=changes)
    assert answer.status_code == 200, answer.text


def after(change: Callable[[], object], calls: Calls) -> Turn:
    """A turn in which the user changes something while the model thinks."""

    def turn(_: Script) -> Calls:
        change()
        return calls

    return turn


@pytest.mark.parametrize("by", ["the work", "its folder"])
def test_a_task_stops_once_its_work_is_no_art(
    client: TestClient, curator: Curator, by: str
) -> None:
    work = artwork_id(client, "Die Welle.jpg")

    def hide() -> None:
        if by == "the work":
            choose_kind(client, work, "ai-image")
        else:
            mark_folders(client, {"Seascapes": "ai-image"})

    read: Calls = [("read_artwork", {"id": work})]
    script = Script(turns=[read, after(hide, read)])

    outcome = run(curator, script, artwork_id=work)

    assert outcome.problem == "gone"
    assert len(script.requests) == 2


@pytest.mark.parametrize(
    "calls", [[("find_art", {})], [("look_through_art_folders", {})]]
)
def test_a_folder_that_is_hidden_meanwhile_is_forgotten(
    client: TestClient, curator: Curator, art_root: Path, calls: Calls
) -> None:
    """The work itself stays art, because the user said so."""
    work = artwork_id(client, "Die Welle.jpg")
    copy_to(art_root, WAVE, COPY)
    rescan(client)
    mark_folders(client, {"Private": "art"})
    choose_kind(client, work, "art")
    script = Script(
        turns=[
            calls,
            after(lambda: mark_folders(client, {"Private": "ai-image"}), calls),
            calls,
        ]
    )

    outcome = run(curator, script, artwork_id=work)

    assert outcome.done
    before, later = script.requests[:2], script.requests[2:]
    assert "Private" in str(before)
    assert "Private" not in str(later)
    assert "Us at the beach" not in str(later)
    # It starts over, and does not go on with a gap in what was said.
    assert len(later[0]) == 1
    assert "Seascapes" in str(later[-1])


def test_a_work_that_is_no_art_any_more_is_forgotten(
    client: TestClient, curator: Curator
) -> None:
    """In a task about all art, such as that which suggests the lists."""
    work = artwork_id(client, "Die Welle.jpg")
    look: Calls = [("find_art", {})]
    hide = after(lambda: choose_kind(client, work, "other"), look)
    script = Script(turns=[look, hide, look])

    outcome = run(curator, script)

    assert outcome.done
    assert "Die Welle" in str(script.requests[1])
    assert "Die Welle" not in str(script.requests[2:])
    assert "La Rochelle" in str(script.requests[-1])


def test_what_a_task_kept_is_forgotten_with_it(
    client: TestClient, curator: Curator
) -> None:
    kept: list[str] = []

    async def keep(ctx: RunContext[Workbench], words: str) -> Answer:
        """Keep some words."""
        kept.append(words)
        return Answer("Kept.", (Step({"code": "saving-details", "values": {}}, "."),))

    work = artwork_id(client, "Die Welle.jpg")
    turns: list[Turn] = [
        [("find_art", {}), ("keep", {"words": "Die Welle"})],
        after(lambda: choose_kind(client, work, "other"), [("find_art", {})]),
        [("keep", {"words": "Signac"})],
    ]

    run(
        curator,
        Script(turns=turns),
        extra=(Tool(reported(keep)),),
        forget=kept.clear,
    )

    assert kept == ["Signac"]


def test_other_changes_do_not_start_a_task_again(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    """An edit, a mark of a folder without art, or a file with another name."""
    work = artwork_id(client, "Die Welle.jpg")

    def change() -> None:
        address = f"/api/art/{quote(work, safe='')}"
        assert client.patch(address, json={"title": "The Wave"}).status_code == 200
        mark_folders(client, {"Family photos": "ai-image"})
        (art_root / WAVE).rename(art_root / "Seascapes" / "The Wave.jpg")
        rescan(client)

    look: Calls = [("find_art", {}), ("look_through_art_folders", {})]
    script = Script(turns=[look, after(change, look)])

    run(curator, script)

    assert len(script.requests) == 3
    assert len(script.requests[-1]) == 5
