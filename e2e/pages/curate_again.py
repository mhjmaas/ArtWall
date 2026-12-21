"""Browser test helpers for curating a selection or everything again."""

from __future__ import annotations

from typing import Any

from playwright.sync_api import Locator, Page


def panel(page: Page) -> Locator:
    """Return the panel that asks what the Curator is to look at."""
    return page.get_by_role("dialog", name="Curate works")


def waiting(page: Page) -> int:
    """Return how many works wait in the Curator's queue."""
    status: dict[str, Any] = page.request.get("/api/curator/queue").json()
    return int(status["counts"]["waiting"])


def check(page: Page, artwork_title: str) -> None:
    """Fill in a title for the work with this title, as a user, which checks it."""
    items = page.request.get("/api/art", params={"limit": 100}).json()["items"]
    [artwork_id] = [item["id"] for item in items if item["title"] == artwork_title]
    edited = page.request.patch(
        f"/api/art/{artwork_id}", data={"title": f"{artwork_title}, checked"}
    )
    assert edited.ok, edited.text()
