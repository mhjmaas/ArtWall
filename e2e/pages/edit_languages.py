"""Browser test helpers for a work with texts in English and in Dutch, and its form."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, expect

from pages.detail import opened_artwork
from pages.edit_form import any_form, button

IN_ENGLISH = {"title": "The Sunset", "description": "A red sky.", "language": "en"}
IN_DUTCH = "De zonsondergang"


@contextmanager
def opened_work(
    browser: Browser, art_root: Path, tmp_path: Path, *edits: dict[str, Any]
) -> Iterator[tuple[Page, str]]:
    """Open Sunset One after these edits, with its address in the API."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        works = page.request.get("/api/art").json()["items"]
        [id] = [one["id"] for one in works if one["title"] == "Sunset One"]
        address = f"/api/art/{id}"
        for edit in edits:
            assert page.request.patch(address, data=edit).ok
        yield page, address


def title(page: Page) -> str:
    """Return the title that the label shows, once the form is closed."""
    expect(any_form(page)).to_have_count(0)
    return page.get_by_role("heading", level=1).inner_text()


def edit(page: Page, name: str = "Bewerken") -> None:
    page.reload(wait_until="domcontentloaded")
    button(page, name).click()
