"""Testing the Curator's model with made-up examples, line by line."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import ToldCode, told
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection, Limits
from artwall.curator.model.trial import try_model
from support.client import ClientFactory
from support.fake_model import FakeModel, open_model
from support.lookup_requests import NOWHERE

SECRET = "sk-very-secret-key-1234"

LINES = ["answers", "tools", "long", "pictures", "steps"]


def connect(client: TestClient, fake: FakeModel, **changes: object) -> None:
    settings = {"address": fake.address, "model": fake.name, **changes}
    assert client.put("/api/curator/model", json=settings).status_code == 200


def run_test(client: TestClient) -> dict[str, Any]:
    response = client.post("/api/curator/model/test")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def passed(result: dict[str, Any]) -> dict[str, bool]:
    return {line["id"]: line["passed"] for line in result["lines"]}


def note(result: dict[str, Any], line_id: str) -> ToldCode | None:
    return next(line["note"] for line in result["lines"] if line["id"] == line_id)


def code_of(said: ToldCode | None) -> str | None:
    return said and said["code"]


def test_a_capable_model_passes_every_line(client: TestClient) -> None:
    """With made-up examples only, and the picture inside the request."""
    with open_model() as model:
        connect(client, model)
        result = run_test(client)
        sent = json.dumps([one["body"] for one in model.requests])
    assert "Sunset" not in sent and "Albums" not in sent
    assert '"url": "data:image/png;base64,' in sent
    assert [line["id"] for line in result["lines"]] == LINES
    assert passed(result) == dict.fromkeys(LINES, True)
    assert result["ready"] is True
    assert code_of(note(result, "answers")) == "model-answered"
    assert note(result, "tools") is None
    assert note(result, "steps") == told("steps-make-faster")


def test_a_model_without_tools_will_probably_not_manage(client: TestClient) -> None:
    with open_model(uses_tools=False) as model:
        connect(client, model)
        result = run_test(client)
    assert passed(result)["tools"] is False
    assert note(result, "tools") == told("tools-not-used")
    assert result["ready"] is False


def test_a_long_message_that_loses_its_start(client: TestClient) -> None:
    """As a model server with a short context length does, by default or by setting."""
    with open_model(context=8000) as model:
        connect(client, model)
        result = run_test(client)
    assert passed(result) == {**dict.fromkeys(LINES, True), "long": False}
    assert note(result, "long") == told("long-message-forgotten")
    assert result["ready"] is True


def test_a_long_message_that_is_refused(client: TestClient) -> None:
    with open_model(context=8000, refuses_long=True) as model:
        connect(client, model)
        result = run_test(client)
    assert passed(result)["long"] is False
    assert note(result, "long") == told("long-message-refused")


def test_a_model_that_does_not_see_pictures(client: TestClient) -> None:
    with open_model(sees=False) as model:
        connect(client, model)
        result = run_test(client)
    assert passed(result) == {**dict.fromkeys(LINES, True), "pictures": False}
    assert note(result, "pictures") == told("pictures-not-seen")


def test_a_model_that_does_not_write_programs(client: TestClient) -> None:
    with open_model(writes_programs=False) as model:
        connect(client, model)
        result = run_test(client)
    assert passed(result) == {**dict.fromkeys(LINES, True), "steps": False}
    assert note(result, "steps") == told("steps-not-together")
    assert result["ready"] is True


def not_answered(result: dict[str, Any]) -> tuple[str | None, ToldCode | None]:
    """Return which setting is wrong, and what the first line says."""
    assert passed(result) == dict.fromkeys(LINES, False)
    assert result["ready"] is False
    assert [note(result, line) for line in LINES[1:]] == [told("not-tried")] * 4
    return result["problem"], note(result, "answers")


def test_wrong_key(client: TestClient) -> None:
    with open_model(key=SECRET) as model:
        connect(client, model, key="sk-wrong")
        result = run_test(client)
    assert not_answered(result) == ("key", told("model-key-refused"))


def test_missing_key(client: TestClient) -> None:
    with open_model(key=SECRET) as model:
        connect(client, model)
        result = run_test(client)
    assert not_answered(result) == ("key", told("model-key-needed"))


def test_with_the_right_key(client: TestClient) -> None:
    """It goes along with every request, and comes back in no answer."""
    with open_model(key=SECRET) as model:
        connect(client, model, key=SECRET)
        response = client.post("/api/curator/model/test")
        headers = [one["headers"].get("authorization") for one in model.requests]
    assert response.json()["ready"] is True
    assert set(headers) == {f"Bearer {SECRET}"}
    assert SECRET not in response.text


def test_without_a_key_none_is_sent(client: TestClient) -> None:
    with open_model() as model:
        connect(client, model)
        run_test(client)
        assert all("authorization" not in one["headers"] for one in model.requests)


@pytest.mark.parametrize("names", [["other-model"], None])
def test_wrong_model_name(client: TestClient, names: list[str] | None) -> None:
    """Also when the endpoint reports no names, by what it says."""
    with open_model(names=names) as model:
        connect(client, model, model="no-such-model")
        result = run_test(client)
    assert not_answered(result) == ("model", told("model-not-at-address"))


def test_address_of_something_else(client: TestClient) -> None:
    """Without /v1, the server has nothing at the path."""
    with open_model() as model:
        connect(client, model, address=model.base)
        result = run_test(client)
    assert not_answered(result) == ("address", told("no-model-server"))


def test_nothing_answers(client: TestClient) -> None:
    """Saving works all the same, as when the computer with the model is off."""
    client.put("/api/curator/model", json={"address": f"{NOWHERE}/v1", "model": "m"})
    result = run_test(client)
    assert not_answered(result) == ("address", told("nothing-at-model-address"))
    assert client.get("/api/curator/model").json()["connected"] is True


@pytest.mark.parametrize(
    ("broken", "said"),
    [
        ("close", "model-answer-broke-off"),
        ("cut_off", "model-answer-broke-off"),
        ("garbage", "model-answer-unreadable"),
        ("error", "model-server-error"),
    ],
)
def test_answers_that_are_no_answer(client: TestClient, broken: str, said: str) -> None:
    with open_model(broken=broken) as model:
        connect(client, model)
        result = run_test(client)
    assert code_of(not_answered(result)[1]) == said


def test_a_slow_answer_is_no_failure(client: TestClient) -> None:
    """The time is named, so that the user can decide."""
    with open_model(delay=0.3) as model:
        connect(client, model)
        result = run_test(client)
    assert result["ready"] is True
    answered = note(result, "answers")
    assert answered is not None and answered["values"]["seconds"] >= 0.3


def test_a_missing_answer(client_factory: ClientFactory, settings: Settings) -> None:
    """Requests have a time limit, which the result names."""
    patient = replace(settings, model_answer_seconds=0.5)
    with (
        open_model(broken="silent") as model,
        TestClient(create_app(patient)) as client,
    ):
        connect(client, model)
        result = run_test(client)
    assert not_answered(result) == (None, told("model-silent", seconds=0.5))


def test_an_answer_that_is_too_long() -> None:
    """Answers have a size limit."""
    with open_model() as model:
        connection = Connection(address=model.address, model=model.name)
        result = asyncio.run(try_model(connection, Limits(5, answer_bytes=100)))
    assert not result.passed("answers")
    assert result.lines[0].note == told("model-answer-too-long")


def test_the_key_is_never_logged(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """Not even when every library logs everything, and the key is refused."""
    caplog.set_level(logging.DEBUG)
    with open_model(key="sk-another-key") as model:
        connect(client, model, key=SECRET)
        response = client.post("/api/curator/model/test")
        client.post("/api/curator/model/names", json={"address": model.address})
    assert SECRET not in caplog.text
    assert SECRET not in response.text


def test_nothing_to_test_without_an_address_and_a_model(client: TestClient) -> None:
    client.put("/api/curator/model", json={"address": "", "model": ""})
    response = client.post("/api/curator/model/test")
    assert response.status_code == 409
    assert response.json()["detail"] == told("model-not-complete")
