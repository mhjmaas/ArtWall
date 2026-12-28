"""Keeping what a test found, and using a model despite it."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.client import ClientFactory
from support.fake_model import FakeModel, open_model


def connect(client: TestClient, fake: FakeModel, **changes: object) -> None:
    settings = {"address": fake.address, "model": fake.name, **changes}
    assert client.put("/api/curator/model", json=settings).status_code == 200


def test_the_result_is_kept(client_factory: ClientFactory) -> None:
    """So that the Curator can decide how to work with the model."""
    with open_model(writes_programs=False) as model, client_factory() as client:
        connect(client, model)
        result = client.post("/api/curator/model/test").json()
        with client_factory() as again:
            assert again.get("/api/curator/model").json()["test"] == result


def test_another_model_forgets_the_result(client: TestClient) -> None:
    """How the Curator works with it does not change what it can do."""
    with open_model() as model:
        connect(client, model)
        client.post("/api/curator/model/test")
        connect(client, model, show_pictures=False, at_once=8)
        assert client.get("/api/curator/model").json()["test"]["ready"] is True
        connect(client, model, model="another")
        assert client.get("/api/curator/model").json()["test"] is None


def test_use_it_anyway_after_a_failed_test(client: TestClient) -> None:
    """The page remembers it, until a test passes."""
    with open_model(uses_tools=False) as model:
        connect(client, model)
        refused = client.post("/api/curator/model/use-anyway")
        assert refused.status_code == 409
        assert refused.json()["detail"] == told("model-missed-nothing")
        client.post("/api/curator/model/test")
        chosen = client.post("/api/curator/model/use-anyway")
        assert chosen.status_code == 200
        assert chosen.json()["use_anyway"] is True
        assert client.get("/api/curator/model").json()["use_anyway"] is True
        model.uses_tools = True
        client.post("/api/curator/model/test")
        assert client.get("/api/curator/model").json()["use_anyway"] is False


def test_a_model_that_passed_needs_no_choice(client: TestClient) -> None:
    with open_model() as model:
        connect(client, model)
        client.post("/api/curator/model/test")
        assert client.post("/api/curator/model/use-anyway").status_code == 409
