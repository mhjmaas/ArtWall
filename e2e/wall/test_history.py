"""Browser coverage for addresses, the browser's history, and the wall's anchor."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.filter_drawer import collection, open_filters
from pages.filter_drawer import folder as folder_option
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from support.files import make_image
from support.numbered_walls import numbered_wall, wait_for_detail
from support.server import running_server

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}

FIRST_VISIBLE = """() => {
    const link = [...document.querySelectorAll('#wall [data-artwork-id]')].find((link) => {
        const box = link.getBoundingClientRect();
        return box.left + box.width / 2 >= 0;
    });
    const box = link.getBoundingClientRect();
    return [link.ariaLabel.split(',')[0], box.left / box.width];
}"""


def scroll_to(page: Page, x: int) -> list[Any]:
    """Scroll the wall and return its first visible artwork and the offset in it."""
    page.evaluate(f"document.querySelector('.wall-scroller').scrollLeft = {x}")
    page.wait_for_function(
        """() => [...document.querySelectorAll('[data-empty-place]')].every((place) =>
            place.getBoundingClientRect().left > window.innerWidth)"""
    )
    # The address is written once the wall rests.
    page.wait_for_function("history.state?.anchor?.position > 0")
    first: list[Any] = page.evaluate(FIRST_VISIBLE)
    return first


def expect_anchor(page: Page, anchor: list[Any]) -> None:
    """Wait until an artwork is as far across the screen's left edge as before."""
    page.wait_for_function(
        """([title, share]) => {
            const link = [...document.querySelectorAll('#wall [data-artwork-id]')]
                .find((link) => link.ariaLabel.startsWith(`${title},`));
            const box = link?.getBoundingClientRect();
            return box && Math.abs(box.left / box.width - share) < 0.01;
        }""",
        arg=anchor,
    )


