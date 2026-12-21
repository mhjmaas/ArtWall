"""Test helpers that ask the Curator's queue over HTTP."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient


def queue_status(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/curator/queue")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def ask(client: TestClient, action: str, status: int = 200) -> dict[str, Any]:
    """Ask the queue to start, pause, continue, try again, or curate more."""
    response = client.post(f"/api/curator/queue/{action}")
    assert response.status_code == status, response.text
    found: dict[str, Any] = response.json()
    return found


def queue_until(
    client: TestClient, check: Callable[[dict[str, Any]], bool], timeout: float = 10
) -> dict[str, Any]:
    """Wait until the queue's status holds, and return it."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = queue_status(client)
        if check(status):
            return status
        time.sleep(0.02)
    raise AssertionError(f"The queue did not get there: {queue_status(client)}")
