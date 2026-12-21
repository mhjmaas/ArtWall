"""Suggesting the names of the models that the endpoint reports."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.fake_model import open_model
from support.lookup_requests import NOWHERE

SECRET = "sk-very-secret-key-1234"


def test_names_that_the_endpoint_reports(client: TestClient) -> None:
    """Asking for them sends no key when there is none, and nothing about art."""
    with open_model(names=["qwen3-vl-8b", "qwen3-vl-32b"]) as model:
        response = client.post(
            "/api/curator/model/names", json={"address": model.address}
        )
        assert response.json() == {"names": ["qwen3-vl-8b", "qwen3-vl-32b"]}
        assert [one["path"] for one in model.requests] == ["/v1/models"]
        assert "authorization" not in model.requests[0]["headers"]


def test_endpoint_without_names(client: TestClient) -> None:
    """Any name can be typed then."""
    with open_model(names=None) as model:
        response = client.post(
            "/api/curator/model/names", json={"address": model.address}
        )
        assert response.json() == {"names": []}


def test_names_with_a_key(client: TestClient) -> None:
    """The stored key goes along to its own server, and is said nowhere."""
    with open_model(key=SECRET, names=["hosted-model"]) as model:
        settings = {"address": model.address, "model": "", "key": SECRET}
        client.put("/api/curator/model", json=settings)
        response = client.post(
            "/api/curator/model/names", json={"address": model.address}
        )
        assert response.json() == {"names": ["hosted-model"]}
        assert model.requests[0]["headers"]["authorization"] == f"Bearer {SECRET}"
        asked_without = client.post(
            "/api/curator/model/names", json={"address": model.address, "key": None}
        )
        assert asked_without.json() == {"names": []}
        assert SECRET not in asked_without.text


def test_names_where_nothing_answers(client: TestClient) -> None:
    response = client.post("/api/curator/model/names", json={"address": NOWHERE})
    assert response.json() == {"names": []}
