"""A translation while the catalog is busy, and what open pages hear of it."""

from __future__ import annotations

import sqlite3
import time

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from artwall.catalog.queue.store import CuratorQueueStore
from artwall.catalog.store import Catalog
from artwall.catalog.translating.by_curator import CuratorsTranslations
from artwall.core import busy_database
from support.busy_catalog import busy_for
from support.curating import saving as curating
from support.curating import start, statuses
from support.edit_requests import detail, save
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_until
from support.scripted_model import Script
from support.translating import HARVEST, MILL, until
from support.translating_works import ALL, ask, saving, state, words

NO_MATCH = curating(title=None, title_language=None, style=None, tags=None)


@pytest.fixture(autouse=True)
def soon(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(busy_database, "RETRY_SECONDS", 0.01)


@pytest.mark.parametrize("method", ["done", "failed", "release", "keep"])
def test_it_ends_and_the_work_can_be_curated_again(
    harvest: TestClient,
    scripts: list[Script | Model],
    monkeypatch: pytest.MonkeyPatch,
    method: str,
) -> None:
    """None of it is a failed try more, and no model is asked for the same again."""
    first = Script([saving(**ALL)])
    if method == "failed":
        scripts.append(Script([]))
    if method == "release":
        # Its original changes meanwhile, so it has another turn.
        first.hold_before = 0
        scripts.append(first)
        first = Script([saving(description="Mijn akker.")])
    scripts.append(first)
    left = busy_for(monkeypatch, CuratorsTranslations, method)
    ask(harvest)
    if method == "release":
        held = first_of(scripts)
        assert held.held.wait(10)
        save(harvest, {"description": "My field.", "language": "en"}, HARVEST)
        held.gate.set()
    until(lambda: not state(harvest)[1])

    assert left == []
    assert words(harvest)["title"] == ALL["title"]
    assert scripts == []
    scripts.append(Script([NO_MATCH, NO_MATCH]))
    work = detail(harvest, HARVEST)["id"]
    start(harvest, work)
    until(lambda: statuses(harvest)[work]["ended"])


def first_of(scripts: list[Script | Model]) -> Script:
    script = scripts[0]
    assert isinstance(script, Script)
    return script


def test_works_that_were_taken_together_both_go_on(
    harvest: TestClient,
    scripts: list[Script | Model],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The one to curate is read after both were taken."""
    tell_queue(harvest, "pause")
    ask(harvest)
    mill = detail(harvest, MILL)["id"]
    start(harvest, mill)
    taken: list[int] = []
    take = CuratorQueueStore.take

    def taking(self: CuratorQueueStore, *args: object) -> object:
        found = take(self, *args)  # type: ignore[arg-type]
        if found and not taken:
            taken.append(len(found))
            busy_for(monkeypatch, Catalog, "find")
        return found

    monkeypatch.setattr(CuratorQueueStore, "take", taking)
    model = FunctionModel(either)
    scripts += [model, model]
    tell_queue(harvest, "continue")

    until(lambda: not state(harvest)[1] and statuses(harvest)[mill]["ended"])

    assert taken == [2]
    assert words(harvest) == ALL


def either(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """Translate or curate, whichever the task is."""
    names = {tool.name for tool in info.function_tools}
    turn = saving(**ALL) if "save_translation" in names else NO_MATCH
    return Script([turn])._reply(messages, info)


def test_open_pages_hear_nothing_while_the_model_is_silent(
    harvest: TestClient,
    scripts: list[Script | Model],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    published: list[int] = []
    publish = Catalog.publish

    def counted(self: Catalog) -> None:
        published.append(1)
        publish(self)

    def silent(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ModelHTTPError(503, "fake", "Unavailable")

    monkeypatch.setattr(Catalog, "publish", counted)
    scripts.append(FunctionModel(silent))
    ask(harvest)
    # Then it was asked whether it is there too, which the next script would answer.
    queue_until(harvest, lambda now: now["state"] == "lost")
    time.sleep(0.3)  # Only to see that nothing is told.
    assert published == []

    scripts.append(Script([saving(**ALL)]))
    tell_queue(harvest, "try-again")
    until(lambda: not state(harvest)[1])
    until(lambda: published)


def test_a_busy_catalog_while_it_is_read_is_no_failed_try(
    harvest: TestClient,
    scripts: list[Script | Model],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """More often than a work is tried."""
    left = busy_for(monkeypatch, CuratorsTranslations, "names_lacking", times=5)
    scripts.append(Script([saving(**ALL)]))

    ask(harvest)
    until(lambda: not state(harvest)[1])

    assert left == []
    assert words(harvest) == ALL


def test_a_fault_while_it_is_settled_ends_it_as_failed(
    harvest: TestClient,
    scripts: list[Script | Model],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its texts are kept by then, so at most two more turns find nothing to do."""
    left = busy_for(
        monkeypatch, CuratorsTranslations, "done", 1_000, sqlite3.SQLITE_ERROR
    )
    scripts += [Script([saving(**ALL)]), Script([]), Script([])]

    ask(harvest)
    until(lambda: not state(harvest)[1])

    assert 1_000 - len(left) == 3
    assert words(harvest) == ALL