def test_address_carries_the_search_and_every_filter(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A reload or a shared link reconstructs the same Active result set."""
    folder = "Odd & even #1? 100%"
    for name in ("Blue+sea, 50%", "Blue hill", "Red"):
        make_image(art_root / folder / f"{name}.png", (len(name), 3, 4))
        (art_root / folder / f"{name}.json").write_text(
            '{"collections": ["Sea: calm & wide"]}', encoding="utf-8"
        )
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        entries = page.evaluate("history.length")
        open_filters(page)
        folder_option(page, folder).check()
        collection(page, "Sea: calm & wide").check()
        page.get_by_role("searchbox", name="Search artwork").press_sequentially("blue")
        titles = ["Blue hill", "Blue+sea, 50%"]
        wait_for_titles(page, titles)
        page.wait_for_url("**/?q=blue*")
        assert page.evaluate("history.length") == entries
        filters = {
            "q": ["blue"],
            "folder": [folder],
            "collection": ["sidecar:Sea: calm & wide"],
        }
        assert parse_qs(urlsplit(page.url).query) == filters

        page.reload()
        wait_for_titles(page, titles)
        searchbox = page.get_by_role("searchbox", name="Search artwork")
        expect(searchbox).to_have_value("blue")
        page.get_by_role("button", name="Filters, 2 on").wait_for()

        artwork_link(page, "Blue+sea, 50%").click()
        wait_for_detail(page, "Blue+sea, 50%")
        assert parse_qs(urlsplit(page.url).query) == filters
        shared = browser.new_page(viewport=DESKTOP)
        shared.goto(page.url)
        wait_for_detail(shared, "Blue+sea, 50%")
        expect(shared.locator(".detail-position")).to_have_text(
            "Sea: calm & wide, 2 of 2"
        )
        shared.get_by_role("link", name="Previous: Blue hill").wait_for()
        shared.get_by_role("link", name="Back to wall").click()
        wait_for_titles(shared, titles)
        assert parse_qs(urlsplit(shared.url).query) == filters


def test_address_leaves_out_what_makes_no_sense(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A mistyped filter does not take the wall down."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.goto("/?q=blue&collection=nowhere:X&collection=Y&folder=&favorite=maybe")
        wait_for_titles(page, ["Blue Ray"])


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE])
def test_leaving_an_artwork_restores_the_wall(
    browser: Browser, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """Back, Wall, and Escape return to the same offset after Previous and Next,
    when they end on an artwork that is still in view there."""
    with numbered_wall(browser, tmp_path, 200, viewport=viewport) as page:
        first = scroll_to(page, 2600)
        opened = first[0]
        after = f"Piece {int(opened.split()[1]) + 3:03d}"
        entries = page.evaluate("history.length")

        for leave in (
            page.go_back,
            lambda: page.get_by_role("link", name="Back to wall").click(),
            lambda: page.keyboard.press("Escape"),
        ):
            # Not with the keyboard, which would first bring all of it into view.
            artwork_link(page, opened).dispatch_event("click")
            wait_for_detail(page, opened)
            assert page.evaluate("history.length") == entries + 1
            for _ in range(3):
                page.keyboard.press("ArrowRight")
            wait_for_detail(page, after)
            for _ in range(3):
                page.keyboard.press("ArrowLeft")
            wait_for_detail(page, opened)
            leave()
            expect_anchor(page, first)

        page.go_forward()
        wait_for_detail(page, opened)
        page.reload()
        wait_for_detail(page, opened)
        page.go_back()
        expect_anchor(page, first)
        page.reload()
        expect_anchor(page, first)


def test_wall_opens_at_an_artwork_that_was_opened_directly(
    browser: Browser, tmp_path: Path
) -> None:
    """The artwork hangs in view, and Back returns to its detail page."""
    with numbered_wall(browser, tmp_path, 200) as page:
        artwork = page.request.get("/api/art?offset=150&limit=1").json()["items"][0]
        page.goto(f"/artwork/{quote(artwork['id'], safe='')}")
        wait_for_detail(page, "Piece 150")
        page.get_by_role("link", name="Back to wall").click()
        link = artwork_link(page, "Piece 150")
        expect(link).to_be_in_viewport(ratio=1)
        assert urlsplit(page.url).path == "/"
        page.go_back()
        wait_for_detail(page, "Piece 150")


def test_wall_finds_a_directly_opened_artwork_after_a_failure(
    browser: Browser, tmp_path: Path
) -> None:
    """Trying again leads to the artwork, and not to the start of the wall."""
    with numbered_wall(browser, tmp_path, 200) as page:
        artwork = page.request.get("/api/art?offset=150&limit=1").json()["items"][0]
        page.route("**/api/art?*", lambda route: route.abort())
        page.route("**/api/art/position?*", lambda route: route.abort())
        page.goto(f"/artwork/{quote(artwork['id'], safe='')}")
        wait_for_detail(page, "Piece 150")
        page.get_by_role("alert").get_by_text("could not be loaded").wait_for()
        page.keyboard.press("Escape")
        page.get_by_role("heading", name="The wall could not be loaded").wait_for()
        page.unroute("**/api/art?*")
        page.unroute("**/api/art/position?*")
        page.get_by_role("button", name="Try again").click()
        expect(artwork_link(page, "Piece 150")).to_be_in_viewport(ratio=1)


def test_anchor_stays_with_its_artwork_through_a_rescan(
    browser: Browser, tmp_path: Path
) -> None:
    """New artwork before the anchor shifts positions, not what is in view."""
    with numbered_wall(browser, tmp_path, 200) as page:
        first = scroll_to(page, 2600)
        for index in range(70):
            make_image(tmp_path / "art" / f"A_{index:02d}.png", (index, 1, 2))
        page.get_by_placeholder("Search 270 works").wait_for()
        expect_anchor(page, first)

        # The same number of artworks, with other positions.
        (tmp_path / "art" / "Piece_199.png").unlink()
        make_image(tmp_path / "art" / "A_70.png", (70, 1, 2))
        with page.expect_response("**/api/art?*offset=*"):
            pass
        expect_anchor(page, first)

        artwork_link(page, first[0]).dispatch_event("click")
        wait_for_detail(page, first[0])
        for index in range(50):
            make_image(tmp_path / "art" / f"B_{index:02d}.png", (index, 5, 2))
        place = page.locator(".detail-position")
        expect(place).to_contain_text("of 320")
        page.go_back()
        expect_anchor(page, first)


def test_wall_keeps_its_place_when_the_anchor_is_gone(
    browser: Browser, tmp_path: Path
) -> None:
    """The artworks after a deleted one move into its place."""
    with numbered_wall(browser, tmp_path, 200) as page:
        title, _ = scroll_to(page, 2600)
        number = int(title.split()[1])
        artwork_link(page, f"Piece {number + 1:03d}").dispatch_event("click")
        wait_for_detail(page, f"Piece {number + 1:03d}")
        (tmp_path / "art" / f"Piece_{number:03d}.png").unlink()
        expect(page.locator(".detail-position")).to_have_text(f"{number + 1} of 199")
        page.go_back()
        wait_for_artwork(page)
        page.wait_for_function(
            f"(title) => ({FIRST_VISIBLE})()[0] === title",
            arg=f"Piece {number + 1:03d}",
        )


def test_history_restores_the_filters_of_each_artwork(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Back to an artwork brings back the result set it was opened from."""
    (art_root / "Albums" / "Dawn.json").write_text(
        '{"collections": ["Seas"]}', encoding="utf-8"
    )
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.goto("/", wait_until="domcontentloaded")
        artwork_link(page, "Dawn").click()
        page.get_by_role("button", name="Seas").click()
        wait_for_titles(page, ["Dawn"])
        page.go_back()
        wait_for_detail(page, "Dawn")
        expect(page.locator(".detail-position")).to_have_text("1 of 3")
        page.go_back()
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        page.go_forward()
        page.go_forward()
        wait_for_titles(page, ["Dawn"])
