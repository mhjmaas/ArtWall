"""Browser test helpers for a picture to add that Artwall had before."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import FilePayload, Locator, Page

from artwall.core.addresses import to_address
from pages.adding import file

DAWN = "Albums/Dawn.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"
ON_THE_WALL = "This picture is on your wall already"
MISSING = "Artwall knows this picture"


def work_at(page: Page, path: str) -> dict[str, Any]:
    """Return the work that hangs at a path."""
    items = page.request.get("/api/art").json()["items"]
    [found] = [one for one in items if one["relative_path"] == path]
    work: dict[str, Any] = found
    return work


def describe(page: Page, path: str, **details: Any) -> None:
    """Fill in details of a work, as its edit form does."""
    address = f"/api/art/{to_address(work_at(page, path)['id'])}"
    assert page.request.patch(address, data=details).ok


def same_file(art_root: Path, path: str, name: str = "Other.png") -> FilePayload:
    """Return the very same file under another name, to choose."""
    return file((art_root / path).read_bytes(), name)


def lose(page: Page, art_root: Path, path: str) -> FilePayload:
    """Have a work go missing, and return its file to choose."""
    chosen = same_file(art_root, path)
    (art_root / path).unlink()
    assert page.request.post("/api/rescan").ok
    return chosen


def missing_works(page: Page) -> int:
    """Return how many works are missing now."""
    count: int = page.request.get("/api/scan/status").json()["missing"]
    return count


def known_note(page: Page) -> Locator:
    """Return what the page says about a picture that it had before, in any language."""
    return page.locator(".known-note")


def note(page: Page, words: str) -> Locator:
    """Return what the page says about a picture that it had before. It is a status, so
    that a screen reader reads it out."""
    return page.get_by_role("status").filter(has_text=words)
