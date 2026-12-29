"""Browser test helpers for the line below the artist, which asks whether another name is
of the same artist."""

from __future__ import annotations

from typing import Any

from playwright.sync_api import Locator, Page, expect

from artwall.core.addresses import to_address
from pages.edit_form import box, button

DAWN, SUNSET, BLUE_RAY = "Dawn", "Sunset One", "Blue Ray"
QUESTION = "**/api/artists/same*"

CANNOT_BE_UNDONE = "This cannot be undone after saving."


def line(page: Page) -> Locator:
    """Return the line, with its button. It is a status, so that a screen reader reads it
    out, and there also when it says nothing."""
    return page.locator(".same-artist[role=status]")


def expect_line(page: Page, words: str, action: str) -> None:
    """Wait until the line says this, with this button after it."""
    expect(line(page)).to_have_text(f"{words}{action}")
    expect(button(page, action)).to_be_visible()


def type_artist(page: Page, name: str, field: str = "Artist") -> None:
    """Type another name, and leave the field."""
    box(page, field).fill(name)
    box(page, field).press("Tab")


def give_artists(page: Page, **artists: str) -> None:
    """Give works another artist through the API, as somebody else could, by their titles
    without spaces."""
    for title, artist in artists.items():
        work = work_called(page, title)
        address = f"/api/art/{to_address(work['id'])}"
        assert page.request.patch(address, data={"artist": artist}).ok


def work_called(page: Page, title: str) -> dict[str, Any]:
    """Return a work by its title, also without the spaces."""
    works = page.request.get("/api/art").json()["items"]
    [found] = [
        one for one in works if one["title"].replace(" ", "") == title.replace(" ", "")
    ]
    work: dict[str, Any] = found
    return work


def artists_of(page: Page) -> dict[str, str | None]:
    """Return the artist of every work, by its title."""
    works = page.request.get("/api/art").json()["items"]
    return {one["title"]: one["artist"] for one in works}


def call_in_dutch(page: Page, title: str, name: str) -> None:
    """Give the artist of a work a name in Dutch, which counts for all of their works."""
    work = work_called(page, title)["id"]
    typed = {"work": work, "name": name, "language": "nl"}
    question = page.request.get("/api/artists/same", params=typed).json()["question"]
    answer = {part: one for part, one in question.items() if part != "other_works"}
    details = {"artist": name, "same_artist": answer, "language": "nl"}
    assert page.request.patch(f"/api/art/{to_address(work)}", data=details).ok


def artist_field(page: Page) -> Locator:
    """Return the field of the artist, in any language."""
    return page.locator(".edit-row-artist input").first


def line_button(page: Page) -> Locator:
    """Return the button of the line, in any language."""
    return line(page).get_by_role("button")
