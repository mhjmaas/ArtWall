"""What the API tells when the wall cannot be read as it was asked for."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    "asked",
    [
        {"after": "gone"},
        {"after": "gone", "group": "tag"},
    ],
)
def test_a_wall_goes_on_only_after_a_work_on_it(
    client: TestClient, asked: dict[str, str | int]
) -> None:
    response = client.get("/api/art", params=asked)
    assert response.status_code == 422
    assert response.json()["detail"] == {"code": "after-not-accepted", "values": {}}


def test_a_page_starts_at_one_place(client: TestClient) -> None:
    response = client.get("/api/art", params={"after": "gone", "offset": 1})
    assert response.status_code == 422
    assert response.json()["detail"] == {"code": "not-accepted", "values": {}}


@pytest.mark.parametrize("asked", ["position", "random", "sections"])
def test_a_collection_that_no_filter_can_name(client: TestClient, asked: str) -> None:
    response = client.get(
        f"/api/art/{asked}", params={"id": "any", "collection": "Favorites"}
    )
    assert response.status_code == 422
    assert response.json()["detail"] == {
        "code": "collections-not-accepted",
        "values": {},
    }
