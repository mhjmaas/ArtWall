"""Test helpers for what the Curator's page tells of translating, and what did not
work."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from support.queue_requests import queue_status, queue_until


def failed(client: TestClient, language: str = "nl") -> dict[str, Any] | None:
    """Return what did not work in a language, or None when all did."""
    told: list[dict[str, Any]] = queue_status(client)["untranslated"]
    return next((one for one in told if one["language"] == language), None)


def works_failed(client: TestClient, language: str = "nl") -> int:
    found = failed(client, language)
    count: int = 0 if found is None else found["works"]
    return count


def shown_as_failed(
    client: TestClient, language: str = "nl", **filters: Any
) -> set[str]:
    """Return the paths of the works that the wall shows with that filter."""
    answer = client.get("/api/art", params={"untranslated": language, **filters})
    assert answer.status_code == 200, answer.text
    return {one["relative_path"] for one in answer.json()["items"]}


def try_again(
    client: TestClient,
    what: str = "failed",
    language: str = "nl",
    source: str | None = None,
) -> int:
    """Press “Try these again”, and return how much is ordered."""
    asked = {"language": language, "what": what, "source": source}
    answer = client.post("/api/translations/retry", json=asked)
    assert answer.status_code == 202, answer.text
    count: int = answer.json()["ordered"]
    return count


def translating_until(
    client: TestClient, check: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    """Wait until what the page tells of translating holds, and return the status."""
    return queue_until(
        client, lambda now: now["translating"] is not None and check(now["translating"])
    )


def ended(client: TestClient) -> dict[str, Any]:
    """Wait until nothing is translated any more, and return the status."""
    return queue_until(client, lambda now: now["translating"] is None)
