"""Test helpers that read and choose the language of Artwall."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def language(client: TestClient) -> dict[str, Any]:
    """Return the chosen language, and those that are offered."""
    response = client.get("/api/language")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def works_lacking(client: TestClient) -> int:
    """Return how many works lack something in the language of Artwall, whether that is
    offered to be translated or not."""
    response = client.get("/api/translations")
    assert response.status_code == 200, response.text
    count: int = response.json()["works_lacking"]
    return count


def speak(client: TestClient, chosen: str) -> None:
    """Choose a language."""
    response = client.put("/api/language", json={"language": chosen})
    assert response.status_code == 200, response.text
    assert response.json() == language(client)
    assert response.json()["chosen"] == chosen
