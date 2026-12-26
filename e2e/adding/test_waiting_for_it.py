"""Adding a picture that is still on its way to the server: how far it is, and going on
with the form meanwhile."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    add_button,
    details,
    fill_in,
    picture,
    received,
    sending_bar,
    wall_to_add_to,
)
from pages.connection import keep_editing, progress, slowly
from pages.controls import kind_field
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.waiting import wait_until

LARGE = picture(1500, 1000, "BMP", "Harbor.bmp")  # 4.5 MB
SLOW = 400_000


def fill_in_quietly(page: Page) -> None:
    """Fill in all that adding needs, while nothing tells that the picture is sent."""
    fill_in(page)
    expect(sending_bar(page)).to_have_count(0)
    expect(page.get_by_text("Sending your picture")).to_have_count(0)


@pytest.mark.parametrize("window", [DESKTOP, TABLET, PHONE])
def test_it_tells_how_far_it_is_and_hangs_by_itself(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int]
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        with slowly(page, SLOW):
            add(page, LARGE)
            page.set_viewport_size(window)
            fill_in_quietly(page)
            add_button(page).click()
            some = re.compile(r"^Sending your picture, [2-9]\d%$")
            expect(progress(page)).to_have_text(some)
            expect(progress(page)).to_be_in_viewport(ratio=1)
            expect(sending_bar(page)).to_have_attribute(
                "aria-valuenow", re.compile(r"^[2-9]\d$")
            )
            expect(keep_editing(page)).to_have_text("Keep editing")
            expect(add_button(page)).to_have_text("Saving…")
            expect(kind_field(page).get_by_role("button").first).to_be_disabled()
            keep_editing(page).focus()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
        assert (art_root / "Albums/Harbor.bmp").read_bytes() == LARGE["buffer"]


def test_the_form_can_go_on_while_it_is_sent(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data = tmp_path / "data"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        with slowly(page, SLOW):
            add(page, LARGE)
            fill_in_quietly(page)
            add_button(page).click()
            keep_editing(page).click()
            expect(keep_editing(page)).to_have_count(0)
            expect(progress(page)).to_be_empty()
            expect(add_button(page)).to_have_text("Add picture")
            expect(add_button(page)).to_be_focused()
            page.get_by_label("Title").fill("Boats")
            assert received(data) == []
        wait_until(page, lambda: len(received(data)) == 1, "the picture to arrive")
        # Long enough for a save that nobody asked for any more.
        page.wait_for_timeout(300)
        expect(details(page)).to_be_visible()
        assert not (art_root / "Albums/Harbor.bmp").exists()
        add_button(page).click()
        expect(page.get_by_role("heading", level=1, name="Boats")).to_be_visible()


def test_going_on_twice_saves_it_once(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    saves: list[str] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.on("request", lambda one: saves.append(one.url))
        with slowly(page, SLOW):
            add(page, LARGE)
            fill_in_quietly(page)
            for _ in range(3):
                add_button(page).click()
                keep_editing(page).click()
            add_button(page).click()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
        assert len([url for url in saves if url.endswith("/save")]) == 1


def test_a_small_phone_has_room_for_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        with slowly(page, SLOW):
            add(page, LARGE)
            page.set_viewport_size({"width": 320, "height": 568})
            fill_in_quietly(page)
            add_button(page).click()
            expect(keep_editing(page)).to_have_text("Edit")
            for part in (keep_editing(page), progress(page), add_button(page)):
                expect(part).to_be_in_viewport(ratio=1)
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
