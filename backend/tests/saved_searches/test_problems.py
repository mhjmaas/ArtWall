"""What the API tells when a saved search cannot be kept, replaced, or removed."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from httpx import Response

URL = "/api/saved-searches"


def _problem(response: Response, status: int) -> Any:
    assert response.status_code == status, response.text
    return response.json()["detail"]


def test_a_name_is_used_once(client: TestClient) -> None:
    client.post(URL, json={"name": "Blue", "query": "blue"})
    again = client.post(URL, json={"name": "Blue", "query": "sky"})
    assert _problem(again, 409) == {
        "code": "saved-search-exists",
        "values": {"name": "Blue"},
    }


def test_one_that_is_not_there(client: TestClient) -> None:
    """Someone else may have deleted it."""
    told = {"code": "saved-search-not-found", "values": {"name": "Blue"}}
    replaced = client.put(f"{URL}/Blue", json={"name": "Blue", "query": "blue"})
    assert _problem(replaced, 404) == told
    assert _problem(client.delete(f"{URL}/Blue"), 404) == told


def test_each_field_tells_what_is_wrong(client: TestClient) -> None:
    unnamed = client.post(
        URL, json={"name": " ", "collections": ["saved-search:Other"]}
    )
    assert [(one["loc"], one["code"]) for one in _problem(unnamed, 422)] == [
        (["body", "name"], "saved-search-name-missing"),
        (["body", "collections"], "collections-not-accepted"),
    ]


def test_the_name_is_that_of_the_address(client: TestClient) -> None:
    renamed = client.put(f"{URL}/Blue", json={"name": "Red"})
    [problem] = _problem(renamed, 422)
    assert (problem["loc"], problem["code"]) == (["body", "name"], "not-accepted")
