"""Asking the API through a test client, and waiting for what it tells."""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

import pytest
from fastapi.testclient import TestClient

ClientFactory = Callable[[], AbstractContextManager[TestClient]]

BETWEEN_LOOKS = 0.005
"""Seconds between asking again. A scan of a test's art takes about ten milliseconds,
and more than a thousand tests wait for one."""


def finish_setup(client: TestClient) -> None:
    """Finish the first-time setup, after which an art root without any art no longer
    counts as empty."""
    assert client.post("/api/first-setup/finish").status_code == 200


def rescan(client: TestClient) -> dict[str, Any]:
    """Run a manual scan and return the first batch of what it published."""
    assert client.post("/api/rescan").status_code == 200
    page: dict[str, Any] = client.get("/api/art").json()
    return page


def wait_for_art(
    client: TestClient,
    predicate: Callable[[dict[str, Any]], bool],
    timeout: float = 5,
) -> dict[str, Any]:
    """Poll the public artwork API until the expected snapshot is visible."""
    deadline = time.monotonic() + timeout
    latest: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get("/api/art")
        assert response.status_code == 200
        latest = response.json()
        if predicate(latest):
            return latest
        time.sleep(BETWEEN_LOOKS)
    raise AssertionError(f"Artwork snapshot did not reach expected state: {latest}")


def wait_for_scan_status(
    client: TestClient,
    predicate: Callable[[dict[str, Any]], bool],
    timeout: float = 5,
) -> dict[str, Any]:
    """Poll public scan status until the expected state is visible."""
    deadline = time.monotonic() + timeout
    latest: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get("/api/scan/status")
        assert response.status_code == 200
        latest = response.json()
        if predicate(latest):
            return latest
        time.sleep(BETWEEN_LOOKS)
    raise AssertionError(f"Scan status did not reach expected state: {latest}")


def wait_for_initial_scan(client: TestClient) -> None:
    """Wait for the startup scan through the public status endpoint."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        response = client.get("/api/scan/status")
        assert response.status_code == 200
        status = response.json()
        if status["status"] == "completed":
            return
        if status["status"] == "failed":
            pytest.fail(f"Initial scan failed: {status['error']}")
        time.sleep(BETWEEN_LOOKS)
    pytest.fail("Initial scan did not complete")
