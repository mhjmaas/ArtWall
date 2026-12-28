"""Gathering takes no more than its share of the time of a task, however slow a source
is."""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.core.config import Settings
from artwall.curator import workbench
from artwall.curator.curating import gathering
from artwall.curator.curating.task import LIMITS, TaskLimits
from artwall.curator.log import CuratorLog
from support.asking_again import SNOW, told_again
from support.by_artist import (
    ARTIST,
    SEARCHED_TITLE,
    WRONG_TITLE,
)
from support.curating import curated, saving, start, statuses
from support.evidence import curate, evidence_of
from support.fake_source import NOTHING, Answer, InTurns, Museum, busy_for
from support.lookup_requests import add_museum
from support.queue_requests import queue_until
from support.scripted_model import Script

BOTH = f"{ARTIST} {SEARCHED_TITLE}"


def test_a_busy_source_does_not_use_up_the_task(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gathering, "SECONDS_FOR_ANSWER", 0.3)
    museum_only.answers["/search"] = InTurns([busy_for(1), Answer({"data": [SNOW]})])

    script = curate(client, scripts, winter)

    [searched] = evidence_of(script)["searched"]
    assert searched["sources"] == [
        {"source": "Museum", "problem": "Museum took too long to answer."}
    ]
    assert told_again(script)["found"][0]["searched_for"] == BOTH


def test_it_leaves_the_model_time_to_decide(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each source gets its share of what is left, however long it asks to wait."""
    monkeypatch.setattr(workbench, "SECONDS_TO_DECIDE", LIMITS.seconds - 1)
    add_museum(client, museum_only, name="Other museum", per_minute=6_000)
    museum_only.answers["/search"] = InTurns([busy_for(300), Answer(NOTHING)])

    started = time.monotonic()
    script = curate(client, scripts, winter)

    assert time.monotonic() - started < 10
    first, *_ = evidence_of(script)["searched"]
    silent, answered = first["sources"]
    assert silent["problem"] == "Museum took too long to answer."
    assert answered == {"source": "Other museum", "results": 0}
    assert "saved" in script.answers[-1]


def test_near_the_end_of_the_task_nothing_is_searched(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workbench, "SECONDS_TO_DECIDE", 10_000.0)

    script = curate(client, scripts, winter)

    [searched] = evidence_of(script)["searched"]
    [museum] = searched["sources"]
    assert museum["problem"] == "There was no time left to ask Museum."
    assert museum_only.requests == []


def slow(send: Callable[[bytes], object]) -> None:
    time.sleep(1)


def test_the_time_limit_holds_while_it_gathers(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The model was never asked, and the log has what was done."""
    CuratorLog(settings.data_dir).switch(on=True)
    monkeypatch.setattr(workbench, "SECONDS_TO_DECIDE", 0.0)
    monkeypatch.setattr("artwall.curator.curating.task.LIMITS", TaskLimits(seconds=0.4))
    monkeypatch.setattr(gathering, "SECONDS_FOR_ANSWER", 60.0)
    monkeypatch.setattr(workbench.Workbench, "seconds_for", lambda *_: 60.0)
    museum_only.answers["/search"] = Answer(stream=slow)
    script = Script([saving()])
    scripts.append(script)

    ended = curated(client, winter)

    assert ended["result"] == "failed"
    assert ended["message"].startswith("Stopped after 0.4 seconds")
    assert script.requests == []
    [task] = CuratorLog(settings.data_dir).tasks()
    kept = CuratorLog(settings.data_dir).task(task.id)
    assert kept is not None
    assert [one.who for one in kept.entries][:2] == [
        "Artwall gave the task",
        f"Read the details of “{WRONG_TITLE.replace(' - ', ' ')}”",
    ]


def test_the_queue_tells_what_it_does_while_it_gathers(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    def wait(send: Callable[[bytes], object]) -> None:
        time.sleep(1.5)
        send(b'{"data": []}')

    museum_only.answers["/search"] = Answer(stream=wait)
    script = Script([saving()])
    scripts.append(script)
    start(client, winter)

    status = queue_until(
        client,
        lambda one: any(
            busy["doing"] and busy["doing"]["told"]["code"] == "searching-source"
            for busy in one["busy"]
        ),
    )

    [busy] = status["busy"]
    assert busy["doing"]["told"] == told(
        "searching-source", source="Museum", words=BOTH
    )
    assert busy["steps"][0]["told"]["code"] == "details-read"
    assert script.requests == []
    assert statuses(client)[winter]["steps"]
