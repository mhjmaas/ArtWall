"""Browser coverage for saving one work after another on a filtered wall."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from pages.edit_form import box, button, open_form, text
from pages.wall import artwork_link, wait_for_titles
from support.numbered_walls import numbered_wall, wait_for_detail

DESKTOP = {"width": 1440, "height": 900}


def move_button(page: Page, side: str) -> Locator:
    """Return a ledge button, with "Previous" or "Next" as its side."""
    return page.get_by_role("button", name=f"{side} artwork")


def retitle(page: Page, number: int) -> str:
    """Saving a work checks it, which takes it out of "Not curated"."""
    title = f"Seen {number:03d}"
    text(page, "Title").fill(title)
    return title


def give_artist(page: Page, number: int) -> str:
    box(page, "Artist").fill("Ada Painter")
    return f"Piece {number:03d}"


def save(page: Page, change: Callable[[Page, int], str], number: int) -> None:
    """Change and save the details of the open work, which then leaves the wall."""
    open_form(page, "Add details")
    title = change(page, number)
    button(page, "Save details").click()
    expect(page.get_by_text("Details saved.")).to_be_visible()
    wait_for_detail(page, title)


@pytest.mark.parametrize(
    ("address", "change"),
    [("/?status=not-curated", retitle), ("/?artist=Artist+unknown", give_artist)],
)
def test_previous_and_next_go_on_from_where_a_saved_work_was(
    browser: Browser,
    tmp_path: Path,
    address: str,
    change: Callable[[Page, int], str],
) -> None:
    with numbered_wall(browser, tmp_path, 5, viewport=DESKTOP) as page:
        page.goto(address)
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")

        save(page, change, 1)
        place = page.locator(".detail-position")
        expect(place).to_have_text("No longer among 4 works")
        move_button(page, "Next").click()
        wait_for_detail(page, "Piece 002")
        save(page, change, 2)
        move_button(page, "Previous").click()
        wait_for_detail(page, "Piece 000")
        move_button(page, "Next").click()
        wait_for_detail(page, "Piece 003")
        expect(place).to_have_text("2 of 3")

        page.goto(address)
        wait_for_titles(page, ["Piece 000", "Piece 003", "Piece 004"])
        artwork_link(page, "Piece 004").click()
        wait_for_detail(page, "Piece 004")
        save(page, change, 4)
        expect(move_button(page, "Next")).to_be_disabled()
        move_button(page, "Previous").click()
        wait_for_detail(page, "Piece 003")
