"""Connecting to an address, and looking up the names of its models."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.fake_model import open_model
from support.lookup_requests import NOWHERE

SECRET = "sk-very-secret-key-1234"


def look_up(client: TestClient, address: str, **changes: object) -> dict[str, Any]:
    response = client.post(
        "/api/curator/model/names", json={"address": address, **changes}
    )
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def test_the_names_of_its_models(client: TestClient) -> None:
    """Asking for them sends no key when there is none, and nothing about art."""
    with open_model(names=["qwen3-vl-8b", "qwen3-vl-32b"]) as model:
        assert look_up(client, model.address) == {
            "names": ["qwen3-vl-8b", "qwen3-vl-32b"],
            "problem": None,
        }
        assert [one["path"] for one in model.requests] == ["/v1/models"]
        assert "authorization" not in model.requests[0]["headers"]


def test_with_the_stored_key(client: TestClient) -> None:
    """It goes along to its own server."""
    with open_model(key=SECRET, names=["hosted-model"]) as model:
        settings = {"address": model.address, "model": "", "key": SECRET}
        client.put("/api/curator/model", json=settings)
        assert look_up(client, model.address) == {
            "names": ["hosted-model"],
            "problem": None,
        }
        assert model.requests[0]["headers"]["authorization"] == f"Bearer {SECRET}"


def test_a_model_server_that_does_not_list_its_models(client: TestClient) -> None:
    """An empty request tells it from something else. It runs no model."""
    with open_model(names=None) as model:
        assert look_up(client, model.address) == {"names": [], "problem": None}
        assert [(one["path"], one["body"]) for one in model.requests] == [
            ("/v1/models", None),
            ("/v1/chat/completions", {}),
        ]


def test_an_address_of_something_else(client: TestClient) -> None:
    """Without /v1, the server has nothing at either path."""
    with open_model() as model:
        assert look_up(client, model.base) == {
            "names": [],
            "problem": {
                "part": "address",
                "message": "Something answers, but not as a model server",
                "advice": "Check the address. It often ends in /v1.",
            },
        }


@pytest.mark.parametrize(
    "answer",
    [
        (200, "<html>Welcome</html>"),
        (200, '{"status": "ok"}'),
        (200, '{"data": [{"name": "no id"}]}'),
        (200, '{"data": "none"}'),
        (200, "[]"),
        (301, ""),
    ],
)
def test_an_answer_that_is_no_list(client: TestClient, answer: tuple[int, str]) -> None:
    """As a web page or a router answers."""
    with open_model(list_answer=answer) as model:
        found = look_up(client, model.address)
    assert found["problem"] is not None
    assert found["problem"]["message"] == "Something answers, but not as a model server"


def test_a_web_server_that_refuses_the_request(client: TestClient) -> None:
    """A model server would never refuse to be asked something."""
    with open_model(names=None, only_pages=True) as model:
        found = look_up(client, model.address)
    assert found["problem"] is not None
    assert found["problem"]["message"] == "Something answers, but not as a model server"


def test_https_where_only_http_answers(client: TestClient) -> None:
    with open_model() as model:
        found = look_up(client, model.address.replace("http://", "https://"))
    assert found["problem"] is not None
    assert found["problem"]["part"] == "address"
    assert found["problem"]["message"] == "Something answers, but not as a model server"


def test_a_list_that_is_not_there(client: TestClient) -> None:
    """As a server says that has no models yet."""
    with open_model(list_answer=(200, '{"object": "list", "data": null}')) as model:
        assert look_up(client, model.address) == {"names": [], "problem": None}


def test_a_name_that_is_told_twice(client: TestClient) -> None:
    with open_model(names=["qwen3", "gemma", "qwen3", ""]) as model:
        assert look_up(client, model.address)["names"] == ["qwen3", "gemma"]


def test_a_server_in_trouble(client: TestClient) -> None:
    with open_model(list_answer=(500, "{}")) as model:
        assert look_up(client, model.address)["problem"] == {
            "part": None,
            "message": "The model server answered with an error",
            "advice": "",
        }


@pytest.mark.parametrize(
    "abilities", [{"endless_list": True}, {"names": None, "broken": "silent"}]
)
def test_an_answer_that_takes_too_long(
    settings: Settings, abilities: dict[str, Any]
) -> None:
    """The lookup as a whole ends soon, unlike the wait for a model's answer."""
    hurried = replace(settings, model_lookup_seconds=0.3)
    with (
        open_model(**abilities) as model,
        TestClient(create_app(hurried)) as client,
    ):
        assert look_up(client, model.address)["problem"] == {
            "part": None,
            "message": "It did not answer within 0.3 seconds",
            "advice": "",
        }


def test_an_address_that_asks_for_a_key(client: TestClient) -> None:
    with open_model(key=SECRET) as model:
        assert look_up(client, model.address)["problem"] == {
            "part": "key",
            "message": "The address asks for a key",
            "advice": "Enter it above.",
        }


def test_a_server_without_a_list_that_asks_for_a_key(client: TestClient) -> None:
    """Also when only the empty request finds out."""
    with open_model(key=SECRET, names=None, open_list=True) as model:
        found = look_up(client, model.address)
    assert found["problem"]["message"] == "The address asks for a key"


def test_a_key_that_is_not_accepted(client: TestClient) -> None:
    """The key is said nowhere."""
    with open_model(key="sk-another-key") as model:
        found = look_up(client, model.address, key=SECRET)
    assert found["problem"] == {
        "part": "key",
        "message": "The address does not accept this key",
        "advice": "Check it, or enter another one.",
    }
    assert SECRET not in str(found)


def test_nothing_answers(client: TestClient) -> None:
    assert look_up(client, f"{NOWHERE}/v1") == {
        "names": [],
        "problem": {
            "part": "address",
            "message": "Nothing answers at this address",
            "advice": "Check it, and whether the computer with the model is on.",
        },
    }


def test_a_lookup_that_fails_changes_nothing(client: TestClient) -> None:
    """The model stays connected, as when its computer is off for a while."""
    address = f"{NOWHERE}/v1"
    client.put("/api/curator/model", json={"address": address, "model": "qwen3"})
    client.post("/api/curator/model/test")
    client.post("/api/curator/model/use-anyway")
    before = client.get("/api/curator/model").json()
    queue = client.get("/api/curator/queue").json()["state"]
    assert look_up(client, address)["problem"] is not None
    assert client.get("/api/curator/model").json() == before
    assert before["connected"] is True and before["use_anyway"] is True
    assert client.get("/api/curator/queue").json()["state"] == queue
