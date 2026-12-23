"""Asking the API about Frames, as the interface does."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from httpx import Response

from support.fake_frame import FakeFrame


def connect(client: TestClient, tv: FakeFrame, name: str | None = None) -> str:
    """Connect a TV, and return the ID of the Frame."""
    response = client.post("/api/frames", json={"address": tv.address})
    assert response.status_code == 200, response.text
    frame_id: str = response.json()["connected"]
    if name:
        renamed = client.put(f"/api/frames/{frame_id}/name", json={"name": name})
        assert renamed.status_code == 200, renamed.text
    return frame_id


def household(client: TestClient) -> dict[str, Any]:
    """Return what the interface shows of the Frames."""
    response = client.get("/api/frames")
    assert response.status_code == 200, response.text
    told: dict[str, Any] = response.json()
    return told


def frame_of(client: TestClient, frame_id: str) -> dict[str, Any]:
    """Return one Frame as the interface shows it."""
    (frame,) = [one for one in household(client)["frames"] if one["id"] == frame_id]
    return frame


def checked(client: TestClient, frame_id: str, by_user: bool = False) -> dict[str, Any]:
    """Have a Frame checked, and return it."""
    response = client.post(f"/api/frames/{frame_id}/check", params={"by_user": by_user})
    assert response.status_code == 200, response.text
    return frame_of(client, frame_id)


def checked_after_tidying(
    client: TestClient, tv: FakeFrame, frame_id: str
) -> dict[str, Any]:
    """Have a Frame checked after a send or another number of works to keep, and
    return it.

    Artwall then tidies up the TV without anyone waiting for it, and a check leaves a
    Frame alone meanwhile. Only a check that asks the TV looks at what it is.
    """
    looks = tv.looks

    def asked() -> bool:
        checked(client, frame_id)
        return tv.looks > looks

    wait_until(asked, "a check that asks the TV")
    return frame_of(client, frame_id)


def works(client: TestClient) -> list[dict[str, Any]]:
    """Return the works on the wall."""
    items: list[dict[str, Any]] = client.get("/api/art").json()["items"]
    return items


def send(
    client: TestClient, frame_id: str, artwork_id: str, mat: str | None = None
) -> Response:
    """Send an artwork with a mat such as shadowbox_polar."""
    type_, _, color = (mat or "").partition("_")
    return client.post(
        f"/api/art/{artwork_id}/send",
        json={
            "frame": frame_id,
            "mat": {"type": type_, "color": color} if mat else None,
        },
    )


def problem_of(response: Response) -> str:
    """Return the kind of problem that a Frame had."""
    assert response.status_code == 502, response.text
    detail = response.json()["detail"]
    assert detail["title"]
    kind: str = detail["kind"]
    return kind


def wait_until(done: Callable[[], bool], what: str, timeout: float = 5) -> None:
    """Wait for what happens on the TV after the answer."""
    deadline = time.monotonic() + timeout
    while not done():
        assert time.monotonic() < deadline, f"Expected {what}"
        time.sleep(0.02)
