"""Test helpers that set web search up, and read its settings."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.fake_tavily import KEY

WEB = "/api/web-search"


def connect(
    client: TestClient, credential: str = KEY, engine: str = "tavily"
) -> dict[str, Any]:
    """Enter a key or an address, and return what came of checking it."""
    given = {"engine": engine, "credential": credential}
    response = client.put(f"{WEB}/connection", json=given)
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer


def web_search(client: TestClient) -> dict[str, Any]:
    """Return the settings of web search."""
    response = client.get(WEB)
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer


def limit(client: TestClient, per_work: int = 3, per_month: int | None = 900) -> None:
    """Store how much may be searched."""
    limits = {"per_work": per_work, "per_month": per_month}
    response = client.put(f"{WEB}/limits", json=limits)
    assert response.status_code == 200, response.text


def try_out(client: TestClient, words: str = "die welle") -> dict[str, Any]:
    """Test web search with some words."""
    response = client.post(f"{WEB}/test", json={"words": words})
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer
