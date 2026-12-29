"""Each thing that can go wrong with the translation of a work, by the table in the
specification: a failure is of the work, and not of a model that does not answer."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from support.curating import start
from support.edit_requests import detail
from support.queue_requests import ask as tell_queue
from support.queue_requests import queue_until
from support.scripted_model import Script
from support.translating import HARVEST, MILL, PHOTO, translations, until
from support.translating_works import (
    ALL,
    BESCHRIJVING,
    ask,
    in_english,
    saving,
    state,
    translated,
    words,
)


def silent(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    raise ModelHTTPError(503, "fake", "Unavailable")


def test_after_three_failed_tries_it_leaves_the_queue_as_it_was(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    before = detail(harvest, HARVEST)
    scripts += [Script([]) for _ in range(3)]

    translated(harvest)

    assert detail(harvest, HARVEST) == before
    assert scripts == []
    # A user can ask again, with three new tries.
    scripts.append(Script([saving(**ALL)]))
    translated(harvest)
    assert words(harvest) == ALL


def test_a_model_that_does_not_answer_is_no_failed_try(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    """However long it takes. Only whether it is there is asked meanwhile."""
    scripts.append(FunctionModel(silent))
    ask(harvest)
    until(lambda: not scripts)
    for _ in range(4):
        status = queue_until(harvest, lambda now: now["state"] == "lost")
        tell_queue(harvest, "try-again")
        status = queue_until(harvest, lambda now: now["retry_in"] is not None)
        assert status["state"] == "lost"
        assert status["retry_in"] >= 50
        assert state(harvest) == (True, True)

    scripts.append(Script([saving(**ALL)]))
    tell_queue(harvest, "try-again")
    until(lambda: not state(harvest)[1])
    assert words(harvest) == ALL


def test_what_was_saved_before_the_model_was_lost_stays(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    asked = []

    def lost_later(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        asked.append(1)
        if len(asked) > 1:
            return silent(messages, info)
        given = {"title": "De oogst"}
        return ModelResponse(parts=[ToolCallPart("save_translation", given)])

    scripts.append(FunctionModel(lost_later))
    ask(harvest)
    until(lambda: words(harvest)["title"] is not None)
    assert state(harvest) == (True, True)

    rest = {name: one for name, one in ALL.items() if name != "title"}
    scripts.append(Script([saving(**rest)]))
    tell_queue(harvest, "try-again")
    until(lambda: not state(harvest)[1])

    assert words(harvest) == ALL


def test_a_lost_model_stops_curating_too_and_the_other_way_around(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    scripts.append(FunctionModel(silent))
    start(harvest, detail(harvest, MILL)["id"])
    queue_until(harvest, lambda now: now["state"] == "lost")

    ask(harvest)
    time.sleep(0.3)  # Only to see that it does not start, which would find no script.

    assert state(harvest) == (True, True)
    tell_queue(harvest, "pause")


def test_without_a_model_it_cannot_be_asked_for(harvest: TestClient) -> None:
    assert detail(harvest, HARVEST)["translation"]["is_offered"]
    harvest.app.state.curator._store.remove()  # type: ignore[attr-defined]
    work = detail(harvest, HARVEST)["id"]
    assert not detail(harvest, HARVEST)["translation"]["is_offered"]

    answer = harvest.post("/api/translations/work", json={"id": work, "language": "nl"})

    assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "no-model")
    assert state(harvest) == (True, False)


def test_when_the_model_goes_nothing_stays_waiting(harvest: TestClient) -> None:
    tell_queue(harvest, "pause")
    ask(harvest)
    assert state(harvest) == (True, True)

    harvest.app.state.curator._store.remove()  # type: ignore[attr-defined]

    until(lambda: state(harvest) == (True, False))


@pytest.mark.parametrize("path", [PHOTO, MILL])
def test_only_art_that_was_curated_can_be_translated(
    harvest: TestClient, path: str
) -> None:
    """Curating gives the rest its language, and nothing of a photo goes to a model."""
    in_english(harvest, path)
    work = detail(harvest, path)
    assert state(harvest, path) == (False, False)

    answer = harvest.post(
        "/api/translations/work", json={"id": work["id"], "language": "nl"}
    )

    assert answer.status_code == 422
    assert answer.json()["detail"]["code"] == "only-curated-translated"


def test_a_work_that_is_not_there(harvest: TestClient) -> None:
    given = {"id": "sha256:" + "0" * 64, "language": "nl"}
    assert harvest.post("/api/translations/work", json=given).status_code == 404
    wrong = {"id": "x", "language": "xx"}
    assert harvest.post("/api/translations/work", json=wrong).status_code == 422


def test_a_limit_of_a_task_is_a_failed_try_that_keeps_what_was_right(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    wrong = saving(description=BESCHRIJVING.replace("1888", "1898"))
    first = Script([saving(**{**ALL, "description": ""}), *[wrong] * 20])
    second = Script([saving(description=BESCHRIJVING)])
    scripts += [first, second]

    translated(harvest)

    assert len(first.requests) == 8
    assert words(harvest) == ALL
    assert translations(harvest)["orders"] == []
