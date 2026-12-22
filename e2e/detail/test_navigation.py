"""Browser coverage for moving between artworks on the detail page."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Browser, Locator, Page, Route, expect

from pages.detail import opened_artwork
from pages.wall import artwork_link, wait_for_titles
from support.addresses import plain
from support.files import make_image
from support.numbered_walls import numbered_wall, piece_id, wait_for_detail
from support.waiting import wait_until

DESKTOP = {"width": 1440, "height": 900}
TABLET = {"width": 820, "height": 1180}
PHONE = {"width": 390, "height": 844}
SMALL_PHONE = {"width": 360, "height": 640}


def move_button(page: Page, side: str) -> Locator:
    """Return a ledge button, with "Previous" or "Next" as its side."""
    return page.get_by_role("button", name=f"{side} artwork")


def open_piece(page: Page, number: int) -> None:
    """Open a numbered artwork from the wall."""
    artwork_link(page, f"Piece {number:03d}").click()
    wait_for_detail(page, f"Piece {number:03d}")


def swipe(page: Page, start: tuple[int, int], end: tuple[int, int]) -> None:
    """Drag one finger over the screen."""
    session = page.context.new_cdp_session(page)
    for kind, points in (
        ("touchStart", [start]),
        ("touchMove", [end]),
        ("touchEnd", []),
    ):
        session.send(
            "Input.dispatchTouchEvent",
            {"type": kind, "touchPoints": [{"x": x, "y": y} for x, y in points]},
        )


def test_next_goes_on_through_every_batch(browser: Browser, tmp_path: Path) -> None:
    """Moving follows the Active result set, not only the loaded part of it."""
    with numbered_wall(browser, tmp_path, 120) as page:
        page.get_by_role("searchbox", name="Search artwork").fill("piece_0")
        page.wait_for_url("**/?q=piece_0")
        open_piece(page, 0)
        place = page.locator(".detail-position")
        expect(place).to_have_text("1 of 100")
        expect(move_button(page, "Previous")).to_be_disabled()
        entries = page.evaluate("history.length")

        for number in range(1, 100):
            move_button(page, "Next").click()
            wait_for_detail(page, f"Piece {number:03d}")
        expect(place).to_have_text("100 of 100")
        expect(move_button(page, "Next")).to_be_disabled()
        expect(move_button(page, "Next")).to_be_focused()
        page.keyboard.press("Enter")
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 099")

        move_button(page, "Previous").click()
        wait_for_detail(page, "Piece 098")
        assert page.evaluate("history.length") == entries


def test_arrow_keys_move_and_the_new_artwork_is_announced(
    browser: Browser, tmp_path: Path
) -> None:
    """Moving keeps the focus on its button and tells what hangs there now."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP) as page:
        open_piece(page, 3)
        status = page.get_by_role("main").get_by_role("status").first
        assert status.inner_text() == ""

        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 004")
        expect(status).to_have_text("Piece 004, artist unknown, 5 of 12")
        page.keyboard.press("Control+ArrowRight")
        page.keyboard.press("ArrowLeft")
        wait_for_detail(page, "Piece 003")

        move_button(page, "Next").focus()
        page.keyboard.press("Enter")
        wait_for_detail(page, "Piece 004")
        expect(move_button(page, "Next")).to_be_focused()

        page.evaluate(
            "document.querySelector('main').append(document.createElement('input'))"
        )
        page.locator("main > input").focus()
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Escape")
        wait_for_detail(page, "Piece 004")
        page.locator("main > input").blur()
        page.keyboard.press("Escape")
        artwork_link(page, "Piece 003").wait_for()


def test_next_artwork_shows_before_anything_else_arrives(
    browser: Browser, tmp_path: Path
) -> None:
    """The title and the thumbnail are there without waiting for the server."""
    with numbered_wall(browser, tmp_path, 12, viewport=PHONE) as page:
        open_piece(page, 0)
        page.reload()

        def loaded() -> str:
            names = "performance.getEntriesByType('resource').map(({name}) => name)"
            return plain(" ".join(page.evaluate(names)))

        around = [piece_id(tmp_path, number) for number in range(3)]
        wait_until(page, lambda: all(name in loaded() for name in around), "pictures")
        page.route("**/api/**", lambda route: None)
        move_button(page, "Next").click()
        wait_for_detail(page, "Piece 001")
        page.wait_for_function(
            "() => document.querySelector('.picture-preview')?.naturalWidth > 0"
        )


