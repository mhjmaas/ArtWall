"""The first-time setup over HTTP: whether it is finished, and its step."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.language_requests import speak


def test_a_fresh_artwall_has_not_started_the_setup(client: TestClient) -> None:
    response = client.get("/api/first-setup")

    assert response.status_code == 200
    assert response.json() == {
        "finished": False,
        "step": None,
        "tried": [],
        "asks_language": True,
    }


def test_the_step_is_kept_for_the_next_visit(client: TestClient) -> None:
    saved = client.put("/api/first-setup/step", json={"step": "lists"})

    assert saved.status_code == 200
    assert saved.json()["step"] == "lists"
    assert client.get("/api/first-setup").json() == {
        "finished": False,
        "step": "lists",
        "tried": [],
        "asks_language": False,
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
        "asks_language": False,
    }


def test_the_language_stays_a_step_once_it_was_asked(client: TestClient) -> None:
    """Also when it was chosen meanwhile, so that Back leads to it."""
    client.put("/api/first-setup/step", json={"step": "language"})
    speak(client, "nl")

    for step in ("folders", "ready"):
        client.put("/api/first-setup/step", json={"step": step})
        assert client.get("/api/first-setup").json()["asks_language"] is True


def test_somebody_who_chose_already_is_not_asked(client: TestClient) -> None:
    speak(client, "en")

    setup = client.get("/api/first-setup").json()

    assert (setup["step"], setup["asks_language"]) == (None, False)


def test_an_empty_art_folder_counts_while_the_language_is_asked(
    client: TestClient, art_root: Path
) -> None:
    """As at the folders, which come next and tell that it is empty."""
    asked = client.put("/api/first-setup/step", json={"step": "language"})
    assert asked.status_code == 200
    for path in art_root.rglob("*.jpg"):
        path.unlink()

    assert rescan(client)["total"] == 0


@pytest.mark.parametrize("address", ["/first-setup", "/first-setup/add"])
def test_the_setup_has_an_address(client: TestClient, address: str) -> None:
    """A reload in the first-time setup gets the app, also while adding a picture."""
    response = client.get(address)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
