"""The first-time setup over HTTP: whether it is finished, and its step."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_a_fresh_artwall_has_not_started_the_setup(client: TestClient) -> None:
    response = client.get("/api/first-setup")

    assert response.status_code == 200
    assert response.json() == {"finished": False, "step": None, "tried": []}


def test_the_step_is_kept_for_the_next_visit(client: TestClient) -> None:
    saved = client.put("/api/first-setup/step", json={"step": "lists"})

    assert saved.status_code == 200
    assert saved.json()["step"] == "lists"
    assert client.get("/api/first-setup").json() == {
        "finished": False,
        "step": "lists",
        "tried": [],
    }


def test_an_unknown_step_is_refused(client: TestClient) -> None:
    refused = client.put("/api/first-setup/step", json={"step": "elsewhere"})

    assert refused.status_code == 422
    assert client.get("/api/first-setup").json()["step"] is None


def test_a_finished_setup_stays_finished_with_its_last_step(
    client: TestClient,
) -> None:
    client.put("/api/first-setup/step", json={"step": "ready"})

    finished = client.post("/api/first-setup/finish")

    assert finished.status_code == 200
    assert client.get("/api/first-setup").json() == {
        "finished": True,
        "step": "ready",
        "tried": [],
    }


@pytest.mark.parametrize("address", ["/first-setup", "/first-setup/add"])
def test_the_setup_has_an_address(client: TestClient, address: str) -> None:
    """A reload in the first-time setup gets the app, also while adding a picture."""
    response = client.get(address)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
