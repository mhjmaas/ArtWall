"""Browser coverage for catalog snapshots that arrive while the app is open."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from pages.wall_menu import menu, menu_button, open_menu
from support.files import make_image
from support.folder_walls import DESKTOP, PHONE
from support.numbered_walls import numbered_wall, wait_for_detail
from support.server import running_server
from support.waiting import handled, next_frames

GONE = "no longer in your art folder"
UNMATCHED = "no longer matches the search and filters"


def picture(tmp_path: Path, number: int) -> Path:
    """Return the file of a numbered artwork."""
    return tmp_path / "art" / f"Piece_{number:03d}.png"


def open_address(page: Page, title: str, search: str) -> None:
    """Open an artwork by its address, among what a search finds."""
    artwork = page.request.get("/api/art", params={"q": title}).json()["items"][0]
    page.goto(f"/artwork/{artwork['id']}?q={search}", wait_until="domcontentloaded")
    wait_for_detail(page, title)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_deleted_artwork_closes_with_a_notice(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """The wall is back where it was, and a label tells why for a while."""
    with numbered_wall(browser, tmp_path, 60, viewport=screen) as page:
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")
        page.clock.install()
        picture(tmp_path, 1).unlink()

        notice = page.locator(".wall-notice")
        expect(notice).to_contain_text(GONE)
        expect(artwork_link(page, "Piece 002")).to_be_in_viewport()
        expect(artwork_link(page, "Piece 001")).to_have_count(0)
        assert page.url.endswith("/")
        # It is in nobody's way.
        page.clock.run_for(13_000)
        expect(notice).to_have_count(0)


def test_artwork_opened_by_its_address_closes_at_its_place(
    browser: Browser, tmp_path: Path
) -> None:
    """Without a wall to go back to, the wall opens where the artwork hung."""
    with numbered_wall(browser, tmp_path, 200) as page:
        open_address(page, "Piece 150", "piece")
        expect(page.locator(".detail-position")).to_have_text("151 of 200")
        picture(tmp_path, 150).unlink()

        expect(page.locator(".wall-notice")).to_contain_text(GONE)
        expect(artwork_link(page, "Piece 151")).to_be_in_viewport(ratio=1)
        assert page.url.endswith("/?q=piece")


def test_artwork_that_stops_matching_closes_with_a_notice(
    browser: Browser, tmp_path: Path
) -> None:
    """A file that moves out of the folder filter is not in the results any more."""
    for index, name in enumerate(("One", "Two")):
        make_image(tmp_path / "art" / "Sea" / f"{name}.png", (index, 5, 5))
    make_image(tmp_path / "art" / "Land" / "Three.png", (9, 9, 9))
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.goto("/?folder=Sea", wait_until="domcontentloaded")
        artwork_link(page, "One").click()
        wait_for_detail(page, "One")
        sea = tmp_path / "art" / "Sea" / "One.png"
        sea.rename(tmp_path / "art" / "Land" / "One.png")

        expect(page.locator(".wall-notice")).to_contain_text(UNMATCHED)
        wait_for_titles(page, ["Two"])
        assert page.url.endswith("/?folder=Sea")


def test_artwork_outside_the_results_stays_open_while_it_exists(
    browser: Browser, tmp_path: Path
) -> None:
    """One that was opened by its address never had to match."""
    with numbered_wall(browser, tmp_path, 30) as page:
        open_address(page, "Piece 020", "00")
        picture(tmp_path, 5).unlink()
        with page.expect_response("**/api/art/position?*") as position:
            pass
        handled(page, position.value)
        wait_for_detail(page, "Piece 020")

        picture(tmp_path, 20).unlink()
        expect(page.locator(".wall-notice")).to_contain_text(GONE)


def test_no_longer_a_favorite_stays_open(browser: Browser, tmp_path: Path) -> None:
    """Taking the heart away is no reason to close, then or with a new snapshot."""
    with numbered_wall(browser, tmp_path, 5) as page:
        for artwork in page.request.get("/api/art").json()["items"][:2]:
            page.request.put(
                f"/api/art/{artwork['id']}/favorite", data={"favorite": True}
            )
        page.goto("/?favorite=true", wait_until="domcontentloaded")
        artwork_link(page, "Piece 000").click()
        wait_for_detail(page, "Piece 000")
        favorite = page.get_by_role("button", name="Favorite").first
        favorite.click()
        place = page.locator(".detail-position")
        expect(place).to_have_text("No longer in Favorites")
        with page.expect_response("**/api/art/position?*") as position:
            make_image(tmp_path / "art" / "Another.png", (3, 3, 3))
        handled(page, position.value)
        wait_for_detail(page, "Piece 000")
        expect(place).to_have_text("No longer in Favorites")
        page.get_by_role("button", name="Next artwork").click()
        wait_for_detail(page, "Piece 001")


@pytest.mark.parametrize("change", ["rename", "edit"])
def test_detail_follows_a_renamed_or_changed_file(
    browser: Browser, tmp_path: Path, change: str
) -> None:
    """The same artwork stays open, also under a new Artwork ID, with its neighbors."""
    with numbered_wall(browser, tmp_path, 10) as page:
        artwork_link(page, "Piece 003").click()
        wait_for_detail(page, "Piece 003")
        before = page.url
        if change == "rename":
            picture(tmp_path, 3).rename(tmp_path / "art" / "Piece_100.png")
            expected = "10 of 10"
        else:
            make_image(picture(tmp_path, 3), (250, 250, 250))
            expected = "4 of 10"
            page.wait_for_url(lambda url: url != before)

        wait_for_detail(page, "Piece 003")
        expect(page.locator(".detail-position")).to_have_text(expected)
        assert "/artwork/" in page.url
        assert (page.url == before) == (change == "rename")
        page.reload(wait_until="domcontentloaded")
        wait_for_detail(page, "Piece 003")
        page.go_back()
        wait_for_artwork(page)
        expect(page.locator(".wall-notice")).to_have_count(0)


def test_open_menu_survives_a_snapshot(browser: Browser, tmp_path: Path) -> None:
    """New artwork changes the numbers in the menu, and nothing else about it."""
    with numbered_wall(browser, tmp_path, 12) as page:
        rescan = open_menu(page).get_by_role("button", name="Rescan art")
        rescan.focus()
        make_image(tmp_path / "art" / "Another.png", (3, 3, 3))
        expect(menu(page)).to_contain_text("13 works, checked just now")
        expect(rescan).to_be_focused()


def test_filter_drawer_survives_a_snapshot(browser: Browser, tmp_path: Path) -> None:
    """The words, the tab, the focus, and the place on the wall stay."""
    with numbered_wall(browser, tmp_path, 120, viewport=DESKTOP) as page:
        search = page.get_by_role("searchbox", name="Search artwork")
        search.fill("piece")
        show = page.get_by_role("button", name="Show 120 works")
        show.wait_for()
        scroller = page.locator(".wall-scroller")
        scroller.evaluate("(wall) => { wall.scrollLeft = 1500; }")
        page.locator("#wall[aria-busy='false']").wait_for()
        next_frames(page)
        # After everything else, so nothing moves.
        make_image(tmp_path / "art" / "Piece_900.png", (3, 3, 3))

        page.get_by_role("button", name="Show 121 works").wait_for()
        expect(search).to_have_value("piece")
        expect(search).to_be_focused()
        assert scroller.evaluate("(wall) => wall.scrollLeft") == 1500


def test_badge_tells_that_the_catalog_may_be_behind(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The menu's button has it until a scan has everything, and the menu says why."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=PHONE)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        button = menu_button(page)
        badge = button.locator(".button-badge")
        expect(badge).to_have_count(0)
        expect(button).to_have_accessible_description("Wall settings")

        away = art_root.with_name("away")
        art_root.rename(away)
        expect(badge).to_be_visible()
        expect(button).to_have_accessible_description("The catalog may be out of date")
        panel = open_menu(page)
        expect(panel).to_contain_text("3 works, checked")
        expect(panel).to_contain_text("may not be on the wall yet")

        away.rename(art_root)
        expect(badge).to_have_count(0)
        expect(panel).not_to_contain_text("may not be on the wall yet")
