"""Browser test helpers for a picture to add that the browser keeps for later."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from playwright.sync_api import Page, expect

from pages.adding import (
    Shown,
    add,
    go_on_question,
    hung,
    picture,
)
from pages.wall import wait_for_artwork
from support.waiting import next_frames, wait_until

KEY = "artwall-picture-to-add"


def kept(page: Shown) -> Any:
    """Return what the browser keeps of a picture to add."""
    return json.loads(page.evaluate(f"localStorage.getItem('{KEY}')") or "null")


def change_kept(page: Page, **changes: Any) -> None:
    """Change what is kept, as if time went by or another Artwall wrote it."""
    value = json.dumps({**kept(page), **changes})
    page.evaluate("([key, value]) => localStorage.setItem(key, value)", [KEY, value])


def wait_until_kept(
    page: Page, holds_it: Callable[[Any], bool] = bool, shown: Shown | None = None
) -> None:
    """Wait until the browser keeps the picture as it is now. Behind Home Assistant,
    what is shown is a frame in the page."""
    where = shown or page
    wait_until(page, lambda: kept(where) and holds_it(kept(where)), "it to be kept")


def place_of(page: Page) -> str:
    """Return where the picture is behind the Frame, and how large."""
    place: str = hung(page).evaluate(
        "(image) => [image.style.width, image.style.height, image.style.transform]"
        ".join(' ')"
    )
    return place


def titled(title: str) -> Callable[[Any], bool]:
    """Return what tells whether this title is kept."""
    return lambda one: one["form"]["draft"]["title"] == title


def go_away(page: Page) -> None:
    """Come back to the wall in a page that knows nothing any more."""
    page.once("dialog", lambda one: one.accept())
    # Somewhere else first, because the wall is only another address of this page.
    page.goto("about:blank")
    page.goto("/", wait_until="domcontentloaded")
    wait_for_artwork(page)


def expect_nothing_offered(page: Page) -> None:
    """Expect the plus to open the choice of a file, as if nothing was before."""
    wait_until(page, lambda: kept(page) is None, "nothing to be kept")
    add(page, picture(400, 300, name="Next.png"))
    next_frames(page)
    expect(go_on_question(page)).to_have_count(0)