@pytest.mark.parametrize("viewport", [TABLET, PHONE, SMALL_PHONE])
def test_touch_screens_move_from_the_ledge_and_by_swiping(
    browser: Browser, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """The ledge has room for all its controls, and the artwork can be swiped."""
    with numbered_wall(
        browser, tmp_path, 12, viewport=viewport, has_touch=True
    ) as page:
        open_piece(page, 3)
        ledge = page.get_by_role("banner")
        controls = [
            ledge.get_by_role("link", name="Back to wall"),
            move_button(page, "Previous"),
            move_button(page, "Next"),
            ledge.get_by_role("button", name="Favorite"),
        ]
        boxes = [control.bounding_box() for control in controls]
        for box in boxes:
            assert box is not None
            assert box["width"] >= 44 and box["height"] >= 44
            assert box["x"] >= 0 and box["x"] + box["width"] <= viewport["width"]
        used = sum(box["width"] for box in boxes if box)
        assert viewport["width"] - used >= 120  # Room to send from here.
        assert page.get_by_role("link", name="Next:").count() == 0

        page.mouse.wheel(0, 200)
        move_button(page, "Next").tap()
        wait_for_detail(page, "Piece 004")
        page.wait_for_function("window.scrollY === 0")

        picture = page.locator(".detail-picture").bounding_box()
        assert picture is not None
        y = int(picture["y"] + picture["height"] / 2)
        middle = viewport["width"] // 2
        swipe(page, (middle + 60, y), (middle - 60, y + 10))
        wait_for_detail(page, "Piece 005")
        swipe(page, (middle - 60, y), (middle + 60, y))
        wait_for_detail(page, "Piece 004")
        # Scrolling, a small slip, and the browser's own edge gesture are no swipe.
        swipe(page, (middle + 40, y), (middle - 40, y - 90))
        swipe(page, (middle + 20, y), (middle - 20, y))
        swipe(page, (4, y), (200, y))
        wait_for_detail(page, "Piece 004")

        # The label, below the artwork here, is as much a part of the wall.
        label = page.locator(".detail-label").bounding_box()
        assert label is not None
        y = int(label["y"] + 30)
        swipe(page, (middle + 60, y), (middle - 60, y))
        wait_for_detail(page, "Piece 005")


def test_artwork_outside_the_filters_is_shown_alone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """An address may name an artwork that its filters leave out."""
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        page.goto(f"{urlsplit(page.url).path}?q=blue")
        wait_for_detail(page, "Sunset One")
        page.locator(".detail-picture[data-picture='loaded']").wait_for()
        assert page.get_by_role("navigation").count() == 0
        assert page.locator(".detail-neighbor").count() == 0
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Sunset One")
        page.get_by_role("link", name="Back to wall").click()
        wait_for_titles(page, ["Blue Ray"])
        assert parse_qs(urlsplit(page.url).query) == {"q": ["blue"]}


def test_failed_neighbors_can_be_retried(browser: Browser, tmp_path: Path) -> None:
    """The detail page explains why it cannot go on, and recovers."""
    with numbered_wall(browser, tmp_path, 120) as page:
        page.evaluate("document.querySelector('.wall-scroller').scrollLeft = 1")
        page.route("**/api/art?*", lambda route: route.abort())
        open_piece(page, 1)
        for number in range(2, 48):
            page.keyboard.press("ArrowRight")
            wait_for_detail(page, f"Piece {number:03d}")
        notice = page.get_by_role("alert")
        expect(notice).to_contain_text("More artwork could not be loaded.")
        page.unroute("**/api/art?*")
        notice.get_by_role("button", name="Try again").click()
        expect(notice).to_have_count(0)
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 048")


def test_position_follows_a_rescan_while_open(browser: Browser, tmp_path: Path) -> None:
    """New artwork before the open one changes its position and neighbor."""
    with numbered_wall(browser, tmp_path, 120, viewport=DESKTOP) as page:
        open_piece(page, 0)
        expect(page.locator(".detail-position")).to_have_text("1 of 120")
        for index in range(60):
            make_image(tmp_path / "art" / f"A_{index:02d}.png", (index, 1, 2))
        expect(page.locator(".detail-position")).to_have_text("61 of 180")
        page.get_by_role("link", name="Previous: A 59").wait_for()
        page.keyboard.press("ArrowLeft")
        wait_for_detail(page, "A 59")


def test_next_waits_for_a_batch_that_is_loading(
    browser: Browser, tmp_path: Path
) -> None:
    """Pressing Next once is enough when the next artwork is on its way."""
    with numbered_wall(browser, tmp_path, 120) as page:
        held: list[Route] = []
        page.route("**/api/art?*", held.append)
        open_piece(page, 1)
        for number in range(2, 48):
            page.keyboard.press("ArrowRight")
            wait_for_detail(page, f"Piece {number:03d}")
        move_button(page, "Next").click()
        page.unroute("**/api/art?*")
        wait_for_detail(page, "Piece 048")


def test_moving_on_during_a_rescan_keeps_the_way(
    browser: Browser, tmp_path: Path
) -> None:
    """An artwork far from what a rescan loads again still has its neighbors."""
    with numbered_wall(browser, tmp_path, 240) as page:
        page.keyboard.press("End")
        artwork_link(page, "Piece 239").wait_for()
        page.evaluate("document.querySelector('.wall-scroller').scrollLeft = 0")
        open_piece(page, 0)
        for number in range(1, 150):
            page.keyboard.press("ArrowRight")
            wait_for_detail(page, f"Piece {number:03d}")
        held: list[Route] = []
        page.route("**/api/art?*", held.append)
        for index in range(60):
            make_image(tmp_path / "art" / f"A_{index:02d}.png", (index, 1, 2))
        wait_until(page, lambda: bool(held), "the next batch")
        for number in range(148, 20, -1):
            page.keyboard.press("ArrowLeft")
            wait_for_detail(page, f"Piece {number:03d}")
        page.unroute("**/api/art?*")
        expect(page.locator(".detail-position")).to_have_text("82 of 300")
        page.keyboard.press("ArrowLeft")
        wait_for_detail(page, "Piece 020")
